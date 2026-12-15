# Changes

## 2.0.0 — 14 December 2026

- Replaced duplicated notebook simulation logic with a validated Python package.
- Added an interactive, responsive web laboratory and saved experiment exports.
- Compared no cooling, reactive, anticipatory slope and proportional controllers on paired seeds.
- Separated minute-level thermal exposure from sampled observations.
- Made shared and independent cooling energy accounting explicit.
- Added SQLite telemetry, a device registry, deduplication and a persistent incident lifecycle.
- Added an optional TLS MQTT collector and low-voltage ESP32 reference firmware.
- Added optional HTTPS webhook retries backed by a durable outbox.
- Added fault sensitivity experiments and a held-out synthetic forecasting baseline.
- Added automated checks, GitHub Actions, installation and pilot documentation.
- Reworked the French report and presentation with ISG Tunis branding and source lineage.

The original version remains in `legacy/`. The reported v2 results are simulated; physical validation is pending.
