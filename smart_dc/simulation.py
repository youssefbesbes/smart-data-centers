"""Paired, minute-resolution experiments with sampled observations and local controllers."""
import hashlib
import json
from datetime import datetime, timezone
import numpy as np
from .config import classify

STRATEGIES = ("none", "reactive", "anticipatory", "proportional")
SCENARIOS = ("normal", "progressive", "critical")
FACTORS = np.array([1.0, 1.05, 1.10])


def load_profile(scenario, duration):
    positions = np.arange(duration) * 179 / max(duration - 1, 1)
    if scenario == "normal":
        return np.full(duration, 40.0)
    if scenario == "progressive":
        return np.interp(positions, [0, 30, 150, 179], [45, 45, 85, 85])
    if scenario == "critical":
        return np.interp(positions, [0, 30, 60, 140, 165, 179], [45, 45, 100, 100, 50, 50])
    raise ValueError("Unknown scenario")


def cooling_command(strategy, values, previous, slope, cfg):
    """Return requested intensity per physical cooling unit, from 0 to 1."""
    if strategy == "none":
        return np.zeros_like(values)
    if strategy == "proportional":
        return np.clip((values - cfg.stop_c) / (cfg.critical_c - cfg.stop_c), 0, 1)
    starts = values >= cfg.critical_c
    if strategy == "anticipatory":
        starts |= (values >= cfg.warning_c) & (values + np.maximum(slope, 0) * cfg.predictive_horizon_min >= cfg.critical_c)
    return np.where(values <= cfg.stop_c, 0.0, np.where(starts, 1.0, previous))


def simulate(cfg, scenario, strategy, seed):
    if strategy not in STRATEGIES:
        raise ValueError("Unknown cooling strategy")
    rng = np.random.default_rng(seed)
    duration = cfg.duration_min
    # Every strategy uses these same exogenous arrays for a given scenario/seed.
    cpu = np.clip(load_profile(scenario, duration)[None, :] + rng.normal(0, 2, (3, duration)), 0, 100)
    noise = rng.normal(0, 0.10, (3, duration))
    dropout = rng.random((3, duration)) < cfg.sensor_dropout_probability
    spike = rng.random((3, duration)) < cfg.sensor_spike_probability
    temperatures = np.empty((3, duration))
    temperatures[:, 0] = cfg.ambient_c + 0.012 * 40 * FACTORS / 0.05
    units = 1 if cfg.topology == "shared" else 3
    requested = np.zeros(units)
    delivered_history = np.zeros((units, duration))
    last = np.full(3, np.nan)
    last_minute = np.full(3, -1000)
    last_state = [None] * 3
    trend_history = [[] for _ in range(3)]
    observations, events = [], []
    previous_units = np.zeros(units)
    for minute in range(duration):
        current = temperatures[:, minute]
        if minute % cfg.sampling_min == 0:
            observed_minute = max(0, minute - cfg.network_delay_min)
            observed = temperatures[:, observed_minute].copy()
            for server in range(3):
                valid = not dropout[server, minute] and not spike[server, minute]
                measured = float(observed[server] + (30 if spike[server, minute] else 0))
                if valid:
                    last[server] = measured
                    last_minute[server] = observed_minute
                    trend_history[server].append((observed_minute, measured))
                    trend_history[server] = [(t, v) for t, v in trend_history[server] if t >= observed_minute - 15]
                    state = classify(measured, cfg)
                    old = last_state[server]
                    if old is not None and old != state:
                        severity = {"NORMAL": 0, "WARNING": 1, "CRITICAL": 2}
                        events.append({"minute": minute, "server": server + 1,
                                       "type": "escalation" if severity[state] > severity[old] else "recovery",
                                       "from_state": old, "to_state": state})
                    last_state[server] = state
                else:
                    state = "MISSING" if dropout[server, minute] else "INVALID"
                observations.append({"minute": minute, "sample_minute": observed_minute, "server": server + 1,
                                     "temperature_c": measured if not dropout[server, minute] else None,
                                     "cpu_pct": float(cpu[server, minute]), "state": state,
                                     "valid": bool(valid), "true_temperature_c": float(current[server])})
            slopes = np.zeros(3)
            for server, history in enumerate(trend_history):
                if len(history) >= 3 and history[-1][0] > history[0][0]:
                    slopes[server] = np.polyfit(*np.array(history).T, 1)[0]
            stale = (minute - last_minute > max(2 * cfg.sampling_min, cfg.network_delay_min + cfg.sampling_min)) | ~np.isfinite(last)
            usable = np.where(stale, cfg.critical_c, last)  # conservative local fail-safe
            values = np.array([usable.max()]) if units == 1 else usable
            slope = np.array([slopes.max()]) if units == 1 else slopes
            requested = cooling_command(strategy, values, requested, slope, cfg)
        failed = cfg.failure_start_min >= 0 and cfg.failure_start_min <= minute < cfg.failure_start_min + cfg.failure_duration_min
        delivered = np.zeros(units) if failed else requested.copy()
        delivered_history[:, minute] = delivered
        for unit, (old, new) in enumerate(zip(previous_units, delivered)):
            if bool(old > 0) != bool(new > 0):
                events.append({"minute": minute, "unit": unit + 1, "type": "cooling_start" if new > 0 else "cooling_stop"})
        previous_units = delivered.copy()
        if minute + 1 < duration:
            ambient = cfg.ambient_c + cfg.ambient_rise_c * minute / duration
            cooling = delivered[0] if units == 1 else delivered
            mixing = cfg.coupling * (current.mean() - current)
            temperatures[:, minute + 1] = current + 0.012 * cpu[:, minute] * FACTORS - 0.05 * (current - ambient) + mixing - cfg.cooling_c_per_min * cooling + noise[:, minute]
    critical = temperatures >= cfg.critical_c
    first_recovery = []
    for series in temperatures:
        above = np.flatnonzero(series >= cfg.critical_c)
        if len(above):
            back = np.flatnonzero((np.arange(duration) > above[0]) & (series <= cfg.stop_c))
            first_recovery.append(int(back[0] - above[0]) if len(back) else None)
    recovery = max(first_recovery) if first_recovery and all(v is not None for v in first_recovery) else None
    sampled_valid = [r for r in observations if r["valid"]]
    kpis = {
        "max_temperature_c": round(float(temperatures.max()), 3),
        "critical_server_min": int(critical.sum()),
        "critical_degree_min": round(float(np.maximum(temperatures - cfg.critical_c, 0).sum()), 3),
        "thermal_availability_pct": round(100 * (1 - float(critical.mean())), 3),
        "observed_critical_samples": sum(r["state"] == "CRITICAL" for r in sampled_valid),
        "invalid_or_missing_samples": len(observations) - len(sampled_valid),
        "escalations": sum(e["type"] == "escalation" for e in events),
        "cooling_unit_min": int((delivered_history > 0).sum()),
        "cooling_equivalent_full_power_min": round(float(delivered_history.sum()), 3),
        "energy_kwh": round(float(delivered_history.sum()) * cfg.cooling_kw / 60, 4),
        "starts": sum(e["type"] == "cooling_start" for e in events),
        "recovery_min": recovery,
    }
    trajectory = [{"minute": minute, "server": server + 1, "temperature_c": round(float(temperatures[server, minute]), 4),
                   "cpu_pct": round(float(cpu[server, minute]), 3),
                   "cooling_intensity": round(float(delivered_history[0 if units == 1 else server, minute]), 4)}
                  for minute in range(duration) for server in range(3)]
    return {"scenario": scenario, "strategy": strategy, "seed": seed, "kpis": kpis,
            "observations": observations, "trajectory": trajectory, "events": events}


