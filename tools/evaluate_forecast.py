"""python tools/evaluate_forecast.py artifacts/baseline.json"""
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from smart_dc.forecast import evaluate

source = Path(sys.argv[1] if len(sys.argv) > 1 else "artifacts/baseline.json")
result = evaluate(json.loads(source.read_text(encoding="utf-8")))
target = source.with_name("forecast.json")
target.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
print(json.dumps(result, indent=2))
