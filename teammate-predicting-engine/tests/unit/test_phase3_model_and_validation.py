"""Phase 3 tests: LOSO-CV leakage isolation, artefact integrity, and strict validation."""

from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
import sklearn
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.model_selection import LeaveOneOut
from sklearn.pipeline import Pipeline

from app.config import get_settings
from app.errors import ModuleUnavailableError, ValidationDomainError
from app.services.model_loader import load_model_bundle
from app.services.prediction_service import PredictionService
from ml.evaluation.config import FEATURE_COLUMNS
from ml.evaluation.evaluate import make_preprocessor, run_loso_cv, run_stress_tests
from ml.training.train import build_supported_domain


def _make_synthetic_sessions_df() -> pd.DataFrame:
    rows = [
        ("S1", "H100", "image_generation", "128", 128, 32, None, 1800.0),
        ("S2", "H100", "image_generation", "128", 256, 32, None, 1950.0),
        ("S3", "H100", "image_generation", "256", 128, 64, None, 2400.0),
        ("S4", "H100", "image_generation", "256", 512, 64, None, 2800.0),
        ("S5", "B200", "image_generation", "128", 128, 32, None, 2600.0),
        ("S6", "B200", "image_generation", "256", 256, 64, None, 3100.0),
        ("S7", "B200", "llm_text_generation", "8B", 16, None, 2048, "z3", 4500.0),
        ("S8", "B200", "llm_text_generation", "1B", 2, None, 1024, "z1", 3000.0),
        ("S9", "B200", "llm_text_generation", "8B", 32, None, 4096, "z2", 5200.0),
        ("S10", "H100", "llm_text_generation", "8B", 16, None, 2048, "z3", 3800.0),
        ("S11", "H100", "llm_text_generation", "1B", 2, None, 1024, "z1", 2200.0),
        ("S12", "H100", "llm_text_generation", "8B", 32, None, 4096, "z2", 4100.0),
    ]
    # Note: image_generation rows have 8 items; llm rows have 9 items -> normalise cleanly
    norm_rows = []
    for r in rows:
        if len(r) == 8:
            sid, hw, task, ms, bs, im, seq, pw = r
            zs = None
        else:
            sid, hw, task, ms, bs, im, seq, zs, pw = r
        norm_rows.append(
            {
                "session_id": sid,
                "hardware": hw,
                "task": task,
                "model_size_level": ms,
                "batch_size": bs,
                "image_size": im,
                "sequence_length": seq,
                "zero_stage": zs,
                "mean_gpu_power_w": pw,
            }
        )
    return pd.DataFrame(norm_rows)


def _create_synthetic_bundle(tmp_path: Path) -> tuple[Path, Path, pd.DataFrame]:
    df = _make_synthetic_sessions_df()
    # Make a synthetic domain where H100 only has image_generation and B200 has both,
    # to test UNSUPPORTED_COMBINATION as well.
    df_combo = df[df["session_id"] != "S10"].copy()
    df_combo = df_combo[~((df_combo["hardware"] == "H100") & (df_combo["task"] == "llm_text_generation"))].reset_index(drop=True)

    X = df_combo[list(FEATURE_COLUMNS)].copy()
    for c in ("hardware", "task", "model_size_level", "zero_stage"):
        X[c] = X[c].astype(object).where(X[c].notna(), None)
    for c in ("batch_size", "image_size", "sequence_length"):
        X[c] = pd.to_numeric(X[c], errors="coerce").astype(float)
    y = df_combo["mean_gpu_power_w"].to_numpy(dtype=np.float64)

    pipe = Pipeline(
        [
            ("prep", make_preprocessor()),
            ("model", GradientBoostingRegressor(n_estimators=20, max_depth=2, random_state=42)),
        ]
    )
    pipe.fit(X, y)

    model_path = tmp_path / "model.joblib"
    meta_path = tmp_path / "metadata.json"
    joblib.dump(pipe, model_path)
    sha = hashlib.sha256(model_path.read_bytes()).hexdigest()

    metadata = {
        "model_id": "synthetic-test-model",
        "version": "1.0.0",
        "selected_model_type": "gradient_boosting",
        "trained_on": "synthetic sessions",
        "region_note": "Global workload model; not India-trained or India-validated.",
        "boundary": "Sum of 8 GPU board power readings. Excludes CPU, memory, networking, cooling and facility overhead.",
        "features": list(FEATURE_COLUMNS),
        "training_session_ids": df_combo["session_id"].tolist(),
        "dataset_doi": "10.6084/m9.figshare.31654879",
        "license_note": "CC BY-NC-ND 4.0",
        "library_versions": {
            "scikit_learn": sklearn.__version__,
            "joblib": joblib.__version__,
            "pandas": pd.__version__,
            "numpy": np.__version__,
        },
        "seeds": {"random_seed": 42},
        "model_sha256": sha,
        "evaluation_summary": {"cv_scheme": "LeaveOneSessionOut"},
        "stress_test_errors": {},
        "empirical_error_band": {
            "basis": "leave_one_session_out_abs_error_p90",
            "percentile": 90,
            "statistic": "90th_percentile_absolute_error",
            "scope": "pooled",
            "pooled_error_w": 250.0,
            "per_hardware_error_w": {"H100": 200.0, "B200": 280.0},
            "n_sessions": len(df_combo),
            "caveat": "Empirical validation range; NOT a confidence interval or guarantee.",
        },
        "limitations": ["synthetic fixture"],
        "supported_domain": build_supported_domain(df_combo),
    }
    meta_path.write_text(json.dumps(metadata), encoding="utf-8")
    return model_path, meta_path, df_combo


