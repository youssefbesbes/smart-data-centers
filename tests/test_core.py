"""Regression checks for control, energy accounting and persistent incident handling."""
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import numpy as np
from smart_dc.config import Config, classify
from smart_dc.simulation import cooling_command, experiment, simulate
from smart_dc.storage import Store
from smart_dc.server import Application


class SimulationTests(unittest.TestCase):
    def test_boundaries_and_hysteresis(self):
        cfg = Config()
        self.assertEqual(classify(35, cfg), "WARNING")
        self.assertEqual(classify(45, cfg), "CRITICAL")
        for value, previous, expected in [(45, 0, 1), (40, 1, 1), (33, 1, 0), (40, 0, 0)]:
            self.assertEqual(cooling_command("reactive", np.array([value]), np.array([previous]), np.array([0]), cfg)[0], expected)

    def test_sampling_does_not_change_physics_without_control(self):
        a = simulate(Config(), "critical", "none", 42)
        b = simulate(Config(sampling_min=7), "critical", "none", 42)
        self.assertEqual(a["trajectory"], b["trajectory"])
        self.assertEqual(len(b["observations"]), 3 * len(range(0, 180, 7)))

    def test_energy_matches_units_and_intensity(self):
        for topology in ("shared", "independent"):
            cfg = Config(topology=topology)
            run = simulate(cfg, "critical", "proportional", 42)
            intensity = sum(r["cooling_intensity"] for r in run["trajectory"])
            if topology == "shared":
                intensity /= 3
            self.assertAlmostEqual(run["kpis"]["energy_kwh"], intensity * cfg.cooling_kw / 60, places=3)
            self.assertLessEqual(run["kpis"]["cooling_unit_min"], cfg.duration_min * (1 if topology == "shared" else 3))

    def test_repeatable_pairing_and_faults(self):
        cfg = Config(duration_min=60, sensor_dropout_probability=0.3, sensor_spike_probability=0.2, network_delay_min=3)
        a = simulate(cfg, "critical", "reactive", 7)
        b = simulate(cfg, "critical", "reactive", 7)
        self.assertEqual(a, b)
        self.assertGreater(a["kpis"]["invalid_or_missing_samples"], 0)
        plain = simulate(cfg, "critical", "none", 7)
        self.assertEqual([r["cpu_pct"] for r in a["trajectory"]], [r["cpu_pct"] for r in plain["trajectory"]])

    def test_complete_cooling_failure_matches_no_control(self):
        cfg = Config(failure_start_min=0, failure_duration_min=180)
        controlled = simulate(cfg, "critical", "reactive", 42)
        baseline = simulate(cfg, "critical", "none", 42)
        self.assertEqual(controlled["trajectory"], baseline["trajectory"])
        self.assertEqual(controlled["kpis"]["energy_kwh"], 0)

    def test_experiment_summary_and_validation(self):
        result = experiment(Config(duration_min=30), seeds=2, scenarios=("critical",))
        self.assertEqual(len(result["results"]), 8)
        self.assertEqual(result["summary"][0]["metrics"]["critical_server_min"]["count"], 2)
        json.dumps(result, allow_nan=False)
        for settings in [{"stop_c": 45}, {"sampling_min": 0}, {"cooling_kw": float("nan")}, {"seed": -1}, {"duration_min": 30.5}]:
            with self.assertRaises(ValueError):
                Config(**settings)


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "test.sqlite"
        self.store = Store(self.path)
        self.cfg = Config(sustained_seconds=10, stale_seconds=20)
        self.now = datetime.now(timezone.utc).timestamp()
        self.store.register("rack-1", "Rack 1 inlet", self.now)

    def tearDown(self):
        self.temp.cleanup()

    def reading(self, offset, temperature=46, message=None):
        return {"device_id": "rack-1", "message_id": message or str(offset),
                "timestamp": datetime.fromtimestamp(self.now + offset, timezone.utc).isoformat(),
                "temperature_c": temperature}

    def test_sustained_ack_recover_and_restart(self):
        self.store.ingest(self.reading(0), self.cfg, self.now)
        self.assertEqual(len(self.store.live()["incidents"]), 0)
        self.store.ingest(self.reading(11), self.cfg, self.now + 11)
        row = self.store.live()["incidents"][0]
        self.store.acknowledge(row["id"], "Youssef")
        self.store.ingest(self.reading(12, 32), self.cfg, self.now + 12)
        reopened = Store(self.path).live()
        self.assertIsNotNone(reopened["incidents"][0]["recovered"])
        self.assertEqual(reopened["incidents"][0]["acknowledged_by"], "Youssef")
        self.assertEqual(len(reopened["events"]), 3)

    def test_duplicate_delivery_concurrently(self):
        payload = self.reading(0)
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.store.ingest(payload, self.cfg, self.now), range(4)))
        self.assertEqual(sum(r["accepted"] for r in results), 1)
        self.assertEqual(len(self.store.live()["readings"]), 1)

    def test_stale_expected_device_and_delayed_reading(self):
        self.store.check_stale(self.cfg, self.now + 21)
        self.assertEqual(self.store.live()["incidents"][0]["kind"], "offline")
        self.store.ingest(self.reading(0), self.cfg, self.now + 40)
        self.assertIsNone(self.store.live()["incidents"][0]["recovered"])
        self.store.ingest(self.reading(41, 32), self.cfg, self.now + 41)
        self.assertIsNotNone(self.store.live()["incidents"][0]["recovered"])

    def test_invalid_and_out_of_order_are_atomic(self):
        self.store.ingest(self.reading(10), self.cfg, self.now + 10)
        with self.assertRaises(ValueError):
            self.store.ingest(self.reading(9), self.cfg, self.now + 11)
        bad = self.reading(12)
        bad["temperature_c"] = float("nan")
        with self.assertRaises(ValueError):
            self.store.ingest(bad, self.cfg, self.now + 12)
        self.assertEqual(len(self.store.live()["readings"]), 1)

    def test_experiment_persists(self):
        result = {"config": {"a": 1}, "results": []}
        key = self.store.save_experiment(result)
        self.assertEqual(Store(self.path).get_experiment(key), result)


class ApiTests(unittest.TestCase):
    def test_browser_api_and_host_and_token_checks(self):
        with tempfile.TemporaryDirectory() as temp:
            app = Application(("127.0.0.1", 0), Store(Path(temp) / "test.sqlite"), Config())
            worker = threading.Thread(target=app.serve_forever, daemon=True)
            worker.start()
            base = f"http://127.0.0.1:{app.server_port}"
            try:
                with urlopen(base + "/api/status") as response:
                    status = json.load(response)
                self.assertIn("csrf", status)
                payload = json.dumps({"device_id": "rack-1", "location": "Rack A"}).encode()
                with self.assertRaises(HTTPError) as error:
                    urlopen(Request(base + "/api/devices", data=payload))
                self.assertEqual(error.exception.code, 403)
                with urlopen(Request(base + "/api/devices", data=payload, headers={"X-SmartDC-Token": status["csrf"]})) as response:
                    self.assertTrue(json.load(response)["registered"])
                with self.assertRaises(HTTPError):
                    urlopen(Request(base, headers={"Host": "attacker.invalid"}))
                with urlopen(base + "/") as response:
                    self.assertIn(b"Simulation lab", response.read())
            finally:
                app.shutdown()
                app.server_close()
                worker.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
