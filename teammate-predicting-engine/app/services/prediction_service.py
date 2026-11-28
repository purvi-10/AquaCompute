"""Runtime GPU power prediction service (strictly decoupled from ml/)."""

from __future__ import annotations

from typing import Any

import pandas as pd

from app.errors import ModuleUnavailableError
from app.services.input_validation import validate_workload_input
from app.services.model_loader import LoadedModelBundle

POWER_BOUNDARY = (
    "Sum of 8 GPU board power readings. Excludes CPU, memory, networking, cooling and facility overhead."
)


class PredictionService:
    """Predicts 8-GPU board mean power from validated pre-execution workload configuration."""

    def __init__(self, bundle: LoadedModelBundle) -> None:
        self.bundle = bundle

    @property
    def is_ready(self) -> bool:
        return bool(self.bundle.available and self.bundle.pipeline is not None and self.bundle.metadata is not None)

    def _require_ready(self) -> tuple[Any, dict[str, Any]]:
        if not self.is_ready:
            raise ModuleUnavailableError("model", self.bundle.error_reason or "Model bundle not loaded.")
        return self.bundle.pipeline, self.bundle.metadata  # type: ignore[return-value]

    def get_model_info(self) -> dict[str, Any]:
        _, meta = self._require_ready()
        return {
            "model_id": meta["model_id"],
            "version": meta["version"],
            "trained_on": meta["trained_on"],
            "region_note": meta["region_note"],
            "boundary": meta.get("boundary", POWER_BOUNDARY),
            "limitations": meta.get("limitations", []),
        }

    def get_model_options(self) -> dict[str, Any]:
        _, meta = self._require_ready()
        domain = meta["supported_domain"]
        return {
            "hardware": domain["hardware"],
            "supported_combinations": domain["supported_combinations"],
            "tasks": domain["tasks"],
        }

    def predict_gpu_power(self, workload: dict[str, Any]) -> dict[str, Any]:
        pipeline, meta = self._require_ready()
        feature_cols: list[str] = list(meta["features"])
        domain: dict[str, Any] = meta["supported_domain"]

        validated = validate_workload_input(workload, domain, feature_cols)
        X_df = pd.DataFrame([validated.features], columns=feature_cols)
        mean_power_w = float(pipeline.predict(X_df)[0])

        band = meta["empirical_error_band"]
        scope = band.get("scope", "pooled")
        hw = validated.features["hardware"]
        if scope == "per_hardware" and hw in band.get("per_hardware_error_w", {}):
            err_w = float(band["per_hardware_error_w"][hw])
            n_sessions = int(band.get("per_hardware_n_sessions", {}).get(hw, band["n_sessions"]))
        else:
            err_w = float(band["pooled_error_w"])
            n_sessions = int(band["n_sessions"])

        lower_w = max(0.0, mean_power_w - err_w)
        upper_w = mean_power_w + err_w
        display_text = (
            f"{band['percentile']}th-percentile absolute out-of-fold error: {err_w:.2f} W "
            f"({scope}, n={n_sessions}; centered interval {lower_w:.1f} to {upper_w:.1f} W) — "
            "empirical historical error statistic, not a prediction interval or accuracy guarantee."
        )

        return {
            "prediction": {
                "mean_gpu_power_w": round(mean_power_w, 3),
                "boundary": meta.get("boundary", POWER_BOUNDARY),
                "gpu_count": 8,
            },
            "empirical_validation_error": {
                "basis": band["basis"],
                "n_sessions": n_sessions,
                "statistic": band["statistic"],
                "scope": scope,
                "lower_w": round(lower_w, 3),
                "upper_w": round(upper_w, 3),
                "display_text": display_text,
                "caveat": band["caveat"],
            },
            "input_check": {
                "support_status": validated.support_status,
                "warnings": validated.warnings,
            },
            "model": {
                "model_id": meta["model_id"],
                "version": meta["version"],
                "trained_on": meta["trained_on"],
                "region_note": meta["region_note"],
            },
            "mock": False,
        }
