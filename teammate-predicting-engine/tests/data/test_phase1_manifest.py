"""Phase 1 tests: manifest reproducibility, raw hash integrity, and dataset separation."""

from __future__ import annotations

import pandas as pd
import pytest

from app.config import PROJECT_ROOT, get_settings
from scripts.verify_data import verify_all


def test_raw_manifest_and_hashes_unchanged() -> None:
    settings = get_settings()
    if settings.workload_zip_path is None and settings.workload_node_dir is None:
        pytest.skip("Raw workload dataset not present in AQUACOMPUTE_DATA_DIR/raw.")

    ok, errors = verify_all()
    assert ok, f"Data verification failed: {errors}"


def test_unique_sessions_separation_and_canonical_rule() -> None:
    manifest_df = pd.read_csv(PROJECT_ROOT / "data" / "manifest" / "raw_manifest.csv")
    unique_df = pd.read_csv(PROJECT_ROOT / "data" / "manifest" / "unique_sessions.csv")
    dup_df = pd.read_csv(PROJECT_ROOT / "data" / "manifest" / "duplicates.csv")

    assert len(manifest_df) == len(unique_df) + len(dup_df)
    assert unique_df["sha256"].is_unique
    assert set(unique_df["dataset_group"]) == {"Node_Dataset", "Single_Machine_Dataset"}
    assert (unique_df["dataset_group"] == "Node_Dataset").sum() == 32
    assert (unique_df["dataset_group"] == "Single_Machine_Dataset").sum() == 40

    # Verify canonical path is lexicographically first for every hash
    for sha, grp in manifest_df.groupby("sha256"):
        expected_canonical = sorted(grp["relative_path"].tolist())[0]
        actual_canonical = unique_df.loc[unique_df["sha256"] == sha, "canonical_path"].iloc[0]
        assert actual_canonical == expected_canonical
