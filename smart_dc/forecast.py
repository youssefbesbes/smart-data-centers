"""One-minute linear forecast, evaluated on strictly held-out simulation seeds.

This offline research baseline uses the simulator's true state and delivered cooling.
It is not the anticipatory controller, a validated device model, or a cloud AI service.
"""
import numpy as np

FEATURES = ["intercept", "temperature_c", "cpu_pct", "cooling_intensity", "ambient_c", "neighbour_mean_c"]


def evaluate(bundle):
    seeds = sorted({run["seed"] for run in bundle["results"]})
    if len(seeds) < 3:
        raise ValueError("Forecast evaluation requires at least 3 distinct seeds")
    train_seeds, calibration_seed, test_seed = seeds[:-2], seeds[-2], seeds[-1]
    cfg = bundle["config"]

    def rows(selected):
        features, targets, persistence = [], [], []
        for run in bundle["results"]:
            if run["seed"] not in selected:
                continue
            states = {(r["minute"], r["server"]): r for r in run["trajectory"]}
            duration = max(t for t, _ in states) + 1
            for minute in range(duration - 1):
                mean = np.mean([states[minute, s]["temperature_c"] for s in (1, 2, 3)])
                ambient = cfg["ambient_c"] + cfg["ambient_rise_c"] * minute / duration
                for server in (1, 2, 3):
                    r = states[minute, server]
                    features.append([1, r["temperature_c"], r["cpu_pct"], r["cooling_intensity"], ambient, mean])
                    targets.append(states[minute + 1, server]["temperature_c"])
                    persistence.append(r["temperature_c"])
        return np.array(features), np.array(targets), np.array(persistence)

    train_x, train_y, _ = rows(train_seeds)
    # Minimum-norm fit handles a constant ambient/intercept without an unstable inverse.
    coefficients = np.linalg.lstsq(train_x, train_y, rcond=None)[0]
    cal_x, cal_y, _ = rows([calibration_seed])
    radius = float(np.quantile(np.abs(cal_y - cal_x @ coefficients), 0.95))
    test_x, test_y, persistence = rows([test_seed])
    prediction = test_x @ coefficients

    def scores(predicted):
        error = predicted - test_y
        return {"mae_c": float(np.mean(np.abs(error))), "rmse_c": float(np.sqrt(np.mean(error ** 2)))}

    return {"task": "one-minute-ahead simulator state forecast", "model": "linear least squares",
            "config_hash": bundle["config_hash"], "features": FEATURES,
            "coefficients": coefficients.tolist(), "train_seeds": train_seeds,
            "calibration_seed": calibration_seed, "test_seed": test_seed,
            "train_samples": len(train_y), "test_samples": len(test_y),
            "model_scores": scores(prediction), "persistence_scores": scores(persistence),
            "calibration_absolute_residual_q95_c": radius,
            "test_interval_coverage_pct": float(100 * np.mean(np.abs(test_y - prediction) <= radius)),
            "limitation": "Synthetic true-state inputs; coverage is empirical, not a safety guarantee. Validate on real sensor data before operational use."}
