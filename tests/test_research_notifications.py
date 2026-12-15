import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch, MagicMock
from smart_dc.config import Config
from smart_dc.forecast import evaluate
from smart_dc.simulation import experiment
from smart_dc.storage import Store
from smart_dc.notifications import dispatch


class ForecastTests(unittest.TestCase):
    def test_holdout_is_disjoint_and_beats_persistence_in_reference(self):
        result = evaluate(experiment(Config(), 3, scenarios=("critical",)))
        self.assertNotIn(result["test_seed"], result["train_seeds"])
        self.assertNotIn(result["calibration_seed"], result["train_seeds"])
        self.assertNotEqual(result["calibration_seed"], result["test_seed"])
        self.assertGreater(result["calibration_absolute_residual_q95_c"], 0)
        self.assertLess(result["model_scores"]["mae_c"], result["persistence_scores"]["mae_c"])

    def test_requires_distinct_calibration_and_test(self):
        with self.assertRaises(ValueError):
            evaluate(experiment(Config(duration_min=15), 2))


class NotificationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp.name) / "test.sqlite")
        now = datetime.now(timezone.utc).timestamp()
        self.store.register("rack", "Bench", now)
        cfg = Config(sustained_seconds=1)
        for offset in (0, 2):
            self.store.ingest({"device_id": "rack", "message_id": str(offset),
                               "timestamp": datetime.fromtimestamp(now + offset, timezone.utc).isoformat(),
                               "temperature_c": 46}, cfg, now + offset)

    def tearDown(self):
        self.temp.cleanup()

    def test_disabled_does_not_send(self):
        with patch.dict(os.environ, {}, clear=True), patch("smart_dc.notifications.urlopen") as send:
            dispatch(self.store)
            send.assert_not_called()

    def test_retry_survives_restart_then_success_sends_idempotency_key(self):
        with patch.dict(os.environ, {"SMART_DC_WEBHOOK_URL": "https://example.invalid/alerts"}, clear=True):
            with patch("smart_dc.notifications.urlopen", side_effect=TimeoutError):
                dispatch(self.store)
            with self.store.connect() as db:
                row = db.execute("SELECT * FROM notifications").fetchone()
                self.assertEqual(row["attempts"], 1)
                self.assertIsNone(row["sent"])
                db.execute("UPDATE notifications SET next_attempt=0")
            response = MagicMock()
            response.__enter__.return_value.status = 204
            with patch("smart_dc.notifications.urlopen", return_value=response) as send:
                dispatch(Store(self.store.path))
                self.assertIsNotNone(send.call_args.args[0].get_header("Idempotency-key"))
            with self.store.connect() as db:
                self.assertIsNotNone(db.execute("SELECT sent FROM notifications").fetchone()[0])


if __name__ == "__main__":
    unittest.main()
