"""Transactional persistence for live telemetry, incidents and reproducible runs."""
import json
import math
import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


def utcnow():
    return datetime.now(timezone.utc).timestamp()


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("timestamp must be an ISO 8601 string with timezone")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timestamp requires a timezone")
    return parsed.timestamp()


class Store:
    def __init__(self, path):
        self.path = str(Path(path).resolve())
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS devices (
                    device_id TEXT PRIMARY KEY, location TEXT NOT NULL,
                    registered REAL NOT NULL, last_sample REAL, last_received REAL,
                    pending_since REAL, pending_level TEXT);
                CREATE TABLE IF NOT EXISTS readings (
                    device_id TEXT NOT NULL, message_id TEXT NOT NULL,
                    observed REAL NOT NULL, received REAL NOT NULL,
                    temperature_c REAL NOT NULL, cpu_pct REAL, source TEXT NOT NULL,
                    PRIMARY KEY(device_id, message_id));
                CREATE INDEX IF NOT EXISTS readings_time ON readings(observed);
                CREATE TABLE IF NOT EXISTS incidents (
                    id TEXT PRIMARY KEY, device_id TEXT NOT NULL,
                    kind TEXT NOT NULL, severity TEXT NOT NULL, opened REAL NOT NULL,
                    last_seen REAL NOT NULL, recovered REAL,
                    acknowledged REAL, acknowledged_by TEXT);
                CREATE UNIQUE INDEX IF NOT EXISTS one_open_incident
                    ON incidents(device_id, kind) WHERE recovered IS NULL;
                CREATE TABLE IF NOT EXISTS incident_events (
                    id INTEGER PRIMARY KEY, incident_id TEXT NOT NULL,
                    timestamp REAL NOT NULL, event TEXT NOT NULL, details TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS notifications (
                    id INTEGER PRIMARY KEY, event_id INTEGER UNIQUE NOT NULL,
                    payload TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
                    next_attempt REAL NOT NULL DEFAULT 0, sent REAL, error TEXT);
                CREATE TABLE IF NOT EXISTS experiments (
                    id TEXT PRIMARY KEY, created REAL NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS rejected_readings (
                    id INTEGER PRIMARY KEY, received REAL NOT NULL, reason TEXT NOT NULL);
            """)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=15000")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def register(self, device_id, location, now=None):
        if not isinstance(device_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", device_id):
            raise ValueError("Use 1–64 letters, digits, underscore or dash for device_id")
        if not isinstance(location, str) or not 1 <= len(location.strip()) <= 120:
            raise ValueError("Location must contain 1–120 characters")
        with self.connect() as db:
            db.execute("INSERT INTO devices(device_id,location,registered) VALUES(?,?,?) ON CONFLICT(device_id) DO UPDATE SET location=excluded.location",
                       (device_id, location.strip(), utcnow() if now is None else now))

    def _event(self, db, incident, event, now, details):
        cursor = db.execute("INSERT INTO incident_events(incident_id,timestamp,event,details) VALUES(?,?,?,?)",
                            (incident, now, event, details))
        payload = json.dumps({"event_id": cursor.lastrowid, "incident_id": incident,
                              "event": event, "timestamp": now, "details": details})
        db.execute("INSERT INTO notifications(event_id,payload) VALUES(?,?)", (cursor.lastrowid, payload))

    def _open(self, db, device, kind, severity, now):
        current = db.execute("SELECT * FROM incidents WHERE device_id=? AND kind=? AND recovered IS NULL", (device, kind)).fetchone()
        if current is None:
            incident = uuid.uuid4().hex
            db.execute("INSERT INTO incidents(id,device_id,kind,severity,opened,last_seen) VALUES(?,?,?,?,?,?)",
                       (incident, device, kind, severity, now, now))
            self._event(db, incident, "opened", now, f"{device} {kind} {severity}")
        elif current["severity"] != severity:
            db.execute("UPDATE incidents SET severity=?,last_seen=?,acknowledged=NULL,acknowledged_by=NULL WHERE id=?",
                       (severity, now, current["id"]))
            self._event(db, current["id"], "severity_changed", now, severity)
        else:
            db.execute("UPDATE incidents SET last_seen=? WHERE id=?", (now, current["id"]))

    def _recover(self, db, device, kind, now):
        current = db.execute("SELECT id FROM incidents WHERE device_id=? AND kind=? AND recovered IS NULL", (device, kind)).fetchone()
        if current:
            db.execute("UPDATE incidents SET recovered=?,last_seen=? WHERE id=?", (now, now, current["id"]))
            self._event(db, current["id"], "recovered", now, f"{device} {kind} recovered")

    def ingest(self, payload, cfg, now=None):
        now = utcnow() if now is None else now
        if not isinstance(payload, dict):
            raise ValueError("Telemetry must be a JSON object")
        allowed = {"device_id", "message_id", "timestamp", "temperature_c", "cpu_pct", "source"}
        if set(payload) - allowed:
            raise ValueError("Unknown telemetry fields")
        device = payload.get("device_id")
        message = payload.get("message_id")
        if not isinstance(message, str) or not 1 <= len(message) <= 120:
            raise ValueError("message_id must contain 1–120 characters")
        observed = timestamp(payload.get("timestamp"))
        temperature = payload.get("temperature_c")
        cpu = payload.get("cpu_pct")
        for name, value, low, high in [("temperature_c", temperature, -40, 125), ("cpu_pct", cpu, 0, 100)]:
            if name == "cpu_pct" and value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
                raise ValueError(f"Invalid {name}")
        if observed > now + 30 or observed < now - 86400:
            raise ValueError("Timestamp is too old or more than 30 seconds in the future")
        source = payload.get("source", "device")
        if source not in ("device", "demo", "agent"):
            raise ValueError("source must be device, agent or demo")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM devices WHERE device_id=?", (device,)).fetchone()
            if row is None:
                raise ValueError("Device must be registered first")
            if db.execute("SELECT 1 FROM readings WHERE device_id=? AND message_id=?", (device, message)).fetchone():
                return {"accepted": False, "duplicate": True}
            if row["last_sample"] is not None and observed <= row["last_sample"]:
                raise ValueError("Out-of-order or repeated sample timestamp")
            db.execute("INSERT INTO readings VALUES(?,?,?,?,?,?,?)", (device, message, observed, now, temperature, cpu, source))
            # The measured timestamp, rather than delivery time, determines freshness.
            fresh = now - observed <= cfg.stale_seconds
            if fresh:
                self._recover(db, device, "offline", now)
            level = "CRITICAL" if temperature >= cfg.critical_c else "WARNING"
            pending = row["pending_since"]
            if not fresh or temperature < cfg.warning_c:
                pending = None
            elif pending is None or row["pending_level"] != level:
                pending = observed
            elif observed - row["last_sample"] > cfg.stale_seconds:
                pending = observed
            if fresh and temperature <= cfg.stop_c:
                self._recover(db, device, "thermal", now)
            if fresh and pending is not None and observed - pending >= cfg.sustained_seconds:
                self._open(db, device, "thermal", level, now)
            db.execute("UPDATE devices SET last_sample=?,last_received=?,pending_since=?,pending_level=? WHERE device_id=?",
                       (observed, now, pending, level if pending is not None else None, device))
        return {"accepted": True, "duplicate": False}

    def reject(self, reason):
        with self.connect() as db:
            db.execute("INSERT INTO rejected_readings(received,reason) VALUES(?,?)", (utcnow(), str(reason)[:300]))

    def check_stale(self, cfg, now=None):
        now = utcnow() if now is None else now
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            for row in db.execute("SELECT * FROM devices").fetchall():
                reference = row["last_sample"] if row["last_sample"] is not None else row["registered"]
                if now - reference > cfg.stale_seconds:
                    self._open(db, row["device_id"], "offline", "CRITICAL", now)
                    db.execute("UPDATE devices SET pending_since=NULL,pending_level=NULL WHERE device_id=?", (row["device_id"],))

    def acknowledge(self, incident, operator):
        if not isinstance(operator, str) or not 1 <= len(operator.strip()) <= 80:
            raise ValueError("Enter an operator name, 1–80 characters")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM incidents WHERE id=?", (incident,)).fetchone()
            if row is None:
                raise ValueError("Incident does not exist")
            if row["acknowledged"] is None:
                now = utcnow()
                db.execute("UPDATE incidents SET acknowledged=?,acknowledged_by=? WHERE id=?", (now, operator.strip(), incident))
                self._event(db, incident, "acknowledged", now, operator.strip())

    def live(self, hours=6, device=None):
        with self.connect() as db:
            condition = "observed >= ?"
            args = [utcnow() - hours * 3600]
            if device:
                condition += " AND device_id=?"
                args.append(device)
            readings = db.execute(f"SELECT * FROM readings WHERE {condition} ORDER BY observed DESC LIMIT 10000", args).fetchall()
            devices = db.execute("SELECT * FROM devices ORDER BY device_id").fetchall()
            latest = db.execute("SELECT r.* FROM readings r JOIN devices d ON d.device_id=r.device_id AND d.last_sample=r.observed").fetchall()
            incidents = db.execute("SELECT * FROM incidents ORDER BY opened DESC LIMIT 200").fetchall()
            events = db.execute("SELECT * FROM incident_events ORDER BY id DESC LIMIT 200").fetchall()
            rejected = db.execute("SELECT COUNT(*) FROM rejected_readings").fetchone()[0]
            return {"devices": [dict(r) for r in devices], "readings": [dict(r) for r in readings[::-1]],
                    "latest": [dict(r) for r in latest], "incidents": [dict(r) for r in incidents],
                    "events": [dict(r) for r in events], "rejected_count": rejected}

    def save_experiment(self, result):
        key = uuid.uuid4().hex
        with self.connect() as db:
            db.execute("INSERT INTO experiments VALUES(?,?,?)", (key, utcnow(), json.dumps(result, allow_nan=False)))
        return key

    def get_experiment(self, key):
        with self.connect() as db:
            row = db.execute("SELECT payload FROM experiments WHERE id=?", (key,)).fetchone()
            if row is None:
                raise ValueError("Experiment does not exist")
            return json.loads(row[0])

    def experiments(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute("SELECT id,created FROM experiments ORDER BY created DESC LIMIT 30")]
