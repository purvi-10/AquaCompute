"""GPU component energy estimation service (strictly decoupled from water accounting)."""

from __future__ import annotations

import math
from typing import Any

from app.errors import ValidationDomainError
from app.services.prediction_service import PredictionService

ENERGY_BOUNDARY = "GPU components only. Not complete IT energy."
OBSERVED_SESSION_WINDOW_S = 900.0


def compute_gpu_energy_from_power(
    mean_gpu_power_w: float,
    lower_w: float,
    upper_w: float,
    duration_seconds: float,
    max_duration_seconds: int = 86400,
) -> dict[str, Any]:
    """Convert mean 8-GPU power (W) and duration (s) into GPU-component kWh."""
    if isinstance(duration_seconds, bool) or not isinstance(duration_seconds, (int, float)):
        raise ValidationDomainError(
            "VALIDATION_ERROR",
            "duration_seconds must be a positive number.",
            {"duration_seconds": duration_seconds},
        )
    dur = float(duration_seconds)
    if not math.isfinite(dur) or dur <= 0.0:
        raise ValidationDomainError(
            "VALIDATION_ERROR",
            "duration_seconds must be strictly greater than 0.",
            {"duration_seconds": duration_seconds},
        )
    if dur > float(max_duration_seconds):
        raise ValidationDomainError(
            "VALIDATION_ERROR",
            f"duration_seconds ({dur}) exceeds maximum allowed ({max_duration_seconds} s).",
            {"duration_seconds": dur, "max_duration_seconds": max_duration_seconds},
        )

    energy_kwh = (mean_gpu_power_w * dur) / 3_600_000.0
    lower_kwh = (lower_w * dur) / 3_600_000.0
    upper_kwh = (upper_w * dur) / 3_600_000.0

    warnings = [
        "Assumes steady average 8-GPU power over the requested duration.",
    ]
    if dur > OBSERVED_SESSION_WINDOW_S:
        warnings.append(
            f"Requested duration ({dur:.1f} s) exceeds the 900 s (15-minute) observed training "
            "session window; steady-power extrapolation beyond 900 s is unverified."
        )

    return {
        "value_kwh": round(energy_kwh, 6),
        "formula": "mean_gpu_power_w * duration_seconds / 3_600_000",
        "boundary": ENERGY_BOUNDARY,
        "is_complete_it_energy": False,
        "empirical_validation_error": {
            "lower_kwh": round(lower_kwh, 6),
            "upper_kwh": round(upper_kwh, 6),
            "caveat": (
                "Scaled from the 90th-percentile absolute out-of-fold error under a steady-power assumption; "
                "empirical historical error statistic, NOT a prediction interval or accuracy guarantee."
            ),
        },
        "warnings": warnings,
    }


class EnergyService:
    """Estimates GPU-component energy (kWh) from workload configuration and duration."""

    def __init__(
        self,
        prediction_service: PredictionService,
        max_duration_seconds: int = 86400,
    ) -> None:
        self.prediction_service = prediction_service
        self.max_duration_seconds = max_duration_seconds

    def estimate_gpu_energy(self, workload: dict[str, Any], duration_seconds: float) -> dict[str, Any]:
        # Validate duration first so invalid durations fail fast with 422
        if isinstance(duration_seconds, bool) or not isinstance(duration_seconds, (int, float)):
            raise ValidationDomainError(
                "VALIDATION_ERROR",
                "duration_seconds must be a positive number.",
                {"duration_seconds": duration_seconds},
            )
        dur = float(duration_seconds)
        if not math.isfinite(dur) or dur <= 0.0 or dur > float(self.max_duration_seconds):
            raise ValidationDomainError(
                "VALIDATION_ERROR",
                f"duration_seconds must be in (0, {self.max_duration_seconds}].",
                {"duration_seconds": duration_seconds, "max_duration_seconds": self.max_duration_seconds},
            )

        power_resp = self.prediction_service.predict_gpu_power(workload)
        mean_w = float(power_resp["prediction"]["mean_gpu_power_w"])
        band = power_resp["empirical_validation_error"]
        energy_block = compute_gpu_energy_from_power(
            mean_gpu_power_w=mean_w,
            lower_w=float(band["lower_w"]),
            upper_w=float(band["upper_w"]),
            duration_seconds=dur,
            max_duration_seconds=self.max_duration_seconds,
        )
        warnings = list(energy_block.pop("warnings"))
        warnings.extend(power_resp["input_check"]["warnings"])

        return {
            "gpu_energy": energy_block,
            "power": power_resp,
            "input_check": power_resp["input_check"],
            "warnings": warnings,
        }
