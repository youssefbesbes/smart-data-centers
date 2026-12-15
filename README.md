# SMART DC

**Thermal monitoring, persistent incidents and reproducible cooling experiments for server rooms.**

SMART DC began as an IoT project at **ISG Tunis**. Version 2 turns the notebook demonstration into a small, runnable application: an interactive simulation laboratory, a device registry, live telemetry, an incident timeline, and an optional MQTT collector with ESP32 reference firmware.

[Technical report — French PDF](docs/SMART_DC_Rapport_v2.pdf) · [Editable presentation](docs/SMART_DC_Presentation_v2.pptx) · [Slide handout](docs/SMART_DC_Presentation_v2.pdf) · [Starter notebook](notebooks/SMART_DC_2.ipynb)

![SMART DC simulation laboratory](docs/assets/dashboard-lab.png)

> **Status: research and local pilot.** The included results are simulated. Hardware integration, notification delivery to a real endpoint and deployment in a server room have not been validated. Experimental thresholds are not equipment safety limits or an industry compliance claim.

## Start in two minutes

Requires Python 3.10+ and NumPy. No JavaScript build or cloud account is needed.

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux: source .venv/bin/activate
python -m pip install -e .
python -m smart_dc serve
```

Open **http://127.0.0.1:8765**. Select **Run paired experiment** to compare the controllers. In another terminal, activate the same environment and run:

```bash
python -m smart_dc demo
```

Open **Live monitoring**. Demo readings are explicitly labelled `demo`; they are not measurements from a physical server. Stop both commands with Ctrl+C. SQLite data remains in `runtime/smart-dc.sqlite` after a restart. Run all commands from this repository root so processes use the same database.

## What is included

| Area | Implemented behaviour |
|---|---|
| Simulation | Three servers; normal, progressive and critical loads; four controllers; paired seeds; configurable sampling, environment, faults and cooling topology |
| Dashboard | Server and scenario filters, chart inspection, time slider, saved experiment history, mean and standard deviation, JSON and CSV exports |
| Collection | Validated JSON, UTC timestamps, expected-device registration, message deduplication, rejection of out-of-order readings |
| Incidents | Sustained threshold breaches, hysteresis, offline detection, opening / acknowledgement / recovery events persisted in SQLite |
| Notifications | Optional HTTPS webhook outbox, durable retries and an idempotency key; disabled by default |
| Hardware | ESP32 + DHT22 low-voltage bench example, local fan control and TLS MQTT collection |
| Research | Paired sensitivity benchmark, held-out simulation forecast baseline, clean starter notebook |
| Documentation | French technical report, editable slides, architecture, data contract, pilot plan and source lineage |

## Reproduce the evidence

```bash
python -m unittest discover -s tests -v
python -m smart_dc experiment --seeds 5 --output artifacts/baseline.json
python tools/benchmark.py
python tools/evaluate_forecast.py artifacts/baseline.json
```

The committed baseline uses 180 minutes, sampling every 3 minutes, seeds 42–46, ambient 22 °C, thresholds 35 / 45 °C, stop at 33 °C, and **one shared 3.5 kW cooling unit**. Each controller receives identical exogenous CPU loads and noise for its seed. All three scenarios produce 60 runs in total. The critical scenario below is a five-seed mean; full standard deviations and configurations are in the JSON artifacts.

| Controller | Peak temperature (°C) | Critical server-minutes | Thermal availability (%) | Cooling energy (kWh) |
|---|---:|---:|---:|---:|
| No cooling | 48.081 | 204.0 | 62.222 | 0.000 |
| Reactive | 45.242 | 3.4 | 99.370 | 2.415 |
| Anticipatory slope rule | 41.944 | 0.0 | 100.000 | 3.290 |
| Proportional | 38.997 | 0.0 | 100.000 | 3.074 |

The proportional controller removes critical exposure in these runs at higher energy than reactive control. This is a model-specific trade-off, not a guarantee or a measured saving in a real data centre. Temperature is a model state, not a defined rack-inlet or CPU-junction measurement. Thermal availability means the proportion of server-minutes below the experimental critical threshold; it is **not service uptime**. Cooling power is assumed linear in intensity and excludes IT power, so these outputs are not PUE.

The separate one-minute linear forecasting experiment trains on seeds 42–44, calibrates an empirical residual interval on 45 and evaluates on held-out seed 46. Its inputs are simulator true state and delivered cooling. It is an offline research baseline, not the anticipatory controller and not a model validated on sensors. See `artifacts/forecast.json`.

## Connect a device

1. Register the expected device in **Devices**, or use `python -m smart_dc register rack-a-01 "Rack A inlet"`.
2. Install the optional collector: `python -m pip install -e ".[mqtt]"`.
3. Configure a TLS MQTT broker with per-device credentials and topic ACLs. Set `SMART_DC_MQTT_USER` and `SMART_DC_MQTT_PASSWORD` in the collector environment.
4. Start `python -m smart_dc mqtt --host YOUR_BROKER --ca path/to/ca.pem` alongside `serve`, using the same database and configuration.
5. Follow [the bench firmware guide](docs/hardware.md). Publish to `smartdc/rack-a-01/telemetry`.

```json
{
  "device_id": "rack-a-01",
  "message_id": "boot-random-0001",
  "timestamp": "2026-12-14T12:00:00Z",
  "temperature_c": 28.5,
  "cpu_pct": null,
  "source": "device"
}
```

The timestamp above is an example; devices must send their current UTC sample time. Unknown devices, nonfinite or out-of-range numbers, missing timezones, samples older than 24 hours and samples over 30 seconds in the future are rejected. `cpu_pct` is optional because an ESP32 ambient sensor does not measure server CPU utilisation. Acquire it separately through a host agent when needed. Message IDs must remain unique across boots.

## Configuration and operation

Copy `config.example.json`, edit it and pass `--config` **before** the subcommand:

```bash
python -m smart_dc --config config.example.json serve
python -m smart_dc --config config.example.json mqtt --host YOUR_BROKER
python tools/export_firmware_config.py config.example.json
```

The last command generates the bench firmware thresholds. Recompile and upload the firmware after changing them. Simulation sampling is in **minutes**; firmware samples every **5 seconds**. Live incidents require a sustained breach for 30 seconds and devices become stale after 30 seconds by default. Acknowledgement records an operator name; it does not change the physical temperature or close an incident. Readings at or below the stop threshold recover a thermal incident.

`SMART_DC_API_TOKEN` optionally sets the bearer token for local `POST /api/ingest`. If absent, the server generates an unprinted random token; the UI does not need it. Browser mutations use a separate per-process CSRF token. To enable optional outbound notifications, set `SMART_DC_WEBHOOK_URL` to an HTTPS endpoint and optionally `SMART_DC_WEBHOOK_TOKEN`. Keep these values outside git. See [operations](docs/operations.md).

## Architecture

```mermaid
flowchart TD
  E[ESP32 and local fan] -->|TLS MQTT| B[Broker with device ACLs]
  B --> C[Python MQTT collector]
  D[Synthetic demo publisher] --> S[(SQLite)]
  C --> S
  S --> W[Local web application]
  W --> N[Optional webhook outbox]
  L[Simulation engine] --> X[Saved experiments]
  X --> S
  W --> U[Browser dashboard]
