"""Create labelled synthetic history for screenshots; never use a production DB."""
import math
import sys
import time
from pathlib import Path
from datetime import datetime, timezone
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from smart_dc.storage import Store
from smart_dc.config import Config

store = Store("runtime/smart-dc.sqlite")
now = time.time()
for device in range(1, 4):
    name = f"demo-{device}"
    start = now - 600
    store.register(name, f"Rack {device} - synthetic demo", start)
    for i in range(121):
        observed = start + i * 5
        temperature = 33 + device + 10 * math.sin(i / 25 + device / 2)
        try:
            store.ingest({"device_id":name,"message_id":f"screenshot-{int(now)}-{i}",
                          "timestamp":datetime.fromtimestamp(observed, timezone.utc).isoformat(),
                          "temperature_c":round(temperature,2),"cpu_pct":round(60+15*math.sin(i/12),1),"source":"demo"},Config(),observed)
        except ValueError:
            pass  # Existing newer demo samples are left intact.
print("Synthetic history seeded; every row is labelled demo")
