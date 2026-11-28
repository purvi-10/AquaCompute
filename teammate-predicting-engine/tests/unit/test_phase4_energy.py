"""Phase 4 tests: GPU energy calculation, band scaling, duration checks, and isolation."""

from __future__ import annotations

import inspect
import math
from unittest.mock import MagicMock

import pytest

from app.errors import ValidationDomainError
from app.services import energy_service
from app.services.energy_service import ENERGY_BOUNDARY, EnergyService, compute_gpu_energy_from_power


def test_exact_energy_and_band_scaling() -> None:
    res = compute_gpu_energy_from_power(
        mean_gpu_power_w=3456.0,
        lower_w=2456.0,
        upper_w=4456.0,
        duration_seconds=3600.0,
        max_duration_seconds=86400,
    )
    assert math.isclose(res["value_kwh"], 3.456, rel_tol=1e-9)
    assert math.isclose(res["empirical_validation_error"]["lower_kwh"], 2.456, rel_tol=1e-9)
    assert math.isclose(res["empirical_validation_error"]["upper_kwh"], 4.456, rel_tol=1e-9)
    assert res["boundary"] == ENERGY_BOUNDARY
    assert res["is_complete_it_energy"] is False
    assert any("900 s" in w for w in res["warnings"])


def test_duration_under_or_equal_900s_no_extrapolation_warning() -> None:
    res = compute_gpu_energy_from_power(
        mean_gpu_power_w=2000.0,
        lower_w=1500.0,
        upper_w=2500.0,
        duration_seconds=900.0,
    )
    assert math.isclose(res["value_kwh"], 0.5, rel_tol=1e-9)
    assert not any("900 s" in w for w in res["warnings"])


@pytest.mark.parametrize("bad_dur", [0, -10, 86401, float("nan"), float("inf"), True, "100"])
def test_invalid_durations_rejected(bad_dur) -> None:
    with pytest.raises(ValidationDomainError) as exc_info:
        compute_gpu_energy_from_power(
            mean_gpu_power_w=2000.0,
            lower_w=1500.0,
            upper_w=2500.0,
            duration_seconds=bad_dur,
            max_duration_seconds=86400,
        )
    assert exc_info.value.code == "VALIDATION_ERROR"


def test_energy_service_with_mock_predictor_and_no_water_coupling() -> None:
    mock_pred = MagicMock()
    mock_pred.predict_gpu_power.return_value = {
        "prediction": {
            "mean_gpu_power_w": 3456.0,
            "boundary": "Sum of 8 GPU board power readings.",
            "gpu_count": 8,
        },
        "empirical_validation_error": {
            "basis": "p90",
            "n_sessions": 32,
            "statistic": "90th_percentile_absolute_error",
            "scope": "pooled",
            "lower_w": 2456.0,
            "upper_w": 4456.0,
            "display_text": "test",
            "caveat": "test caveat",
        },
        "input_check": {"support_status": "supported", "warnings": []},
        "model": {"model_id": "m", "version": "1", "trained_on": "32", "region_note": "global"},
        "mock": False,
    }
    svc = EnergyService(mock_pred, max_duration_seconds=86400)
    out = svc.estimate_gpu_energy({"hardware": "H100"}, 3600)
    assert math.isclose(out["gpu_energy"]["value_kwh"], 3.456, rel_tol=1e-9)
    assert out["gpu_energy"]["is_complete_it_energy"] is False

    src = inspect.getsource(energy_service)
    assert "water_service" not in src
    assert "PUE" not in src and "WUE" not in src