def experiment(cfg, seeds=5, scenarios=SCENARIOS):
    if isinstance(seeds, bool) or not isinstance(seeds, int) or not 1 <= seeds <= 20:
        raise ValueError("Use 1–20 paired seeds")
    results = [simulate(cfg, scenario, strategy, cfg.seed + seed)
               for scenario in scenarios for seed in range(seeds) for strategy in STRATEGIES]
    summary = []
    for scenario in scenarios:
        baseline = [r for r in results if r["scenario"] == scenario and r["strategy"] == "none"]
        for strategy in STRATEGIES:
            rows = [r for r in results if r["scenario"] == scenario and r["strategy"] == strategy]
            metrics = {}
            for key in rows[0]["kpis"]:
                values = [r["kpis"][key] for r in rows if r["kpis"][key] is not None]
                metrics[key] = {"mean": round(float(np.mean(values)), 4) if values else None,
                                "std": round(float(np.std(values, ddof=1)), 4) if len(values) > 1 else 0.0,
                                "count": len(values)}
            paired = [base["kpis"]["critical_server_min"] - row["kpis"]["critical_server_min"] for base, row in zip(baseline, rows)]
            summary.append({"scenario": scenario, "strategy": strategy, "metrics": metrics,
                            "paired_critical_reduction_mean": float(np.mean(paired))})
    config = cfg.to_dict()
    digest = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()[:12]
    return {"model_version": "2.0.0", "created_at": datetime.now(timezone.utc).isoformat(),
            "config": config, "config_hash": digest, "seed_count": seeds,
            "summary": summary, "results": results}
