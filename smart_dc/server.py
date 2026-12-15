"""Loopback-only web application. Collection and incident checks outlive browser sessions."""
import csv
import hmac
import io
import json
import logging
import os
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from . import __version__
from .config import Config
from .notifications import dispatch
from .simulation import experiment
from .storage import Store, utcnow

log = logging.getLogger(__name__)
WEB = Path(__file__).parent / "web"


class Application(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, store, cfg):
        if address[0] not in ("127.0.0.1", "localhost"):
            raise ValueError("This pilot server binds only to loopback")
        self.store = store
        self.cfg = cfg
        self.csrf = secrets.token_urlsafe(32)
        self.ingest_token = os.getenv("SMART_DC_API_TOKEN", secrets.token_urlsafe(32))
        self.job_lock = threading.Lock()
        self.stop_event = threading.Event()
        super().__init__(address, Handler)

    def monitor(self):
        while not self.stop_event.wait(2):
            try:
                self.store.check_stale(self.cfg)
                dispatch(self.store)
            except Exception:
                log.exception("Monitoring worker failed; retrying")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        log.info("%s %s", self.command, self.path.split("?")[0])

    def reply(self, status, body, content_type="application/json", filename=None):
        if content_type == "application/json":
            body = json.dumps(body, allow_nan=False).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def valid_host(self):
        return self.headers.get("Host", "") in (f"localhost:{self.server.server_port}", f"127.0.0.1:{self.server.server_port}")

    def do_GET(self):
        if not self.valid_host():
            self.reply(403, {"error": "Invalid host"})
            return
        url = urlparse(self.path)
        args = parse_qs(url.query)
        try:
            if url.path == "/api/status":
                self.reply(200, {"version": __version__, "config": self.server.cfg.to_dict(),
                                 "csrf": self.server.csrf, "now": utcnow(), "experiments": self.server.store.experiments()})
            elif url.path == "/api/live":
                hours = float(args.get("hours", [6])[0])
                if not 0 < hours <= 168:
                    raise ValueError("Use a time range of 0–168 hours")
                self.reply(200, self.server.store.live(hours, args.get("device", [None])[0]))
            elif url.path == "/api/experiment":
                self.reply(200, self.server.store.get_experiment(args.get("id", [""])[0]))
            elif url.path in ("/api/export.json", "/api/export.csv"):
                result = self.server.store.get_experiment(args.get("id", [""])[0])
                if url.path.endswith("json"):
                    self.reply(200, json.dumps(result, indent=2), "application/octet-stream", "smart-dc-experiment.json")
                else:
                    output = io.StringIO(newline="")
                    rows = [{"scenario": r["scenario"], "strategy": r["strategy"], "seed": r["seed"], **r["kpis"]} for r in result["results"]]
                    writer = csv.DictWriter(output, fieldnames=list(rows[0]))
                    writer.writeheader()
                    writer.writerows(rows)
                    self.reply(200, output.getvalue(), "text/csv; charset=utf-8", "smart-dc-kpis.csv")
            else:
                name = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css"}.get(url.path)
                if name is None:
                    self.reply(404, {"error": "Not found"})
                    return
                mime = {"index.html": "text/html; charset=utf-8", "app.js": "application/javascript", "style.css": "text/css"}[name]
                self.reply(200, (WEB / name).read_bytes(), mime)
        except (ValueError, TypeError, KeyError) as exc:
            self.reply(400, {"error": str(exc)})

    def do_POST(self):
        if not self.valid_host():
            self.reply(403, {"error": "Invalid host"})
            return
        url = urlparse(self.path)
        if url.path == "/api/ingest":
            authorized = hmac.compare_digest(self.headers.get("Authorization", ""), "Bearer " + self.server.ingest_token)
        else:
            authorized = hmac.compare_digest(self.headers.get("X-SmartDC-Token", ""), self.server.csrf)
            origin = self.headers.get("Origin")
            authorized &= origin in (None, f"http://localhost:{self.server.server_port}", f"http://127.0.0.1:{self.server.server_port}")
        if not authorized:
            self.reply(403, {"error": "Unauthorized request"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 65536:
                raise ValueError("Request body must be 1–65536 bytes")
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError("Expected a JSON object")
            if url.path == "/api/experiment":
                cfg = Config.from_dict(payload.get("config", {}))
                seeds = payload.get("seeds", 5)
                if not isinstance(seeds, int) or not 1 <= seeds <= 10 or cfg.duration_min * seeds > 7200:
                    raise ValueError("Web experiments allow 1–10 seeds and duration × seeds ≤ 7200")
                if not self.server.job_lock.acquire(blocking=False):
                    self.reply(409, {"error": "An experiment is already running"})
                    return
                try:
                    result = experiment(cfg, seeds)
                    key = self.server.store.save_experiment(result)
                    self.reply(200, {"id": key, "experiment": result})
                finally:
                    self.server.job_lock.release()
            elif url.path == "/api/devices":
                self.server.store.register(payload.get("device_id"), payload.get("location"))
                self.reply(200, {"registered": True})
            elif url.path == "/api/acknowledge":
                self.server.store.acknowledge(payload.get("incident_id"), payload.get("operator"))
                self.reply(200, {"acknowledged": True})
            elif url.path == "/api/ingest":
                try:
                    self.reply(200, self.server.store.ingest(payload, self.server.cfg))
                except ValueError as exc:
                    self.server.store.reject(str(exc))
                    raise
            else:
                self.reply(404, {"error": "Not found"})
        except (ValueError, TypeError, KeyError) as exc:
            self.reply(400, {"error": str(exc)})
        except Exception:
            log.exception("Request failed")
            self.reply(500, {"error": "Internal error; see the local server log"})


def serve(path="runtime/smart-dc.sqlite", port=8765, cfg=None):
    server = Application(("127.0.0.1", port), Store(path), cfg or Config())
    worker = threading.Thread(target=server.monitor, daemon=True)
    worker.start()
    print(f"SMART DC http://127.0.0.1:{server.server_port} — Ctrl+C to stop", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.stop_event.set()
        server.server_close()
