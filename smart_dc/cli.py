"""Run the web UI, experiments, a demo publisher or an MQTT collector."""
import argparse
import json
import logging
import math
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from .config import Config
from .simulation import experiment
from .storage import Store


def main():
    parser = argparse.ArgumentParser(prog="smart-dc")
    parser.add_argument("--db", default="runtime/smart-dc.sqlite")
    parser.add_argument("--config", help="JSON configuration; unspecified fields use defaults")
    commands = parser.add_subparsers(dest="command", required=True)
    web = commands.add_parser("serve")
    web.add_argument("--port", type=int, default=8765)
    research = commands.add_parser("experiment")
    research.add_argument("--seeds", type=int, default=5)
    research.add_argument("--output", default="artifacts/experiment.json")
    demo = commands.add_parser("demo")
    demo.add_argument("--interval", type=float, default=3)
    demo.add_argument("--count", type=int, default=0, help="0 runs until interrupted")
    register = commands.add_parser("register")
    register.add_argument("device_id")
    register.add_argument("location")
    mqtt = commands.add_parser("mqtt")
    mqtt.add_argument("--host", required=True)
    mqtt.add_argument("--port", type=int, default=8883)
    mqtt.add_argument("--ca")
    mqtt.add_argument("--insecure-local", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = Config.from_dict(json.loads(Path(args.config).read_text())) if args.config else Config()
    if args.command == "serve":
        from .server import serve
        serve(args.db, args.port, cfg)
    elif args.command == "experiment":
        result = experiment(cfg, args.seeds)
        key = Store(args.db).save_experiment(result)
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps({"id": key, **result}, indent=2, allow_nan=False), encoding="utf-8")
        print(f"Experiment saved to {output} (id {key})")
    elif args.command == "register":
        Store(args.db).register(args.device_id, args.location)
        print("Registered", args.device_id)
    elif args.command == "mqtt":
        from .mqtt import collect
        collect(args.db, args.host, args.port, args.ca, args.insecure_local, cfg)
    elif args.command == "demo":
        if args.interval <= 0 or args.count < 0:
            parser.error("interval must be positive and count nonnegative")
        store = Store(args.db)
        for server in range(1, 4):
            store.register(f"demo-{server}", f"Rack {'B' if server == 3 else 'A'} · synthetic")
        print("Synthetic live telemetry; Ctrl+C to stop", flush=True)
        i = 0
        try:
            while not args.count or i < args.count:
                for server in range(1, 4):
                    value = 32 + server + 10 * math.sin(i / 18 + server / 3)
                    store.ingest({"device_id": f"demo-{server}", "message_id": uuid.uuid4().hex,
                                  "timestamp": datetime.now(timezone.utc).isoformat(),
                                  "temperature_c": round(value, 2), "cpu_pct": round(50 + 25 * math.sin(i / 12), 1),
                                  "source": "demo"}, cfg)
                i += 1
                time.sleep(args.interval)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
