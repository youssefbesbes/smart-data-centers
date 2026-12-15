"""One validated configuration shared by experiments, monitoring and documents."""
from dataclasses import asdict, dataclass, fields
import math


@dataclass(frozen=True)
class Config:
    duration_min: int = 180
    sampling_min: int = 3
    ambient_c: float = 22.0
    warning_c: float = 35.0
    critical_c: float = 45.0
    stop_c: float = 33.0
    cooling_c_per_min: float = 1.0
    cooling_kw: float = 3.5
    topology: str = "shared"
    predictive_horizon_min: float = 10.0
    ambient_rise_c: float = 0.0
    coupling: float = 0.01
    seed: int = 42
    failure_start_min: int = -1
    failure_duration_min: int = 20
    sensor_dropout_probability: float = 0.0
    sensor_spike_probability: float = 0.0
    network_delay_min: int = 0
    sustained_seconds: int = 30
    stale_seconds: int = 30

    def __post_init__(self):
        integer_fields = ("duration_min", "sampling_min", "seed", "failure_start_min",
                          "failure_duration_min", "network_delay_min", "sustained_seconds", "stale_seconds")
        for field in fields(self):
            value = getattr(self, field.name)
            if field.name == "topology":
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"{field.name} must be finite and numeric")
            if field.name in integer_fields and not isinstance(value, int):
                raise ValueError(f"{field.name} must be an integer")
        if not self.stop_c < self.warning_c < self.critical_c:
            raise ValueError("Require stop_c < warning_c < critical_c")
        if not 15 <= self.duration_min <= 1440 or not 1 <= self.sampling_min <= 30:
            raise ValueError("Duration must be 15–1440 min and sampling 1–30 min")
        if self.sampling_min > self.duration_min or self.seed < 0:
            raise ValueError("Invalid sampling period or seed")
        if self.topology not in ("shared", "independent"):
            raise ValueError("Topology must be shared or independent")
        if not -20 <= self.ambient_c <= 60 or not -20 <= self.ambient_rise_c <= 30:
            raise ValueError("Ambient settings outside supported simulation range")
        if not 0 < self.cooling_c_per_min <= 5 or not 0 < self.cooling_kw <= 50:
            raise ValueError("Cooling parameters must be positive and within limits")
        if not 0 <= self.coupling <= 0.1 or not 0 <= self.network_delay_min <= 30:
            raise ValueError("Invalid coupling or network delay")
        if not 0 < self.predictive_horizon_min <= 60:
            raise ValueError("Prediction horizon must be 0–60 min")
        if self.failure_start_min < -1 or self.failure_duration_min < 0:
            raise ValueError("Invalid failure interval")
        if not 1 <= self.sustained_seconds <= 3600 or not 5 <= self.stale_seconds <= 3600:
            raise ValueError("Invalid monitoring timeouts")
        for name in ("sensor_dropout_probability", "sensor_spike_probability"):
            if not 0 <= getattr(self, name) <= 0.8:
                raise ValueError(f"{name} must be between 0 and 0.8")

    @classmethod
    def from_dict(cls, data):
        unknown = set(data) - {field.name for field in fields(cls)}
        if unknown:
            raise ValueError(f"Unknown settings: {', '.join(sorted(unknown))}")
        return cls(**data)

    def to_dict(self):
        return asdict(self)


def classify(temperature, cfg):
    if temperature >= cfg.critical_c:
        return "CRITICAL"
    if temperature >= cfg.warning_c:
        return "WARNING"
    return "NORMAL"
