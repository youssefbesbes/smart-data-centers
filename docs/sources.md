# Sources and provenance

## Project sources

1. **SMART_DC_Rapport_IoT.pdf**, original team report supplied by the authors; preserved at `legacy/SMART_DC_Rapport_IoT_v1.pdf`. Used for context, team identity, ISG Tunis logo, architecture and limitations. Its one-seed results belong to v1.
2. **smart_dc.ipynb** and **smart_dc_dashboards.ipynb**, original local notebooks; preserved with output cells cleared in `legacy/`. Used to recover the thermal equations, three scenarios, seed-42 experiments, original CSV workflows and visual conventions.
3. **SMART_DC_Prototype**, shared Colab notebook: https://colab.research.google.com/drive/1gzRiO3npeZlbMYAJNQWZxNMVIg6X9zBY . Retrieved for the upgrade on 14 December 2026; output-cleared snapshot at `legacy/SMART_DC_Prototype_colab.ipynb`. The linked cells include several evolving thresholds and calculations; v2 replaces those duplicated assumptions with a validated configuration.
4. The supplied oral-script context and slide image distinguish the physical ESP32 / ThingSpeak / Lovable chain from Python / NumPy / Matplotlib simulation. Version 2 uses its own local web interface and SQLite; it does not claim to have updated those external services.

## Technical references

- Python `sqlite3`: https://docs.python.org/3/library/sqlite3.html — transactions and database access.
- Python `http.server`: https://docs.python.org/3/library/http.server.html — local HTTP server; not recommended as a production server.
- NumPy random Generator: https://numpy.org/doc/stable/reference/random/generator.html — seeded exogenous data.
- NumPy least-squares: https://numpy.org/doc/stable/reference/generated/numpy.linalg.lstsq.html — offline forecast fit.
- Eclipse Paho Python client: https://eclipse.dev/paho/files/paho.mqtt.python/html/client.html — callback API, TLS and MQTT subscription.
- Espressif Arduino ESP32 documentation: https://docs.espressif.com/projects/arduino-esp32/en/latest/ — board APIs and network integration.
- PubSubClient API: https://pubsubclient.knolleary.net/api — reference sketch's MQTT client.

## Changes in interpretation

V1 reported a 93% reduction from 177 to 12 critical server-minutes and 5.25 kWh in one configuration. V2 computes minute-level exposure, runs paired seeds and charges shared cooling only once. Its critical-scenario mean is 204.0 → 3.4 critical server-minutes for reactive control and 2.415 kWh of cooling, using the committed baseline settings. These are separate experiments. No physical measurement validates either result.

The sensor-spike simulation uses an oracle flag identifying deliberately injected spikes. It does not demonstrate that a live detector can recognise an unknown fault. The offline forecasting evaluation uses true simulated temperatures; its test error cannot be presented as physical sensor prediction accuracy.

Institutional branding was extracted unchanged from the supplied team report. It identifies the academic origin; it is not evidence of endorsement or a new logo design.