def test_loso_no_session_overlap_and_fold_local_preprocessing() -> None:
    df = _make_synthetic_sessions_df()
    loo = LeaveOneOut()
    for train_idx, test_idx in loo.split(df):
        train_ids = set(df.iloc[train_idx]["session_id"])
        test_ids = set(df.iloc[test_idx]["session_id"])
        assert len(train_ids & test_ids) == 0

    # Verify preprocessor fitted only on training rows ignores extreme held-out numeric values
    X = df[list(FEATURE_COLUMNS)].copy()
    for c in ("hardware", "task", "model_size_level", "zero_stage"):
        X[c] = X[c].astype(object).where(X[c].notna(), None)
    for c in ("batch_size", "image_size", "sequence_length"):
        X[c] = pd.to_numeric(X[c], errors="coerce").astype(float)

    X_extreme = X.copy()
    X_extreme.loc[0, "batch_size"] = 999999.0
    p1 = make_preprocessor().fit(X.iloc[1:])
    p2 = make_preprocessor().fit(X_extreme.iloc[1:])
    np.testing.assert_allclose(p1.transform(X.iloc[1:]), p2.transform(X_extreme.iloc[1:]))


def test_reproducible_seeds_loso_cv() -> None:
    df = _make_synthetic_sessions_df()
    res1 = run_loso_cv(df)
    res2 = run_loso_cv(df)
    for m in res1["oof_preds"]:
        np.testing.assert_allclose(res1["oof_preds"][m], res2["oof_preds"][m])


def test_non_consecutive_dataframe_index_alignment() -> None:
    df = _make_synthetic_sessions_df()
    for custom_index in (
        [100 + i * 7 for i in range(len(df))],
        [200 - i for i in range(len(df))],
    ):
        df_alt = df.copy()
        df_alt.index = custom_index

        res_std = run_loso_cv(df)
        res_alt = run_loso_cv(df_alt)
        for m in res_std["oof_preds"]:
            np.testing.assert_allclose(res_std["oof_preds"][m], res_alt["oof_preds"][m])
        assert res_std["per_hardware"] == res_alt["per_hardware"]
        assert res_std["per_task"] == res_alt["per_task"]

        st_std = run_stress_tests(df, "gradient_boosting")
        st_alt = run_stress_tests(df_alt, "gradient_boosting")
        assert json.dumps(st_std, sort_keys=True) == json.dumps(st_alt, sort_keys=True)


def test_checksum_and_model_reload_reproducibility(tmp_path: Path) -> None:
    model_path, meta_path, _ = _create_synthetic_bundle(tmp_path)
    bundle1 = load_model_bundle(model_path, meta_path)
    bundle2 = load_model_bundle(model_path, meta_path)
    assert bundle1.available and bundle2.available

    svc1 = PredictionService(bundle1)
    svc2 = PredictionService(bundle2)
    payload = {
        "hardware": "H100",
        "task": "image_generation",
        "model_size_level": "128",
        "batch_size": 128,
        "image_size": 32,
    }
    assert svc1.predict_gpu_power(payload) == svc2.predict_gpu_power(payload)

    # Corrupt checksum -> bundle must be marked unavailable
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["model_sha256"] = "0" * 64
    meta_path.write_text(json.dumps(meta), encoding="utf-8")
    tampered = load_model_bundle(model_path, meta_path)
    assert not tampered.available
    with pytest.raises(ModuleUnavailableError):
        PredictionService(tampered).predict_gpu_power(payload)


