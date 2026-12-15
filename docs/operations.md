# Operations and API

## Processes

| Process | Role | Needed for |
|---|---|---|
| `serve` | Local HTTP UI, stale checker, optional webhook dispatcher | UI, offline incidents, notification retries |
| `mqtt` | TLS broker subscriber and ingestion | Physical sensor telemetry |
| `demo` | Explicit synthetic data generator | Demonstrations only |
| `experiment` | Offline paired simulation and persistence | Reproducible research |

All processes must point to the same `--db` file and use the same `--config`. Use separate files for experiments with different operating thresholds; stored live classifications are evaluated using the process configuration at ingestion time. No migration/reclassification tool is currently provided.

## API

| Method and endpoint | Behaviour | Access |
|---|---|---|
| GET `/api/status` | Configuration, version, experiment history and UI token | Loopback, allowed Host |
| GET `/api/live?hours=6&device=rack-a-01` | Readings, registry, incidents and events | Loopback |
| GET `/api/experiment?id=...` | Saved experiment | Loopback |
| GET `/api/export.json?id=...` | Full experiment download | Loopback |
| GET `/api/export.csv?id=...` | One KPI row per run | Loopback |
| POST `/api/experiment` | Run a budget-limited experiment | UI CSRF token and Origin check |
| POST `/api/devices` | Register or update a location | UI token |
| POST `/api/acknowledge` | Record an operator and acknowledgement | UI token |
| POST `/api/ingest` | Validate and persist a telemetry message | Bearer token |

Browser tokens are obtained from `/api/status` and sent in `X-SmartDC-Token`. They protect local browser mutations against cross-site requests; they are not a user authentication system. The application deliberately binds to `127.0.0.1`. Do not expose it using a public tunnel or simply change the bind address. A production service needs an authenticated gateway, TLS, access control, request limits, audit review and an appropriate server.

## Data contract

Required fields: `device_id`, `message_id`, `timestamp`, `temperature_c`. Optional fields: `cpu_pct`, `source`. Unknown fields are rejected. IDs are strings; `message_id` is unique within a device; the sample timestamp must have a timezone. Temperature must be finite and within -40–125 °C, CPU within 0–100 or null, source one of `device`, `demo`, `agent`. These bounds reject structurally impossible values; they do not detect every sensor fault.

Deduplication uses `(device_id, message_id)`. A repeated message is ignored without creating a second incident. Distinct messages with timestamps no later than the previous accepted reading are rejected, so a delayed replay does not overwrite current state. Offline status uses the **sample timestamp**, not just arrival time.

## Notifications

Set `SMART_DC_WEBHOOK_URL` to an HTTPS endpoint and optionally `SMART_DC_WEBHOOK_TOKEN`. No notification endpoint or secrets are configured in this repository. A pending event is saved before delivery. The worker sends JSON with an `Idempotency-Key` based on the event ID, retries failures with a bounded exponential delay, and records success. The receiver must honour the key; a crash after delivery but before recording success can cause a repeated request. Delivery is at least once, not exactly once.

Use a receiving workflow to route notifications to email or an incident tool. Channel-specific delivery and routing have not been configured or tested. Logs contain delivery status and error types without response bodies or tokens.

## Backup and recovery

Stop all writers, then copy the SQLite database to a private backup. Alternatively use SQLite's supported backup API for online snapshots; copying just the main file while WAL writers are running can lose recent changes. Preserve the configuration alongside the backup. Restore to a new path and start with `--db path/to/restored.sqlite`. Runtime data is ignored by git.

There is no automatic retention or archival policy yet. Monitor database growth. The UI limits a live history query to 10,000 rows and 7 days; this is a response limit, not deletion. For many sensors, introduce retention, downsampling and a time-series store after measuring the actual workload.