```

Collection, stale checks and webhook retries run independently of browser rendering. Closing the browser does not stop a running collector or server. A stopped server cannot deliver notifications; a stopped collector cannot ingest MQTT messages. The browser polls while its live views are open. This pilot uses Python's standard HTTP server bound to loopback, not an Internet-facing production service.

## Project structure

```text
smart_dc/          configuration, simulation, storage, API, MQTT and web interface
firmware/          ESP32 bench sketch and credential template
tests/             automated regression and API checks
tools/             research evaluation and document builders
artifacts/         reproducible experiment and sensitivity results
notebooks/         clean exploration entry point
docs/              report, slides, data contract and pilot documentation
legacy/            original notebooks and report, with output cells cleared
.github/workflows/ continuous integration definition
```

## From university project to a pilot

Start with **monitoring only** in a small server room: place calibrated sensors at documented rack inlets, compare against a reference instrument, establish a baseline and assess false alarms with an operator. Then test fan feedback, sensor failure, broker loss and a power restart on a low-voltage bench. Evaluate intervention recommendations in shadow mode before considering automatic control. Integration with building cooling equipment requires its documented interface, interlocks and an authorised operator.

The current SQLite database has no retention scheduler, and the live history response is limited to 10,000 rows. Multi-site scale, user roles, authentication, audited notification routing, high availability and a production web server remain future work. The simulator flags injected spikes with knowledge of the injection; this does not establish real-world anomaly detection performance. See [pilot acceptance criteria](docs/pilot.md).

## Team and lineage

**Salma Azaiez · Yasmine Naffeti · Youssef Besbes · Ines Tasnim Ben Aamar** — ISG Tunis.

The original project combined an ESP32 / ThingSpeak / Lovable prototype and NumPy / Matplotlib notebook experiments. Version 2 preserves those sources in `legacy/`, replaces duplicated simulation logic with a package, and uses a local dashboard and SQLite for the upgraded pilot. The new results must not be combined with the previous report's energy or reduction percentages because the topology and accounting changed. [Sources and provenance](docs/sources.md) explain the differences.

No open-source licence is granted by this repository yet. The authors should agree on a licence before public redistribution. Institutional branding identifies the academic context and does not imply institutional approval of this upgrade.
