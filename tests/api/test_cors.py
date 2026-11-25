"""Phase 8 tests: CORS origin enforcement."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.aware_service import AwareService, LoadedAwareData
from app.services.energy_service import EnergyService
from app.services.model_loader import LoadedModelBundle
from app.services.prediction_service import PredictionService
from app.services.router_client import MockRouterClient
from app.services.water_service import LoadedWaterData, WaterService


def test_cors_allows_configured_origins_and_rejects_others(tmp_path: Path) -> None:
    cfg = Settings(
        AQUACOMPUTE_DATA_DIR=str(tmp_path),
        AQUACOMPUTE_CORS_ORIGINS="http://localhost:3000,http://localhost:5173",
    )
    app = create_app(cfg)
    app.state.prediction_service = PredictionService(LoadedModelBundle(False, None, None, "test"))
    app.state.energy_service = EnergyService(app.state.prediction_service)
    app.state.water_service = WaterService(LoadedWaterData(False, {}, "test"))
    app.state.aware_service = AwareService(LoadedAwareData(False, error_reason="test"))
    app.state.router_client = MockRouterClient()

    with TestClient(app) as client:
        for origin in ("http://localhost:3000", "http://localhost:5173"):
            r = client.options(
                "/api/v1/health",
                headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
            )
            assert r.status_code == 200
            assert r.headers.get("access-control-allow-origin") == origin

        r_bad = client.options(
            "/api/v1/health",
            headers={"Origin": "http://evil.example.com", "Access-Control-Request-Method": "GET"},
        )
        assert r_bad.headers.get("access-control-allow-origin") is None
