"""Verify raw dataset manifests and dataset separation rules (read-only)."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import get_settings
from ml.data_processing.workload_reader import (
    list_workload_entries,
    stream_sha256_file,
    stream_sha256_for_entry,
)


def verify_all() -> tuple[bool, list[str]]:
    settings = get_settings()
    errors: list[str] = []

    manifest_path = PROJECT_ROOT / "data" / "manifest" / "raw_manifest.csv"
    unique_path = PROJECT_ROOT / "data" / "manifest" / "unique_sessions.csv"
    dup_path = PROJECT_ROOT / "data" / "manifest" / "duplicates.csv"
    assets_path = PROJECT_ROOT / "data" / "manifest" / "raw_assets_manifest.csv"

    for p in (manifest_path, unique_path, dup_path, assets_path):
        if not p.is_file():
            errors.append(f"Missing manifest file: {p}")
    if errors:
        return False, errors

    manifest_df = pd.read_csv(manifest_path)
    unique_df = pd.read_csv(unique_path)
    assets_df = pd.read_csv(assets_path)

    entries = list_workload_entries(settings)
    entries_by_rel = {e.relative_path: e for e in entries}

    if set(manifest_df["relative_path"]) != set(entries_by_rel.keys()):
        errors.append("Manifest relative paths do not match raw workload entries.")

    for _, row in manifest_df.iterrows():
        rel = row["relative_path"]
        entry = entries_by_rel.get(rel)
        if entry is None:
            continue
        actual_hash = stream_sha256_for_entry(entry, settings)
        if actual_hash != row["sha256"]:
            errors.append(f"SHA-256 mismatch for {rel}: expected {row['sha256']}, got {actual_hash}")

    for _, row in assets_df.iterrows():
        asset_file = settings.raw_dir / row["relative_to_raw"]
        if not asset_file.is_file():
            errors.append(f"Missing raw asset: {asset_file}")
            continue
        actual_hash = stream_sha256_file(asset_file)
        if actual_hash != row["sha256"]:
            errors.append(f"Asset SHA-256 mismatch for {row['relative_to_raw']}")

    # Verify Node vs Single_Machine separation in unique_sessions
    node_hashes = set(unique_df.loc[unique_df["dataset_group"] == "Node_Dataset", "sha256"])
    sm_hashes = set(unique_df.loc[unique_df["dataset_group"] == "Single_Machine_Dataset", "sha256"])
    if node_hashes & sm_hashes:
        errors.append("Overlap detected between Node_Dataset and Single_Machine_Dataset hashes.")

    # If processed node_sessions.parquet exists, verify no SM/infra/AWARE leakage
    parquet_path = settings.node_sessions_parquet_path
    if parquet_path.is_file():
        pdf = pd.read_parquet(parquet_path)
        forbidden_cols = {"WUE_L_per_kWh", "PUE", "grid_WCF_L_per_kWh", "basin_id", "cf_annual"}
        overlap_cols = forbidden_cols & set(pdf.columns)
        if overlap_cols:
            errors.append(f"Processed node_sessions contains forbidden non-ML columns: {overlap_cols}")

    return len(errors) == 0, errors


def main() -> int:
    ok, errors = verify_all()
    if not ok:
        for err in errors:
            print(f"ERROR: {err}")
        return 1
    print("Data verification PASSED: all raw SHA-256 hashes and dataset boundaries verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
