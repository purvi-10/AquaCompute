"""Phase 9 end-to-end workflow test covering all scientific boundaries and endpoints."""

from __future__ import annotations

import math

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app
from app.services.energy_service import EnergyService
from app.services.model_loader import LoadedModelBundle
from app.services.prediction_service import PredictionService


def test_full_end_to_end_workflow() -> None:
    settings = get_settings()
    if (
        not settings.model_path.is_file()
        or settings.infrastructure_csv_path is None
        or settings.aware_gpkg_path is None
    ):
        pytest.skip("Real model or raw data files not present for full E2E workflow.")

    app = create_app(settings)
    with TestClient(app) as client:
        # 1. Health
        h = client.get("/api/v1/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"
        assert h.json()["contract_version"] == "1.0"

        # 2. Options
        opts = client.get("/api/v1/model/options")
        assert opts.status_code == 200
        assert set(opts.json()["hardware"]) == {"B200", "H100"}

        # 3. Supported prediction
        pred = client.post(
            "/api/v1/predict/gpu-power",
            json={
                "workload": {
                    "hardware": "H100",
                    "task": "image_generation",
                    "model_size_level": "128",
                    "batch_size": 128,
                    "image_size": 32,
                }
            },
        )
        assert pred.status_code == 200
        assert pred.json()["prediction"]["gpu_count"] == 8
        assert pred.json()["input_check"]["support_status"] == "supported"

        # 4. Energy estimate (>900 s warning present, not complete IT energy)
        eng = client.post(
            "/api/v1/estimate/gpu-energy",
            json={
                "workload": {
                    "hardware": "B200",
                    "task": "llm_text_generation",
                    "model_size_level": "8B",
                    "batch_size": 16,
                    "sequence_length": 2048,
                    "zero_stage": "z3",
                },
                "duration_seconds": 3600,
            },
        )
        assert eng.status_code == 200
        assert eng.json()["gpu_energy"]["is_complete_it_energy"] is False
        assert any("900 s" in w for w in eng.json()["warnings"])

        # 5. Unsupported hardware, missing field, out-of-range -> 422, no prediction
        for bad_workload, code in [
            (
                {
                    "hardware": "RTX3060",
                    "task": "image_generation",
                    "model_size_level": "128",
                    "batch_size": 128,
                    "image_size": 32,
                },
                "UNSUPPORTED_CATEGORY",
            ),
            (
                {"hardware": "H100", "task": "image_generation", "model_size_level": "128", "batch_size": 128},
                "MISSING_REQUIRED_FEATURE",
            ),
            (
                {
                    "hardware": "H100",
                    "task": "image_generation",
                    "model_size_level": "128",
                    "batch_size": 128,
                    "image_size": 128,  # H100 max image_size is 64
                },
                "OUT_OF_SUPPORTED_RANGE",
            ),
        ]:
            bad = client.post("/api/v1/predict/gpu-power", json={"workload": bad_workload})
            assert bad.status_code == 422
            assert bad.json()["error"]["code"] == code
            assert "prediction" not in bad.json()

        # 6. Water: illustrative SC004 + unconfirmed real SC001
        w_ill = client.post(
            "/api/v1/water/account",
            json={"scenario_id": "SC004", "it_energy_kwh": 10.0, "it_energy_boundary": "illustrative_demo"},
        )
        assert w_ill.status_code == 200
        assert w_ill.json()["total_water"]["status"] == "illustrative"
        assert math.isclose(w_ill.json()["total_water"]["value_litres"], 26.0)

        w_real = client.post(
            "/api/v1/water/account",
            json={"scenario_id": "SC001", "it_energy_kwh": 100.0, "it_energy_boundary": "full_it_equipment"},
        )
        assert w_real.status_code == 200
        assert w_real.json()["site_water"]["status"] == "unconfirmed_basis"
        assert w_real.json()["total_water"]["status"] == "unavailable"
        assert w_real.json()["total_water"]["value_litres"] is None

        # 7. Rejected GPU-only boundary
        w_gpu = client.post(
            "/api/v1/water/account",
            json={"scenario_id": "SC004", "it_energy_kwh": 5.0, "it_energy_boundary": "gpu_only"},
        )
        assert w_gpu.status_code == 422
        assert w_gpu.json()["error"]["code"] == "IT_ENERGY_BOUNDARY_REJECTED"

        # 8. AWARE lookup for Bhubaneswar demonstration point
        aw = client.post(
            "/api/v1/aware/lookup",
            json={"latitude": 20.296, "longitude": 85.825, "resolution": "basin"},
        )
        assert aw.status_code == 200
        assert aw.json()["status"] == "matched"
        assert aw.json()["basin_id"] == 45858
        assert math.isclose(aw.json()["cf"]["value"], 5.66, rel_tol=1e-6)
        assert aw.json()["location"]["is_demonstration_point"] is True

        # 9. Characterization refused for unconfirmed water
        aw_bad = client.post(
            "/api/v1/aware/characterize",
            json={
                "water_consumed_litres": 38.0,
                "water_basis": "unconfirmed",
                "location": {"latitude": 20.296, "longitude": 85.825},
            },
        )
        assert aw_bad.status_code == 422
        assert aw_bad.json()["error"]["code"] == "NOT_CONSUMPTION_BASIS"

        # 10. Combined endpoint with all sections
        comb = client.post(
            "/api/v1/analysis/combined",
            json={
                "workload": {
                    "hardware": "H100",
                    "task": "image_generation",
                    "model_size_level": "128",
                    "batch_size": 128,
                    "image_size": 32,
                },
                "duration_seconds": 900,
                "water": {"scenario_id": "SC004", "it_energy_kwh": 10.0, "it_energy_boundary": "illustrative_demo"},
                "location": {"latitude": 20.296, "longitude": 85.825},
            },
        )
        assert comb.status_code == 200
        cj = comb.json()
        assert cj["gpu_energy"]["status"] == "predicted"
        assert cj["water"]["status"] == "illustrative"
        assert cj["scarcity"]["status"] == "illustrative"
        assert cj["integrity"]["gpu_energy_used_in_water_calculation"] is False
        assert cj["integrity"]["gpu_energy_is_complete_it_energy"] is False

        # 11. Combined endpoint with model module disabled -> HTTP 200, gpu_energy unavailable
        orig_pred = app.state.prediction_service
        orig_eng = app.state.energy_service
        try:
            disabled_pred = PredictionService(LoadedModelBundle(False, None, None, "disabled for e2e test"))
            app.state.prediction_service = disabled_pred
            app.state.energy_service = EnergyService(disabled_pred)
            comb_deg = client.post(
                "/api/v1/analysis/combined",
                json={
                    "workload": {
                        "hardware": "H100",
                        "task": "image_generation",
                        "model_size_level": "128",
                        "batch_size": 128,
                        "image_size": 32,
                    },
                    "duration_seconds": 900,
                    "water": {"scenario_id": "SC004", "it_energy_kwh": 10.0, "it_energy_boundary": "illustrative_demo"},
                    "location": {"latitude": 20.296, "longitude": 85.825},
                },
            )
            assert comb_deg.status_code == 200
            assert comb_deg.json()["gpu_energy"]["status"] == "unavailable"
            assert comb_deg.json()["water"]["status"] == "illustrative"
            assert comb_deg.json()["scarcity"]["status"] == "illustrative"
        finally:
            app.state.prediction_service = orig_pred
            app.state.energy_service = orig_eng

        # 12. Router in mock mode
        rt = client.post("/api/v1/router/route", json={"payload": {"regions": ["us-east", "odisha"]}})
        assert rt.status_code == 200
        assert rt.json()["mock"] is True
        assert rt.json()["status"] == "mock"
        assert rt.json()["result"] == {"echo": {"regions": ["us-east", "odisha"]}}
