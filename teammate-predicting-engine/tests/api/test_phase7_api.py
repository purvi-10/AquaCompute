"""Phase 7 API tests: synthetic dependency-injected suite, error codes, and real-artefact checks."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import geopandas as gpd
import joblib
import numpy as np
import pandas as pd
import pytest
import sklearn
from fastapi.testclient import TestClient
from pyproj import Transformer
from shapely.geometry import Polygon
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.pipeline import Pipeline

from app.config import PROJECT_ROOT, Settings, get_settings
from app.errors import RouterBadResponseError, RouterTimeoutError
from app.main import create_app
from app.services.aware_service import AwareService, load_aware_data
from app.services.energy_service import EnergyService
from app.services.model_loader import LoadedModelBundle, load_model_bundle
from app.services.prediction_service import PredictionService
from app.services.router_client import MockRouterClient, RouterClient
from app.services.water_service import WaterService, load_water_scenarios
from ml.evaluation.config import FEATURE_COLUMNS
from ml.evaluation.evaluate import make_preprocessor
from ml.training.train import build_supported_domain


def _build_synthetic_app_state(tmp_path: Path):
    # Synthetic model
    rows = [
        ("S1", "H100", "image_generation", "128", 128, 32, None, None, 1800.0),
        ("S2", "H100", "image_generation", "128", 512, 64, None, None, 2500.0),
        ("S3", "B200", "llm_text_generation", "8B", 16, None, 2048, "z3", 4500.0),
        ("S4", "B200", "llm_text_generation", "8B", 32, None, 4096, "z1", 5200.0),
    ]
    df = pd.DataFrame(
        rows,
        columns=[
            "session_id",
            "hardware",
            "task",
            "model_size_level",
            "batch_size",
            "image_size",
            "sequence_length",
            "zero_stage",
            "mean_gpu_power_w",
        ],
    )
    X = df[list(FEATURE_COLUMNS)].copy()
    for c in ("hardware", "task", "model_size_level", "zero_stage"):
        X[c] = X[c].astype(object).where(X[c].notna(), None)
    for c in ("batch_size", "image_size", "sequence_length"):
        X[c] = pd.to_numeric(X[c], errors="coerce").astype(float)
    pipe = Pipeline(
        [("prep", make_preprocessor()), ("model", GradientBoostingRegressor(n_estimators=10, random_state=42))]
    )
    pipe.fit(X, df["mean_gpu_power_w"].to_numpy())
    mpath = tmp_path / "m.joblib"
    jpath = tmp_path / "m.json"
    joblib.dump(pipe, mpath)
    meta = {
        "model_id": "syn-api-model",
        "version": "1.0.0",
        "trained_on": "4 synthetic sessions",
        "region_note": "Global workload model; not India-trained or India-validated.",
        "boundary": "Sum of 8 GPU board power readings. Excludes CPU, memory, networking, cooling and facility overhead.",
        "features": list(FEATURE_COLUMNS),
        "library_versions": {
            "scikit_learn": sklearn.__version__,
            "joblib": joblib.__version__,
            "pandas": pd.__version__,
            "numpy": np.__version__,
        },
        "model_sha256": hashlib.sha256(mpath.read_bytes()).hexdigest(),
        "empirical_error_band": {
            "basis": "leave_one_session_out_abs_error_p90",
            "percentile": 90,
            "statistic": "90th_percentile_absolute_error",
            "scope": "pooled",
            "pooled_error_w": 200.0,
            "n_sessions": 4,
            "caveat": "Empirical validation range; NOT a confidence interval.",
        },
        "limitations": ["synthetic test fixture"],
        "supported_domain": build_supported_domain(df),
    }
    jpath.write_text(json.dumps(meta), encoding="utf-8")

    # Synthetic water CSV
    wcsv = tmp_path / "infra.csv"
    pd.DataFrame(
        [
            {
                "scenario_id": "SC_ILL",
                "location": "Illustrative",
                "country": None,
                "WUE_L_per_kWh": 0.5,
                "WUE_metric_type": "illustrative_assumption",
                "PUE": 1.5,
                "grid_WCF_L_per_kWh": 2.0,
                "geographic_scope": "not applicable",
                "measurement_boundary": "Site (direct) water only. Excludes indirect electricity-generation water.",
                "data_status": "illustrative",
            },
            {
                "scenario_id": "SC_UNC",
                "location": "Unconfirmed",
                "country": "United States",
                "WUE_L_per_kWh": 0.38,
                "WUE_metric_type": "unconfirmed",
                "PUE": 1.16,
                "grid_WCF_L_per_kWh": None,
                "geographic_scope": "state",
                "measurement_boundary": "Site (direct) water only. Excludes indirect electricity-generation water.",
                "data_status": "published",
            },
        ]
    ).to_csv(wcsv, index=False)

    # Synthetic AWARE GPKG
    tr = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
    pts = [tr.transform(x, y) for x, y in [(85, 20), (86, 20), (86, 21), (85, 21), (85, 20)]]
    gdf = gpd.GeoDataFrame(
        {"Basin_ID": [45858], "CF_annual_unspecified": [5.66]},
        geometry=[Polygon(pts)],
        crs="EPSG:3857",
    )
    gpkg = tmp_path / "aware.gpkg"
    gdf.to_file(gpkg, layer="syn", driver="GPKG")

    return mpath, jpath, wcsv, gpkg


def _make_synthetic_app(tmp_path: Path, model_available: bool = True):
    mpath, jpath, wcsv, gpkg = _build_synthetic_app_state(tmp_path)
    app = create_app(Settings(AQUACOMPUTE_DATA_DIR=str(tmp_path)))
    if model_available:
        bundle = load_model_bundle(mpath, jpath)
    else:
        bundle = LoadedModelBundle(available=False, pipeline=None, metadata=None, error_reason="missing model")
    app.state.prediction_service = PredictionService(bundle)
    app.state.energy_service = EnergyService(app.state.prediction_service, max_duration_seconds=86400)
    app.state.water_service = WaterService(load_water_scenarios(wcsv))
    app.state.aware_service = AwareService(load_aware_data(gpkg))
    app.state.router_client = MockRouterClient()
    return app


def test_app_never_imports_ml_package() -> None:
    app_dir = PROJECT_ROOT / "app"
    for py_file in app_dir.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("ml"), f"{py_file} imports {alias.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith("ml"), f"{py_file} imports from {node.module}"


def test_all_endpoints_and_error_codes(tmp_path: Path) -> None:
    app = _make_synthetic_app(tmp_path)
    with TestClient(app) as client:
        # 1. Health
        h = client.get("/api/v1/health")
        assert h.status_code == 200
        assert h.headers.get("X-Request-ID") == h.json()["request_id"]
        assert h.json()["status"] == "ok"
        assert h.json()["modules"]["router"] == "mock"

        # 2. Model info & options
        assert client.get("/api/v1/model/info").status_code == 200
        assert client.get("/api/v1/model/options").status_code == 200

        # 3. Valid predict + energy
        p = client.post(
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
        assert p.status_code == 200
        assert p.json()["mock"] is False

        e = client.post(
            "/api/v1/estimate/gpu-energy",
            json={
                "workload": {
                    "hardware": "H100",
                    "task": "image_generation",
                    "model_size_level": "128",
                    "batch_size": 128,
                    "image_size": 32,
                },
                "duration_seconds": 1800,
            },
        )
        assert e.status_code == 200
        assert e.json()["gpu_energy"]["is_complete_it_energy"] is False

        # 4. 422 error codes with no prediction
        bad_cases = [
            ("/api/v1/predict/gpu-power", {"wrong": {}}, "VALIDATION_ERROR"),
            (
                "/api/v1/predict/gpu-power",
                {"workload": {"hardware": "H100", "task": "image_generation", "model_size_level": "128", "batch_size": 128}},
                "MISSING_REQUIRED_FEATURE",
            ),
            (
                "/api/v1/predict/gpu-power",
                {"workload": {"hardware": "TPU", "task": "image_generation", "model_size_level": "128", "batch_size": 128, "image_size": 32}},
                "UNSUPPORTED_CATEGORY",
            ),
            (
                "/api/v1/predict/gpu-power",
                {"workload": {"hardware": "H100", "task": "llm_text_generation", "model_size_level": "8B", "batch_size": 16, "sequence_length": 2048, "zero_stage": "z3"}},
                "UNSUPPORTED_COMBINATION",
            ),
            (
                "/api/v1/predict/gpu-power",
                {"workload": {"hardware": "H100", "task": "image_generation", "model_size_level": "128", "batch_size": 4096, "image_size": 32}},
                "OUT_OF_SUPPORTED_RANGE",
            ),
            (
                "/api/v1/water/account",
                {"scenario_id": "SC_ILL", "it_energy_kwh": 10.0, "it_energy_boundary": "gpu_only"},
                "IT_ENERGY_BOUNDARY_REJECTED",
            ),
            (
                "/api/v1/aware/characterize",
                {"water_consumed_litres": 10.0, "water_basis": "withdrawal", "location": {"latitude": 20.5, "longitude": 85.5}},
                "NOT_CONSUMPTION_BASIS",
            ),
        ]
        for path, body, expected_code in bad_cases:
            r = client.post(path, json=body)
            assert r.status_code == 422
            err = r.json()["error"]
            assert err["code"] == expected_code
            assert err["request_id"]
            assert "prediction" not in r.json()
            assert "Traceback" not in r.text

        # 5. 404 UNKNOWN_SCENARIO
        r404 = client.post(
            "/api/v1/water/account",
            json={"scenario_id": "NOPE", "it_energy_kwh": 10.0, "it_energy_boundary": "full_it_equipment"},
        )
        assert r404.status_code == 404
        assert r404.json()["error"]["code"] == "UNKNOWN_SCENARIO"

        # 6. Water scenarios & account
        assert client.get("/api/v1/water/scenarios").status_code == 200
        wa = client.post(
            "/api/v1/water/account",
            json={"scenario_id": "SC_ILL", "it_energy_kwh": 10.0, "it_energy_boundary": "illustrative_demo"},
        )
        assert wa.status_code == 200
        assert wa.json()["inputs"]["derived_from_gpu_prediction"] is False

        # 7. AWARE lookup & characterize
        assert client.post("/api/v1/aware/lookup", json={"latitude": 20.296, "longitude": 85.825}).status_code == 200
        assert client.post(
            "/api/v1/aware/characterize",
            json={"water_consumed_litres": 35.0, "water_basis": "illustrative_demo", "location": {"latitude": 20.296, "longitude": 85.825}},
        ).status_code == 200

        # 8. Router mock
        rr = client.post("/api/v1/router/route", json={"payload": {"a": 1}})
        assert rr.status_code == 200
        assert rr.json()["mock"] is True
        assert rr.json()["result"] == {"echo": {"a": 1}}

        # 9. Combined endpoint (all sections, unconfirmed water -> scarcity unavailable, partial not_requested)
        comb = client.post(
            "/api/v1/analysis/combined",
            json={
                "workload": {"hardware": "H100", "task": "image_generation", "model_size_level": "128", "batch_size": 128, "image_size": 32},
                "duration_seconds": 900,
                "water": {"scenario_id": "SC_ILL", "it_energy_kwh": 10.0, "it_energy_boundary": "illustrative_demo"},
                "location": {"latitude": 20.296, "longitude": 85.825},
            },
        )
        assert comb.status_code == 200
        cjson = comb.json()
        assert cjson["gpu_energy"]["status"] == "predicted"
        assert cjson["water"]["status"] == "illustrative"
        assert cjson["scarcity"]["status"] == "illustrative"
        assert cjson["integrity"]["gpu_energy_used_in_water_calculation"] is False
        assert cjson["integrity"]["gpu_energy_is_complete_it_energy"] is False

        comb_unconf = client.post(
            "/api/v1/analysis/combined",
            json={
                "water": {"scenario_id": "SC_UNC", "it_energy_kwh": 10.0, "it_energy_boundary": "full_it_equipment"},
                "location": {"latitude": 20.296, "longitude": 85.825},
            },
        )
        assert comb_unconf.status_code == 200
        assert comb_unconf.json()["gpu_energy"]["status"] == "not_requested"
        assert comb_unconf.json()["scarcity"]["status"] == "unavailable"


def test_missing_model_degraded_health_503_and_combined_200(tmp_path: Path) -> None:
    app = _make_synthetic_app(tmp_path, model_available=False)
    with TestClient(app) as client:
        h = client.get("/api/v1/health")
        assert h.status_code == 200
        assert h.json()["status"] == "degraded"
        assert h.json()["modules"]["model"] == "unavailable"

        r503 = client.post(
            "/api/v1/predict/gpu-power",
            json={"workload": {"hardware": "H100", "task": "image_generation"}},
        )
        assert r503.status_code == 503
        assert r503.json()["error"]["code"] == "MODULE_UNAVAILABLE"

        comb = client.post(
            "/api/v1/analysis/combined",
            json={
                "workload": {"hardware": "H100", "task": "image_generation"},
                "duration_seconds": 900,
                "water": {"scenario_id": "SC_ILL", "it_energy_kwh": 10.0, "it_energy_boundary": "illustrative_demo"},
            },
        )
        assert comb.status_code == 200
        assert comb.json()["gpu_energy"]["status"] == "unavailable"
        assert comb.json()["water"]["status"] == "illustrative"


def test_router_errors_and_internal_500_no_stack_trace(tmp_path: Path) -> None:
    app = _make_synthetic_app(tmp_path)

    class BadRouter(RouterClient):
        mode = "real"

        def __init__(self, exc):
            self.exc = exc

        def route(self, payload):
            raise self.exc

    with TestClient(app, raise_server_exceptions=False) as client:
        app.state.router_client = BadRouter(RouterBadResponseError("invalid payload"))
        r502 = client.post("/api/v1/router/route", json={"payload": {}})
        assert r502.status_code == 502
        assert r502.json()["error"]["code"] == "ROUTER_BAD_RESPONSE"

        app.state.router_client = BadRouter(RouterTimeoutError("timed out"))
        r504 = client.post("/api/v1/router/route", json={"payload": {}})
        assert r504.status_code == 504
        assert r504.json()["error"]["code"] == "ROUTER_TIMEOUT"

        app.state.router_client = BadRouter(RuntimeError("secret internal stack trace detail"))
        r500 = client.post("/api/v1/router/route", json={"payload": {}})
        assert r500.status_code == 500
        assert r500.json()["error"]["code"] == "INTERNAL_ERROR"
        assert "Traceback" not in r500.text
        assert "secret internal stack trace detail" not in r500.text


def test_model_loaded_once_at_startup(tmp_path: Path) -> None:
    mpath, jpath, wcsv, gpkg = _build_synthetic_app_state(tmp_path)
    cfg = Settings(AQUACOMPUTE_DATA_DIR=str(tmp_path))
    with patch("app.main.load_model_bundle", return_value=load_model_bundle(mpath, jpath)) as mock_load:
        app = create_app(cfg)
        app.state.water_service = WaterService(load_water_scenarios(wcsv))
        app.state.aware_service = AwareService(load_aware_data(gpkg))
        with TestClient(app) as client:
            for _ in range(3):
                client.get("/api/v1/model/info")
        assert mock_load.call_count == 1


def test_real_artefacts_api_roundtrip() -> None:
    settings = get_settings()
    if (
        not settings.model_path.is_file()
        or settings.infrastructure_csv_path is None
        or settings.aware_gpkg_path is None
    ):
        pytest.skip("Real model or raw data files not present.")

    app = create_app(settings)
    with TestClient(app) as client:
        h = client.get("/api/v1/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"
        res = client.post(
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
        assert res.status_code == 200
        assert res.json()["scarcity"]["result"]["basin_id"] == 45858
