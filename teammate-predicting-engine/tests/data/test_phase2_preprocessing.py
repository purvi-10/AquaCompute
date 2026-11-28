"""Phase 2 tests: time-weighted target, config mapping integrity, and no-leakage checks."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from app.config import PROJECT_ROOT, get_settings
from ml.features.target import GPU_POWER_COLUMNS, time_weighted_mean_power


def test_time_weighted_mean_power_hand_case() -> None:
    timestamps = [0.0, 1.0, 3.0]
    summed_power = [100.0, 200.0, 300.0]
    mean_w, weights, stats = time_weighted_mean_power(timestamps, summed_power)

    assert np.allclose(weights, [1.0, 2.0, 1.5])
    assert math.isclose(mean_w, 950.0 / 4.5, rel_tol=1e-9)
    assert stats.duplicate_ts_count == 0
    assert not stats.has_missing_gpu_power


def test_duplicate_timestamp_gets_zero_weight() -> None:
    timestamps = [0.0, 1.0, 1.0, 3.0]
    summed_power = [100.0, 9999.0, 200.0, 300.0]
    mean_w, weights, stats = time_weighted_mean_power(timestamps, summed_power)

    # Row 1 (t=1.0 -> t=1.0) has dt=0 and must get zero weight; 9999 W is ignored.
    assert weights[1] == 0.0
    assert np.allclose(weights, [1.0, 0.0, 2.0, 1.5])
    assert math.isclose(mean_w, 950.0 / 4.5, rel_tol=1e-9)
    assert stats.duplicate_ts_count == 1


def test_missing_gpu_value_excluded_and_flagged() -> None:
    timestamps = [0.0, 1.0, 2.0, 3.0]
    data = {col: [10.0, 20.0, 30.0, 40.0] for col in GPU_POWER_COLUMNS}
    data["gpu3_power_W"][1] = np.nan  # Row 1 summed power would be 160 if zero-filled; must exclude!
    df = pd.DataFrame(data)

    mean_w, weights, stats = time_weighted_mean_power(timestamps, df)

    assert stats.has_missing_gpu_power is True
    assert stats.missing_gpu_intervals == 1
    assert weights[1] == 0.0
    # Valid rows: row0=80W (w=1), row2=240W (w=1), row3=320W (w=1) -> (80+240+320)/3 = 640/3
    assert math.isclose(mean_w, 640.0 / 3.0, rel_tol=1e-9)


def test_config_mapping_matches_unique_sessions() -> None:
    unique_df = pd.read_csv(PROJECT_ROOT / "data" / "manifest" / "unique_sessions.csv")
    mapping_df = pd.read_csv(PROJECT_ROOT / "data" / "reference" / "config_mapping.csv")

    node_unique = unique_df[unique_df["dataset_group"] == "Node_Dataset"]
    assert len(mapping_df) == len(node_unique) == 32
    assert set(mapping_df["session_id"]) == set(node_unique["session_id"])
    assert set(mapping_df["canonical_path"]) == set(node_unique["canonical_path"])
    assert set(mapping_df["sha256"]) == set(node_unique["sha256"])
    assert mapping_df["optimizer"].isna().all()


def test_node_sessions_parquet_one_row_per_session_and_no_leakage() -> None:
    settings = get_settings()
    parquet_path = settings.node_sessions_parquet_path
    if not parquet_path.is_file():
        pytest.skip("node_sessions.parquet not built yet.")

    df = pd.read_parquet(parquet_path)
    assert len(df) == 32
    assert df["session_id"].is_unique
    assert df["sha256"].is_unique

    leakage_patterns = (
        "utilization",
        "mem_used",
        "mem_total",
        "temp_C",
        "cpu_freq",
        "Power_TDP",
        "timestamp",
        "WUE",
        "PUE",
        "WCF",
        "basin_id",
    )
    for col in df.columns:
        for pat in leakage_patterns:
            assert pat not in col, f"Leakage column found in node_sessions.parquet: {col}"
