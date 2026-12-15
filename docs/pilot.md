# Pilot plan and acceptance criteria

The next useful step is a documented, monitoring-only trial in a small server room. Agree the measurement location and operator response before connecting cooling equipment. Do not infer rack-inlet or CPU-junction limits from the simulated state.

| Phase | Work | Evidence required to proceed |
|---|---|---|
| Bench | Compile firmware, compare sensor against reference, disconnect sensor and broker, restart power | Wiring review, timestamped traces, error log and fan feedback |
| Monitoring | Place 3–5 labelled sensors; collect at least one representative operating cycle | Sensor locations, reference deviations, missing-message rate and operator observations |
| Shadow decisions | Replay actual measurements through rules while an operator retains control | False alarms, missed events, lead time, acknowledged and recovered incident examples |
| Controlled trial | Use a documented low-voltage actuator interface with authorised supervision | Verified interlocks, actuator feedback, safe fallback and rollback procedure |
| Expansion | Assess more racks and sites after pilot findings | Load test, roles and authentication, backups, retention and availability requirements |

Proposed pilot targets to confirm with the site: calibrated temperature error within the sensor's documented tolerance; no duplicate incidents under duplicate delivery; offline incident within the configured timeout plus worker interval; local fan fallback under sensor loss; recovery after reconnect; and operator-approved alarm quality. These are proposed acceptance criteria, not achieved results.

## Business direction

Potential users are small server rooms in universities, SMEs and local IT providers that need inexpensive thermal visibility. A first offering can combine a sensor installation, monitoring dashboard and periodic operational report. Interview operators before fixing a price: identify recent heat incidents, existing alarms, installation constraints and willingness to pay. No market-size or revenue estimates are established by this project.

The differentiator to test is traceable, understandable thermal decisions with reproducible experiments and durable incident history. Validate that value against the site's existing tools. Avoid promising autonomous cooling savings until a measured baseline, suitable power instrumentation and a controlled comparison exist.