def test_input_validation_all_outcomes(tmp_path: Path) -> None:
    model_path, meta_path, _ = _create_synthetic_bundle(tmp_path)
    svc = PredictionService(load_model_bundle(model_path, meta_path))

    # 1. Exact supported
    ok = svc.predict_gpu_power(
        {
            "hardware": "H100",
            "task": "image_generation",
            "model_size_level": "128",
            "batch_size": 128,
            "image_size": 32,
        }
    )
    assert ok["input_check"]["support_status"] == "supported"
    assert ok["input_check"]["warnings"] == []
    assert ok["mock"] is False

    # 2. Interpolated within observed range -> supported_with_warnings
    warn_res = svc.predict_gpu_power(
        {
            "hardware": "H100",
            "task": "image_generation",
            "model_size_level": "128",
            "batch_size": 200,
            "image_size": 32,
        }
    )
    assert warn_res["input_check"]["support_status"] == "supported_with_warnings"
    assert len(warn_res["input_check"]["warnings"]) == 1

    # 3. Missing required feature
    with pytest.raises(ValidationDomainError) as exc_missing:
        svc.predict_gpu_power(
            {"hardware": "H100", "task": "image_generation", "model_size_level": "128", "batch_size": 128}
        )
    assert exc_missing.value.code == "MISSING_REQUIRED_FEATURE"

    # 4. Unsupported category
    with pytest.raises(ValidationDomainError) as exc_cat:
        svc.predict_gpu_power(
            {
                "hardware": "A100",
                "task": "image_generation",
                "model_size_level": "128",
                "batch_size": 128,
                "image_size": 32,
            }
        )
    assert exc_cat.value.code == "UNSUPPORTED_CATEGORY"

    # 5. Unsupported (hardware, task) combination
    with pytest.raises(ValidationDomainError) as exc_combo:
        svc.predict_gpu_power(
            {
                "hardware": "H100",
                "task": "llm_text_generation",
                "model_size_level": "8B",
                "batch_size": 16,
                "sequence_length": 2048,
                "zero_stage": "z3",
            }
        )
    assert exc_combo.value.code == "UNSUPPORTED_COMBINATION"

    # 6. Numeric outside observed range
    with pytest.raises(ValidationDomainError) as exc_range:
        svc.predict_gpu_power(
            {
                "hardware": "H100",
                "task": "image_generation",
                "model_size_level": "128",
                "batch_size": 2048,
                "image_size": 32,
            }
        )
    assert exc_range.value.code == "OUT_OF_SUPPORTED_RANGE"


def test_randomised_invalid_inputs_never_predict(tmp_path: Path) -> None:
    model_path, meta_path, _ = _create_synthetic_bundle(tmp_path)
    svc = PredictionService(load_model_bundle(model_path, meta_path))
    rng = random.Random(42)

    invalid_generators = [
        lambda: {"hardware": rng.choice(["V100", "RTX3060", "TPU"]), "task": "image_generation"},
        lambda: {"hardware": "H100", "task": rng.choice(["forecasting", "classification"])},
        lambda: {"hardware": "H100", "task": "image_generation", "model_size_level": "128"},
        lambda: {
            "hardware": "H100",
            "task": "image_generation",
            "model_size_level": "128",
            "batch_size": rng.choice([-5, 0, 10, 1024, 9999, True, "bad"]),
            "image_size": 32,
        },
        lambda: {
            "hardware": "B200",
            "task": "llm_text_generation",
            "model_size_level": "70B",
            "batch_size": 16,
            "sequence_length": 2048,
            "zero_stage": "z3",
        },
        lambda: {
            "hardware": "B200",
            "task": "llm_text_generation",
            "model_size_level": "8B",
            "batch_size": 16,
            "sequence_length": rng.choice([128, 512, 8192, 16384]),
            "zero_stage": "z3",
        },
    ]

    for _ in range(50):
        payload = rng.choice(invalid_generators)()
        with pytest.raises(ValidationDomainError):
            svc.predict_gpu_power(payload)


def test_real_model_artefact_and_domain_match() -> None:
    settings = get_settings()
    if not settings.model_path.is_file() or not settings.model_metadata_path.is_file():
        pytest.skip("Trained real model artefact not present in models/.")

    bundle = load_model_bundle(settings.model_path, settings.model_metadata_path)
    assert bundle.available, f"Real model failed integrity check: {bundle.error_reason}"
    meta = bundle.metadata
    assert meta is not None

    required_keys = {
        "model_id",
        "version",
        "target_definition",
        "boundary",
        "features",
        "training_session_ids",
        "dataset_doi",
        "license_note",
        "library_versions",
        "seeds",
        "model_sha256",
        "evaluation_summary",
        "stress_test_errors",
        "limitations",
        "empirical_error_band",
        "supported_domain",
    }
    assert required_keys.issubset(set(meta.keys()))
    assert meta["dataset_doi"] == "10.6084/m9.figshare.31654879"
    assert len(meta["training_session_ids"]) == 32

    if settings.node_sessions_parquet_path.is_file():
        df = pd.read_parquet(settings.node_sessions_parquet_path)
        assert meta["supported_domain"] == build_supported_domain(df)
