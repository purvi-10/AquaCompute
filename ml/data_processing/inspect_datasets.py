"""Phase 1 read-only dataset inspection and manifest builder."""

from __future__ import annotations

import csv
import io
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
import pyogrio

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import get_settings
from ml.data_processing.workload_reader import (
    WorkloadEntry,
    list_workload_entries,
    open_workload_stream,
    stream_sha256_file,
    stream_sha256_for_entry,
)

GPU_POWER_COLS = [f"gpu{i}_power_W" for i in range(8)]


def build_manifests() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Generate raw_manifest.csv, duplicates.csv, unique_sessions.csv, raw_assets_manifest.csv."""
    settings = get_settings()
    entries = list_workload_entries(settings)
    if not entries:
        raise FileNotFoundError("No workload CSV files found under AQUACOMPUTE_DATA_DIR/raw.")

    manifest_rows = []
    for entry in entries:
        sha256 = stream_sha256_for_entry(entry, settings)
        manifest_rows.append(
            {
                "relative_path": entry.relative_path,
                "dataset_group": entry.dataset_group,
                "size_bytes": entry.size_bytes,
                "sha256": sha256,
            }
        )
    manifest_df = pd.DataFrame(manifest_rows).sort_values("relative_path").reset_index(drop=True)

    by_hash: dict[str, list[dict]] = defaultdict(list)
    for row in manifest_rows:
        by_hash[row["sha256"]].append(row)

    unique_rows = []
    dup_rows = []
    node_idx = 0
    sm_idx = 0
    for sha, group in sorted(by_hash.items(), key=lambda kv: sorted(r["relative_path"] for r in kv[1])[0]):
        group_sorted = sorted(group, key=lambda r: r["relative_path"])
        canonical = group_sorted[0]
        grp_name = canonical["dataset_group"]
        if grp_name == "Node_Dataset":
            node_idx += 1
            session_id = f"NODE_{node_idx:03d}"
        elif grp_name == "Single_Machine_Dataset":
            sm_idx += 1
            session_id = f"SM_{sm_idx:03d}"
        else:
            session_id = f"OTHER_{sha[:8]}"

        unique_rows.append(
            {
                "session_id": session_id,
                "dataset_group": grp_name,
                "canonical_path": canonical["relative_path"],
                "size_bytes": canonical["size_bytes"],
                "sha256": sha,
                "occurrence_count": len(group_sorted),
            }
        )
        for dup in group_sorted[1:]:
            dup_rows.append(
                {
                    "sha256": sha,
                    "dataset_group": dup["dataset_group"],
                    "canonical_path": canonical["relative_path"],
                    "duplicate_path": dup["relative_path"],
                    "size_bytes": dup["size_bytes"],
                }
            )

    unique_df = pd.DataFrame(unique_rows).sort_values("canonical_path").reset_index(drop=True)
    dup_df = pd.DataFrame(dup_rows).sort_values("duplicate_path").reset_index(drop=True)

    asset_rows = []
    for asset_name, path in [
        ("workload_zip", settings.workload_zip_path),
        ("infrastructure_csv", settings.infrastructure_csv_path),
        ("operator_pue_wue_xlsx", settings.operator_pue_wue_xlsx_path),
        ("aware_native_xlsx", settings.aware_native_xlsx_path),
        ("aware_subnational_xlsx", settings.aware_subnational_xlsx_path),
        ("aware_gpkg", settings.aware_gpkg_path),
    ]:
        if path is not None and path.is_file():
            asset_rows.append(
                {
                    "asset_name": asset_name,
                    "relative_to_raw": path.relative_to(settings.raw_dir).as_posix(),
                    "size_bytes": path.stat().st_size,
                    "sha256": stream_sha256_file(path),
                }
            )
    assets_df = pd.DataFrame(asset_rows)

    manifest_dir = PROJECT_ROOT / "data" / "manifest"
    manifest_dir.mkdir(parents=True, exist_ok=True)
    manifest_df.to_csv(manifest_dir / "raw_manifest.csv", index=False)
    dup_df.to_csv(manifest_dir / "duplicates.csv", index=False)
    unique_df.to_csv(manifest_dir / "unique_sessions.csv", index=False)
    assets_df.to_csv(manifest_dir / "raw_assets_manifest.csv", index=False)

    return manifest_df, dup_df, unique_df, assets_df


def inspect_node_sessions(unique_df: pd.DataFrame) -> dict:
    settings = get_settings()
    entries_map = {e.relative_path: e for e in list_workload_entries(settings)}
    node_unique = unique_df[unique_df["dataset_group"] == "Node_Dataset"].copy()

    per_session = []
    all_columns_sets = []
    empty_cols_counts: dict[str, int] = defaultdict(int)
    dtypes_snapshot: dict[str, str] = {}

    for _, urow in node_unique.iterrows():
        entry = entries_map[urow["canonical_path"]]
        with open_workload_stream(entry, settings) as stream:
            df = pd.read_csv(stream)

        all_columns_sets.append(tuple(df.columns.tolist()))
        if not dtypes_snapshot:
            dtypes_snapshot = {c: str(dt) for c, dt in df.dtypes.items()}

        for col in df.columns:
            if df[col].isna().all():
                empty_cols_counts[col] += 1

        ts = pd.to_datetime(df["timestamp"], errors="coerce")
        ts_na = int(ts.isna().sum())
        dt_sec = ts.diff().dt.total_seconds().iloc[1:]
        dup_ts = int((dt_sec == 0).sum())
        neg_dt = int((dt_sec < 0).sum())
        pos_dt = dt_sec[dt_sec > 0]
        median_dt = float(pos_dt.median()) if len(pos_dt) else float("nan")
        max_dt = float(dt_sec.max()) if len(dt_sec) else float("nan")
        gaps_over_1s = int((dt_sec > 1.0).sum())
        duration_s = float((ts.iloc[-1] - ts.iloc[0]).total_seconds()) if ts_na == 0 else float("nan")

        gpu_df = df[GPU_POWER_COLS]
        gpu_nulls = int(gpu_df.isna().sum().sum())
        gpu_min = float(gpu_df.min().min())
        gpu_max = float(gpu_df.max().max())
        implausible_neg = int((gpu_df < 0).sum().sum())
        implausible_high = int((gpu_df > 1500).sum().sum())

        summed_power = gpu_df.sum(axis=1, skipna=False)
        changes = int((summed_power.diff().abs() > 1e-9).sum())
        change_frac = changes / max(len(df) - 1, 1)

        per_session.append(
            {
                "session_id": urow["session_id"],
                "canonical_path": urow["canonical_path"],
                "rows": len(df),
                "cols": len(df.columns),
                "ts_start": str(ts.iloc[0]),
                "ts_end": str(ts.iloc[-1]),
                "duration_s": round(duration_s, 3),
                "ts_na": ts_na,
                "dup_ts": dup_ts,
                "neg_dt": neg_dt,
                "median_dt_s": round(median_dt, 6),
                "max_dt_s": round(max_dt, 6),
                "gaps_over_1s": gaps_over_1s,
                "gpu_nulls": gpu_nulls,
                "gpu_min_w": round(gpu_min, 3),
                "gpu_max_w": round(gpu_max, 3),
                "implausible_neg": implausible_neg,
                "implausible_high_gt1500w": implausible_high,
                "power_change_count": changes,
                "power_change_frac": round(change_frac, 4),
            }
        )

    sess_df = pd.DataFrame(per_session)
    return {
        "n_sessions": len(sess_df),
        "unique_column_schemas": len(set(all_columns_sets)),
        "columns": list(all_columns_sets[0]) if all_columns_sets else [],
        "dtypes": dtypes_snapshot,
        "always_empty_columns": [c for c, cnt in empty_cols_counts.items() if cnt == len(sess_df)],
        "any_empty_columns": dict(empty_cols_counts),
        "summary": sess_df,
    }


def inspect_single_machine_sessions(unique_df: pd.DataFrame) -> dict:
    """Inspect Single_Machine_Dataset separately using latin-1 without merging with Node."""
    settings = get_settings()
    entries_map = {e.relative_path: e for e in list_workload_entries(settings)}
    sm_unique = unique_df[unique_df["dataset_group"] == "Single_Machine_Dataset"].copy()

    rows_info = []
    ts_formats = defaultdict(int)
    for _, urow in sm_unique.iterrows():
        entry = entries_map[urow["canonical_path"]]
        with open_workload_stream(entry, settings) as stream:
            raw_text = stream.read().decode("latin-1", errors="replace")
        lines = raw_text.splitlines()
        footer_markers = 0
        # Detect non-numeric/footer rows at tail (e.g., HWiNFO hardware metadata lines)
        data_lines = []
        for idx, line in enumerate(lines):
            if idx == 0:
                header_cols = next(csv.reader([line]))
                continue
            if not line.strip():
                continue
            first_field = line.split(",", 1)[0].strip()
            if re.match(r"^\d{1,2}[./-]\d{1,2}[./-]\d{2,4}$", first_field) or re.match(
                r"^\d{4}-\d{2}-\d{2}", first_field
            ):
                data_lines.append(line)
                if "." in first_field:
                    ts_formats["DD.MM.YYYY"] += 1
                elif "/" in first_field:
                    ts_formats["slash_date"] += 1
                else:
                    ts_formats["iso_date"] += 1
            else:
                footer_markers += 1

        rows_info.append(
            {
                "session_id": urow["session_id"],
                "canonical_path": urow["canonical_path"],
                "total_lines": len(lines),
                "header_cols": len(header_cols),
                "data_rows": len(data_lines),
                "footer_or_non_ts_rows": footer_markers,
            }
        )

    sm_df = pd.DataFrame(rows_info)
    return {
        "n_sessions": len(sm_df),
        "timestamp_formats": dict(ts_formats),
        "summary": sm_df,
    }


def inspect_infrastructure() -> dict:
    settings = get_settings()
    infra_path = settings.infrastructure_csv_path
    df = pd.read_csv(infra_path)
    return {
        "path": str(infra_path),
        "shape": df.shape,
        "columns": df.columns.tolist(),
        "dtypes": {c: str(dt) for c, dt in df.dtypes.items()},
        "null_counts": {c: int(df[c].isna().sum()) for c in df.columns},
        "distinct_data_status": df["data_status"].dropna().unique().tolist(),
        "distinct_wue_metric_type": df["WUE_metric_type"].dropna().unique().tolist(),
        "distinct_measurement_boundary": df["measurement_boundary"].dropna().unique().tolist(),
        "distinct_geographic_scope": df["geographic_scope"].dropna().unique().tolist(),
        "df": df,
    }


def inspect_aware() -> dict:
    settings = get_settings()
    native_path = settings.aware_native_xlsx_path
    sub_path = settings.aware_subnational_xlsx_path
    gpkg_path = settings.aware_gpkg_path

    native_wb = openpyxl.load_workbook(native_path, read_only=True)
    native_sheets = {}
    for sname in native_wb.sheetnames:
        ws = native_wb[sname]
        row_iter = ws.iter_rows(values_only=True)
        header = next(row_iter, ())
        sample_rows = []
        row_count = 0
        for row in row_iter:
            row_count += 1
            if len(sample_rows) < 3:
                sample_rows.append(row)
        native_sheets[sname] = {
            "columns": list(header),
            "row_count": row_count,
            "sample": sample_rows,
        }
    native_wb.close()

    # Load primary native CFs sheet via pandas for exact null/Basin_ID checks
    native_data_sheet = "native_CFs" if "native_CFs" in native_sheets else list(native_sheets.keys())[0]
    native_df = pd.read_excel(native_path, sheet_name=native_data_sheet)

    sub_wb = openpyxl.load_workbook(sub_path, read_only=True)
    sub_sheets = {}
    for sname in sub_wb.sheetnames:
        ws = sub_wb[sname]
        row_iter = ws.iter_rows(values_only=True)
        header = next(row_iter, ())
        row_count = sum(1 for _ in row_iter)
        sub_sheets[sname] = {"columns": list(header), "row_count": row_count}
    sub_wb.close()

    sub_data_sheet = "CFs_unspecified" if "CFs_unspecified" in sub_sheets else list(sub_sheets.keys())[0]
    sub_df = pd.read_excel(sub_path, sheet_name=sub_data_sheet)
    india_rows = sub_df[sub_df["country"].astype(str).str.lower() == "india"]
    not_defined_counts = {
        str(c): int((sub_df[c].astype(str) == "NotDefined").sum()) for c in sub_df.columns
    }

    layers = pyogrio.list_layers(gpkg_path).tolist()
    gpkg_info = pyogrio.read_info(gpkg_path, layer="AWARE20_Native_CFs_geospatial")
    gdf = pyogrio.read_dataframe(gpkg_path, layer="AWARE20_Native_CFs_geospatial", fid_as_index=True)

    gpkg_null_counts = {c: int(gdf[c].isna().sum()) for c in gdf.columns if c != "geometry"}
    gpkg_basin_ids = set(int(x) for x in gdf.index.tolist())

    # Identify Basin_ID column in native_df
    native_basin_col = [c for c in native_df.columns if "basin" in str(c).lower() and "id" in str(c).lower()]
    basin_agreement = {}
    if native_basin_col:
        col = native_basin_col[0]
        wb_ids = set(int(x) for x in native_df[col].dropna().tolist())
        basin_agreement = {
            "workbook_basin_col": col,
            "workbook_count": len(wb_ids),
            "gpkg_count": len(gpkg_basin_ids),
            "in_both": len(wb_ids & gpkg_basin_ids),
            "only_in_workbook": sorted(wb_ids - gpkg_basin_ids)[:10],
            "only_in_workbook_count": len(wb_ids - gpkg_basin_ids),
            "only_in_gpkg": sorted(gpkg_basin_ids - wb_ids)[:10],
            "only_in_gpkg_count": len(gpkg_basin_ids - wb_ids),
        }

    return {
        "native_sheets": native_sheets,
        "native_first_sheet": native_data_sheet,
        "native_df_shape": native_df.shape,
        "native_null_counts": {str(c): int(native_df[c].isna().sum()) for c in native_df.columns},
        "subnational_sheets": sub_sheets,
        "subnational_first_sheet": sub_data_sheet,
        "subnational_india_count": len(india_rows),
        "subnational_india_regions_sample": india_rows.head(10).to_dict(orient="records"),
        "subnational_not_defined_counts": not_defined_counts,
        "gpkg_layers": layers,
        "gpkg_crs": gpkg_info.get("crs"),
        "gpkg_fid_column": gpkg_info.get("fid_column"),
        "gpkg_feature_count": gpkg_info.get("features"),
        "gpkg_fields": list(gpkg_info.get("fields", [])),
        "gpkg_null_counts": gpkg_null_counts,
        "basin_agreement": basin_agreement,
    }


def df_to_markdown(df: pd.DataFrame) -> str:
    """Format a DataFrame as a GitHub-flavored Markdown table without tabulate."""
    cols = [str(c) for c in df.columns]
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join("---" for _ in cols) + " |"
    rows = []
    for _, r in df.iterrows():
        vals = [str(r[c]).replace("\n", " ").replace("|", "\\|") for c in df.columns]
        rows.append("| " + " | ".join(vals) + " |")
    return "\n".join([header, sep, *rows])


def write_inventory_report(
    manifest_df: pd.DataFrame,
    dup_df: pd.DataFrame,
    unique_df: pd.DataFrame,
    assets_df: pd.DataFrame,
    node_info: dict,
    sm_info: dict,
    infra_info: dict,
    aware_info: dict,
) -> None:
    s_df = node_info["summary"]
    sm_df = sm_info["summary"]

    node_raw_count = int((manifest_df["dataset_group"] == "Node_Dataset").sum())
    sm_raw_count = int((manifest_df["dataset_group"] == "Single_Machine_Dataset").sum())
    node_unique_count = int((unique_df["dataset_group"] == "Node_Dataset").sum())
    sm_unique_count = int((unique_df["dataset_group"] == "Single_Machine_Dataset").sum())

    rows_min = int(s_df["rows"].min())
    rows_median = float(s_df["rows"].median())
    rows_max = int(s_df["rows"].max())

    audit_rows = [
        ("Total raw CSV paths", "95", str(len(manifest_df)), "MATCHED" if len(manifest_df) == 95 else "DIFFERING"),
        ("Byte-identical duplicates", "23", str(len(dup_df)), "MATCHED" if len(dup_df) == 23 else "DIFFERING"),
        ("Total unique sessions", "72", str(len(unique_df)), "MATCHED" if len(unique_df) == 72 else "DIFFERING"),
        ("Unique Node_Dataset sessions", "32", str(node_unique_count), "MATCHED" if node_unique_count == 32 else "DIFFERING"),
        ("Unique Single_Machine_Dataset sessions", "40", str(sm_unique_count), "MATCHED" if sm_unique_count == 40 else "DIFFERING"),
        (
            "Rows per Node session",
            "~45,000",
            f"min={rows_min}, median={rows_median:.0f}, max={rows_max}",
            "MATCHED" if 40000 <= rows_median <= 50000 else "DIFFERING",
        ),
        (
            "Empty CPU power & CPU temp columns (Node)",
            "entirely empty",
            ", ".join(node_info["always_empty_columns"]) or "none",
            "MATCHED"
            if {"cpu_power_W", "cpu_temp_C"}.issubset(set(node_info["always_empty_columns"]))
            else "DIFFERING",
        ),
    ]

    lines = [
        "# Phase 1 Dataset Inventory & Audit Comparison",
        "",
        "Generated read-only from `AQUACOMPUTE_DATA_DIR/raw`.",
        "",
        "## 1. Raw Assets Manifest",
        "",
        df_to_markdown(assets_df),
        "",
        "## 2. Workload Dataset Deduplication Summary",
        "",
        f"- Total workload CSV paths inspected: **{len(manifest_df)}** (`Node_Dataset`: {node_raw_count}, `Single_Machine_Dataset`: {sm_raw_count})",
        f"- Byte-identical duplicates removed: **{len(dup_df)}** (canonical rule: lexicographically first relative path per SHA-256)",
        f"- Unique sessions: **{len(unique_df)}** (`Node_Dataset`: {node_unique_count}, `Single_Machine_Dataset`: {sm_unique_count})",
        "- Separation rule verified: `Node_Dataset` (primary) and `Single_Machine_Dataset` (secondary) are inspected separately and never combined; infrastructure and AWARE tables are excluded from all ML tables.",
        "",
        "## 3. Node_Dataset Inspection (Primary Training Source — 8-GPU H100/B200)",
        "",
        f"- Unique sessions: **{node_info['n_sessions']}**",
        f"- Distinct column schemas across sessions: **{node_info['unique_column_schemas']}** ({len(node_info['columns'])} columns)",
        f"- Always-empty columns across all 32 sessions: `{node_info['always_empty_columns']}`",
        f"- GPU power columns: `{GPU_POWER_COLS}` (units: Watts, `W`)",
        f"- Row count range: min={rows_min}, median={rows_median:.0f}, max={rows_max}",
        f"- Median sampling interval across sessions: min={s_df['median_dt_s'].min():.4f}s, max={s_df['median_dt_s'].max():.4f}s",
        f"- Maximum sampling interval observed: {s_df['max_dt_s'].max():.4f}s",
        f"- Total duplicate timestamps across all 32 sessions: {int(s_df['dup_ts'].sum())}",
        f"- Total negative dt across all 32 sessions: {int(s_df['neg_dt'].sum())}",
        f"- Total gaps > 1s across all 32 sessions: {int(s_df['gaps_over_1s'].sum())}",
        f"- Total nulls in `gpu0..7_power_W`: {int(s_df['gpu_nulls'].sum())}",
        f"- Min / Max single-GPU power observed: {s_df['gpu_min_w'].min():.2f} W / {s_df['gpu_max_w'].max():.2f} W",
        f"- Implausible readings (<0 W or >1500 W): neg={int(s_df['implausible_neg'].sum())}, >1500W={int(s_df['implausible_high_gt1500w'].sum())}",
        f"- Summed GPU power change fraction between consecutive rows: min={s_df['power_change_frac'].min():.4f}, median={s_df['power_change_frac'].median():.4f}, max={s_df['power_change_frac'].max():.4f}",
        "",
        "### Per-Session Node Summary",
        "",
        df_to_markdown(s_df),
        "",
        "## 4. Single_Machine_Dataset Inspection (Secondary Only — Never Merged with Node)",
        "",
        f"- Unique sessions: **{sm_info['n_sessions']}**",
        "- Encoding: `latin-1`; files contain HWiNFO-style metadata/footer rows and mixed date formats (`DD.MM.YYYY`, etc.).",
        f"- Observed timestamp date formats across data rows: `{sm_info['timestamp_formats']}`",
        f"- Data row counts: min={int(sm_df['data_rows'].min())}, median={float(sm_df['data_rows'].median()):.0f}, max={int(sm_df['data_rows'].max())}",
        f"- Footer/non-timestamp lines per file: min={int(sm_df['footer_or_non_ts_rows'].min())}, max={int(sm_df['footer_or_non_ts_rows'].max())}",
        "",
        "## 5. Infrastructure Water Factors CSV Inspection",
        "",
        f"- File: `{infra_info['path']}`",
        f"- Shape: {infra_info['shape']}",
        f"- Columns & dtypes: `{infra_info['dtypes']}`",
        f"- Null counts: `{infra_info['null_counts']}`",
        f"- Distinct `data_status`: `{infra_info['distinct_data_status']}`",
        f"- Distinct `WUE_metric_type`: `{infra_info['distinct_wue_metric_type']}`",
        f"- Distinct `geographic_scope`: `{infra_info['distinct_geographic_scope']}`",
        f"- Distinct `measurement_boundary` count: {len(infra_info['distinct_measurement_boundary'])}",
        "",
        df_to_markdown(infra_info["df"][["scenario_id", "location", "country", "WUE_L_per_kWh", "WUE_metric_type", "PUE", "grid_WCF_L_per_kWh", "factor_year", "geographic_scope", "data_status"]]),
        "",
        "## 6. AWARE Workbooks & GeoPackage Inspection",
        "",
        "### AWARE20_Native_CFs.xlsx",
        f"- Sheets: `{list(aware_info['native_sheets'].keys())}`",
    ]
    for sname, smeta in aware_info["native_sheets"].items():
        lines.append(f"  - `{sname}`: {smeta['row_count']} rows, columns={smeta['columns']}")
    lines.extend([
        f"- Null counts in `{aware_info['native_first_sheet']}`: `{aware_info['native_null_counts']}`",
        "",
        "### AWARE20_Subnational_Resolution.xlsx",
        f"- Sheets: `{list(aware_info['subnational_sheets'].keys())}`",
    ])
    for sname, smeta in aware_info["subnational_sheets"].items():
        lines.append(f"  - `{sname}`: {smeta['row_count']} rows, columns={smeta['columns']}")
    lines.extend([
        f"- Indian rows in `{aware_info['subnational_first_sheet']}`: **{aware_info['subnational_india_count']}**",
        f"- `'NotDefined'` counts in `{aware_info['subnational_first_sheet']}`: `{aware_info['subnational_not_defined_counts']}`",
        "",
        "### AWARE20_Native_CFs_geospatial.gpkg",
        f"- Layers: `{aware_info['gpkg_layers']}`",
        f"- CRS: `{aware_info['gpkg_crs']}`",
        f"- FID column: `{aware_info['gpkg_fid_column']}`",
        f"- Feature count: {aware_info['gpkg_feature_count']}",
        f"- Factor attributes: `{aware_info['gpkg_fields']}`",
        f"- Null factor polygon counts: `{aware_info['gpkg_null_counts']}`",
        f"- Basin_ID agreement with Native workbook: `{aware_info['basin_agreement']}`",
        "",
        "## 7. Audit comparison",
        "",
        "| Check | Expected (Audit) | Observed | Status |",
        "|---|---|---|---|",
    ])
    for name, exp, obs, status in audit_rows:
        lines.append(f"| {name} | {exp} | {obs} | **{status}** |")

    report_path = PROJECT_ROOT / "reports" / "phase1_inventory.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    manifest_df, dup_df, unique_df, assets_df = build_manifests()
    node_info = inspect_node_sessions(unique_df)
    sm_info = inspect_single_machine_sessions(unique_df)
    infra_info = inspect_infrastructure()
    aware_info = inspect_aware()
    write_inventory_report(
        manifest_df, dup_df, unique_df, assets_df, node_info, sm_info, infra_info, aware_info
    )
    print(
        f"Phase 1 inspection complete: {len(manifest_df)} raw CSVs, "
        f"{len(dup_df)} duplicates, {len(unique_df)} unique sessions "
        f"({node_info['n_sessions']} Node, {sm_info['n_sessions']} Single_Machine)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
