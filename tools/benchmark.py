"""Paired five-seed sensitivity analysis; writes compact, auditable results."""
import csv
import json
from dataclasses import replace
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from smart_dc.config import Config
from smart_dc.simulation import experiment

settings = {
    "reference": Config(),
    "independent": Config(topology="independent"),
    "sampling_1min": Config(sampling_min=1),
    "sampling_5min": Config(sampling_min=5),
    "ambient_rise_5C": Config(ambient_rise_c=5),
    "cooling_failure_60_80": Config(failure_start_min=60, failure_duration_min=20),
    "sensor_faults": Config(sensor_dropout_probability=0.15, sensor_spike_probability=0.05, network_delay_min=3),
}
rows, full = [], []
for name, cfg in settings.items():
    result = experiment(cfg, 5, scenarios=("critical",))
    full.append({"case": name, "config": result["config"], "config_hash": result["config_hash"], "seed_count": 5, "summary": result["summary"]})
    for summary in result["summary"]:
        row = {"case": name, "strategy": summary["strategy"]}
        for metric in ("max_temperature_c", "critical_server_min", "energy_kwh", "thermal_availability_pct"):
            row[metric + "_mean"] = summary["metrics"][metric]["mean"]
            row[metric + "_std"] = summary["metrics"][metric]["std"]
        rows.append(row)
Path("artifacts").mkdir(exist_ok=True)
Path("artifacts/sensitivity.json").write_text(json.dumps(full, indent=2), encoding="utf-8")
with open("artifacts/sensitivity.csv", "w", newline="", encoding="utf-8") as output:
    writer = csv.DictWriter(output, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print("Saved 7 cases x 4 controllers x 5 paired seeds = 140 runs")
