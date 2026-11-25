"""Contract tests: verify OpenAPI schema and validate docs/examples/*.json against Pydantic models."""

from __future__ import annotations

import json

import pytest

from app.config import PROJECT_ROOT
from app.schemas.analysis import CombinedAnalysisResponse
from app.schemas.aware import AwareCharacterizeResponse, AwareLookupResponse
from app.schemas.common import HealthResponse
from app.schemas.router import RouterRouteResponse
from app.schemas.water import WaterAccountResponse, WaterScenariosResponse
from app.schemas.workload import (
    EstimateGpuEnergyResponse,
    ModelInfoResponse,
    ModelOptionsResponse,
    PredictGpuPowerResponse,
)

EXAMPLE_SCHEMA_MAP = {
    "health.json": HealthResponse,
    "model_info.json": ModelInfoResponse,
    "model_options.json": ModelOptionsResponse,
    "predict_gpu_power.json": PredictGpuPowerResponse,
    "estimate_gpu_energy.json": EstimateGpuEnergyResponse,
    "water_scenarios.json": WaterScenariosResponse,
    "water_account_illustrative.json": WaterAccountResponse,
    "aware_lookup_bhubaneswar.json": AwareLookupResponse,
    "aware_characterize_illustrative.json": AwareCharacterizeResponse,
    "router_route_mock.json": RouterRouteResponse,
    "analysis_combined.json": CombinedAnalysisResponse,
}


def test_openapi_json_contains_all_endpoints() -> None:
    openapi_path = PROJECT_ROOT / "docs" / "openapi.json"
    assert openapi_path.is_file(), "docs/openapi.json missing; run scripts/export_openapi.py"
    spec = json.loads(openapi_path.read_text(encoding="utf-8"))
    expected_paths = {
        "/api/v1/health",
        "/api/v1/model/info",
        "/api/v1/model/options",
        "/api/v1/predict/gpu-power",
        "/api/v1/estimate/gpu-energy",
        "/api/v1/water/scenarios",
        "/api/v1/water/account",
        "/api/v1/aware/lookup",
        "/api/v1/aware/characterize",
        "/api/v1/router/route",
        "/api/v1/analysis/combined",
    }
    assert expected_paths.issubset(set(spec["paths"].keys()))


@pytest.mark.parametrize("filename,schema_cls", list(EXAMPLE_SCHEMA_MAP.items()))
def test_example_json_validates_against_schema(filename: str, schema_cls) -> None:
    ex_path = PROJECT_ROOT / "docs" / "examples" / filename
    assert ex_path.is_file(), f"Missing example file: {ex_path}"
    data = json.loads(ex_path.read_text(encoding="utf-8"))
    parsed = schema_cls.model_validate(data["response"])
    assert parsed.request_id
