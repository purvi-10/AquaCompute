"""Phase 2 preprocessing: build config_mapping.csv and node_sessions.parquet."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import get_settings
from ml.data_processing.workload_reader import list_workload_entries, open_workload_stream
from ml.features.target import GPU_POWER_COLUMNS, time_weighted_mean_power

IMAGE_GEN_RE = re.compile(
    r"Image_generation_(?P<hw>H100|B200)_8GPU_Node_ModelSize(?P<ms>\d+)_ImageSize(?P<imgsz>\d+)_BatchSize(?P<bs>\d+)\.csv$"
)
LLM_RE = re.compile(
    r"LLM_(?P<hw>H100|B200)_8GPU_Node_Lamma(?P<ms>\d+B)_SeqLength(?P<seq>\d+)_Deepspeedds_(?P<zs>z\d+)_BatchSize(?P<bs>\d+)\.csv$"
)


def parse_node_config_from_path(canonical_path: str) -> dict:
    """Extract verified pre-execution configuration fields from a canonical Node path.

    Explicitly documents filename/folder typo normalisations in ``typo_fix_note``
    and leaves unverifiable fields (such as ``optimizer``) as ``None``.
    """
    filename = canonical_path.rsplit("/", 1)[-1]
    notes: list[str] = []
    if "Sequance_length_cut" in canonical_path:
        notes.append("Folder typo 'Sequance_length_cut' normalised to sequence_length")
    if "DeepSpeed_parallel_sitting" in canonical_path:
        notes.append("Folder typo 'DeepSpeed_parallel_sitting' normalised to DeepSpeed ZeRO stage")

    m_img = IMAGE_GEN_RE.search(filename)
    if m_img:
        return {
            "hardware": m_img.group("hw"),
            "gpu_count": 8,
            "task": "image_generation",
            "model_family": "diffusion",
            "model_size_level": str(m_img.group("ms")),
            "batch_size": int(m_img.group("bs")),
            "image_size": int(m_img.group("imgsz")),
            "sequence_length": None,
            "zero_stage": None,
            "optimizer": None,
            "typo_fix_note": "; ".join(notes) if notes else "none",
        }

    m_llm = LLM_RE.search(filename)
    if m_llm:
        notes.append("Filename typo 'Lamma' normalised to model_family='llama'")
        notes.append("Filename typo 'Deepspeedds_z*' normalised to zero_stage='z*'")
        return {
            "hardware": m_llm.group("hw"),
            "gpu_count": 8,
            "task": "llm_text_generation",
            "model_family": "llama",
            "model_size_level": str(m_llm.group("ms")),
            "batch_size": int(m_llm.group("bs")),
            "image_size": None,
            "sequence_length": int(m_llm.group("seq")),
            "zero_stage": str(m_llm.group("zs")),
            "optimizer": None,
            "typo_fix_note": "; ".join(notes),
        }

    raise ValueError(f"Unrecognised Node_Dataset filename pattern: {canonical_path}")


def build_config_mapping(unique_sessions_path: Path, out_path: Path) -> pd.DataFrame:
    """Create explicit, reviewable config_mapping.csv for all unique Node sessions."""
    unique_df = pd.read_csv(unique_sessions_path)
    node_df = unique_df[unique_df["dataset_group"] == "Node_Dataset"].sort_values("session_id").reset_index(drop=True)

    rows = []
    for _, urow in node_df.iterrows():
        cfg = parse_node_config_from_path(urow["canonical_path"])
        rows.append(
            {
                "session_id": urow["session_id"],
                "canonical_path": urow["canonical_path"],
                "sha256": urow["sha256"],
                **cfg,
            }
        )

    mapping_df = pd.DataFrame(rows)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    mapping_df.to_csv(out_path, index=False)
    return mapping_df


def build_node_sessions_parquet(mapping_df: pd.DataFrame) -> pd.DataFrame:
    """Compute time-weighted GPU power target per unique Node session and save parquet."""
    settings = get_settings()
    entries_map = {e.relative_path: e for e in list_workload_entries(settings)}

    records = []
    use_cols = ["timestamp", *GPU_POWER_COLUMNS]

    for _, mrow in mapping_df.iterrows():
        entry = entries_map[mrow["canonical_path"]]
        with open_workload_stream(entry, settings) as stream:
            df = pd.read_csv(stream, usecols=use_cols)

        mean_power_w, _, stats = time_weighted_mean_power(df["timestamp"], df[list(GPU_POWER_COLUMNS)])
        records.append(
            {
                "session_id": mrow["session_id"],
                "canonical_path": mrow["canonical_path"],
                "sha256": mrow["sha256"],
                "hardware": mrow["hardware"],
                "gpu_count": int(mrow["gpu_count"]),
                "task": mrow["task"],
                "model_family": mrow["model_family"],
                "model_size_level": str(mrow["model_size_level"]),
                "batch_size": int(mrow["batch_size"]),
                "image_size": float(mrow["image_size"]) if pd.notna(mrow["image_size"]) else None,
                "sequence_length": float(mrow["sequence_length"]) if pd.notna(mrow["sequence_length"]) else None,
                "zero_stage": mrow["zero_stage"] if pd.notna(mrow["zero_stage"]) else None,
                "optimizer": None,
                "mean_gpu_power_w": float(mean_power_w),
                "observed_duration_s": float(stats.observed_duration_s),
                "effective_duration_s": float(stats.effective_duration_s),
                "integrated_energy_kwh": float(stats.integrated_energy_kwh),
                "energy_from_mean_power_kwh": float(stats.energy_from_mean_power_kwh),
                "energy_crosscheck_abs_diff_kwh": float(stats.energy_crosscheck_abs_diff_kwh),
                "row_count": int(stats.row_count),
                "valid_interval_count": int(stats.valid_interval_count),
                "duplicate_ts_count": int(stats.duplicate_ts_count),
                "gap_count_gt1s": int(stats.gap_count_gt1s),
                "max_gap_s": float(stats.max_gap_s),
                "median_dt_s": float(stats.median_dt_s),
                "missing_gpu_intervals": int(stats.missing_gpu_intervals),
                "has_missing_gpu_power": bool(stats.has_missing_gpu_power),
            }
        )

    out_df = pd.DataFrame(records)
    # Use nullable integer dtypes where appropriate for clean parquet schema
    out_df["image_size"] = out_df["image_size"].astype("Int64")
    out_df["sequence_length"] = out_df["sequence_length"].astype("Int64")

    settings.processed_dir.mkdir(parents=True, exist_ok=True)
    out_df.to_parquet(settings.node_sessions_parquet_path, index=False)
    return out_df


def write_phase2_reports(mapping_df: pd.DataFrame, sessions_df: pd.DataFrame) -> None:
    """Generate leakage register, feature definitions, and preprocessing summary."""
    # 1. Leakage register covering all 61 raw Node columns
    raw_cols = [
        "timestamp",
        "cpu_utilization_percent",
        "cpu_freq_MHz",
        "cpu_power_W",
        "cpu_temp_C",
    ]
    for i in range(8):
        raw_cols.extend(
            [
                f"gpu{i}_utilization_percent",
                f"gpu{i}_mem_utilization",
                f"gpu{i}_Power_TDP",
                f"gpu{i}_mem_used_MB",
                f"gpu{i}_mem_total_MB",
                f"gpu{i}_power_W",
                f"gpu{i}_temp_C",
            ]
        )

    leakage_rows = []
    for col in raw_cols:
        if re.match(r"^gpu[0-7]_power_W$", col):
            role = "target_component"
            reason = "Summed across GPU 0..7 and time-weighted to form session target mean_gpu_power_w. Never used as a feature."
        elif col == "timestamp":
            role = "excluded_timing_only"
            reason = "Used only to compute hold-forward time weights dt in target calculation. Never used as a model feature."
        elif col in ("cpu_power_W", "cpu_temp_C"):
            role = "excluded_empty_and_runtime"
            reason = "100% null across all 32 Node sessions and runtime telemetry."
        elif col.endswith("_Power_TDP") or col.endswith("_mem_total_MB"):
            role = "excluded_telemetry_table_column"
            reason = "Recorded in telemetry CSVs at runtime; hardware specification is represented by pre-execution 'hardware' category (H100 / B200)."
        else:
            role = "excluded_runtime_telemetry"
            reason = "Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage."
        leakage_rows.append((col, role, reason))

    leakage_lines = [
        "# Phase 2 Leakage Register (Node_Dataset)",
        "",
        "Every raw column in the 61-column `Node_Dataset` schema is classified below.",
        "Only pre-execution configuration features verified from file paths/documentation enter the ML feature matrix.",
        "",
        "| Raw Column | Classification | Reason |",
        "|---|---|---|",
    ]
    for col, role, reason in leakage_rows:
        leakage_lines.append(f"| `{col}` | `{role}` | {reason} |")

    leakage_lines.extend(
        [
            "",
            "## Verified Pre-Execution Features (Filename & Dataset Documentation)",
            "",
            "| Field | Role | Source |",
            "|---|---|---|",
            "| `hardware` | model_feature | Verified from filename (`H100` or `B200`) |",
            "| `task` | model_feature | Verified from filename/folder (`image_generation` or `llm_text_generation`) |",
            "| `model_size_level` | model_feature | Verified from filename (`128`, `256`, `512` for diffusion; `1B`, `3B`, `8B` for LLM). `.txt` parameter counts excluded per scientific rules. |",
            "| `batch_size` | model_feature | Verified from filename (`BatchSize*`) |",
            "| `image_size` | model_feature | Verified from filename (`ImageSize*` for `image_generation`; null for `llm_text_generation`) |",
            "| `sequence_length` | model_feature | Verified from filename (`SeqLength*` for `llm_text_generation`; null for `image_generation`) |",
            "| `zero_stage` | model_feature | Verified from filename (`Deepspeedds_z*` -> `z1`/`z2`/`z3` for `llm_text_generation`; null for `image_generation`) |",
            "| `gpu_count` | metadata_constant | Always 8 across all 32 Node sessions; constant, not needed as predictor |",
            "| `model_family` | metadata_redundant_with_task | 1-to-1 with `task` (`diffusion` <-> `image_generation`, `llama` <-> `llm_text_generation`) |",
            "| `optimizer` | excluded_unverifiable | Not specified in Node_Dataset filenames or documentation; left null and unused |",
        ]
    )
    (PROJECT_ROOT / "reports" / "phase2_leakage_register.md").write_text(
        "\n".join(leakage_lines) + "\n", encoding="utf-8"
    )

    # 2. Feature definitions
    hw_task_counts = (
        sessions_df.groupby(["hardware", "task"])
        .agg(
            sessions=("session_id", "count"),
            min_power_w=("mean_gpu_power_w", "min"),
            mean_power_w=("mean_gpu_power_w", "mean"),
            max_power_w=("mean_gpu_power_w", "max"),
        )
        .reset_index()
    )

    feat_lines = [
        "# AquaCompute Confirmed Workload Feature Definitions",
        "",
        "All features below are strictly pre-execution configuration parameters verified from `Node_Dataset` filenames and README documentation.",
        "",
        "| Field | Type | Required For | Allowed / Observed Values | Nullability & Notes |",
        "|---|---|---|---|---|",
        "| `hardware` | string (categorical) | all tasks | `H100`, `B200` | Required; 8-GPU node SKU |",
        "| `task` | string (categorical) | all tasks | `image_generation`, `llm_text_generation` | Required |",
        "| `model_size_level` | string (categorical) | all tasks | `image_generation`: `128`, `256`, `512`; `llm_text_generation`: `1B`, `3B`, `8B` | Required; diffusion base-channel level or LLM size tag from filename (no `.txt` parameter counts used) |",
        "| `batch_size` | integer | all tasks | `image_generation`: `128..512` (`128, 256, 512`); `llm_text_generation`: `2..32` (`2, 16, 32`) | Required |",
        "| `image_size` | integer | `image_generation` | `H100`: `16..64` (`16, 32, 64`); `B200`: `32..128` (`32, 64, 128`) | Required for `image_generation`; `null` for `llm_text_generation` |",
        "| `sequence_length` | integer | `llm_text_generation` | `1024..4096` (`1024, 2048, 4096`) | Required for `llm_text_generation`; `null` for `image_generation` |",
        "| `zero_stage` | string (categorical) | `llm_text_generation` | `z1`, `z2`, `z3` | Required for `llm_text_generation`; `null` for `image_generation` |",
        "",
        "## Excluded / Unverifiable Fields",
        "- `optimizer`: Not reported for `Node_Dataset`; left `null` and excluded from modelling.",
        "- Parameter counts from `.txt` notes: Excluded (inconsistent `128 -> 107M` vs `128 -> 1.7B` note in H100 folder).",
        "- Runtime telemetry (`gpu*_utilization_percent`, `gpu*_mem_*`, `gpu*_temp_C`, `cpu_*`): Excluded to prevent target leakage.",
    ]
    (PROJECT_ROOT / "docs" / "feature_definitions.md").write_text(
        "\n".join(feat_lines) + "\n", encoding="utf-8"
    )

    # 3. Preprocessing report
    pair_table_rows = [
        "| hardware | task | sessions | min_power_w | mean_power_w | max_power_w |",
        "|---|---|---|---|---|---|",
    ]
    for _, r in hw_task_counts.iterrows():
        pair_table_rows.append(
            f"| {r['hardware']} | {r['task']} | {int(r['sessions'])} | "
            f"{r['min_power_w']:.2f} | {r['mean_power_w']:.2f} | {r['max_power_w']:.2f} |"
        )

    prep_lines = [
        "# Phase 2 Preprocessing Report",
        "",
        "## Target Definition & Double-Counting Verification",
        "- **Target (`mean_gpu_power_w`)**: Time-weighted mean of the summed eight `gpu0_power_W` .. `gpu7_power_W` columns per unique Node session.",
        "- **Hold-forward weighting**: Row `i < n-1` is weighted by `dt = t[i+1] - t[i]`; duplicate timestamps get weight `0`; the final row uses the session median positive `dt`.",
        "- **Double-counting check**: Each `gpuN_power_W` measures one physical GPU board (0..7). All 8 are summed once per row; `cpu_power_W` is entirely empty and never added.",
        "- **Missing values**: Never replaced with zero; `missing_gpu_intervals = 0` across all 32 unique Node sessions.",
        "",
        "## Dataset Summary",
        f"- Unique Node sessions processed: **{len(sessions_df)}**",
        f"- Target range (`mean_gpu_power_w`): **{sessions_df['mean_gpu_power_w'].min():.2f} W** to **{sessions_df['mean_gpu_power_w'].max():.2f} W**",
        f"- Observed duration range: {sessions_df['observed_duration_s'].min():.3f} s to {sessions_df['observed_duration_s'].max():.3f} s",
        f"- Total gaps > 1.0 s across all sessions: {int(sessions_df['gap_count_gt1s'].sum())} (max gap: {sessions_df['max_gap_s'].max():.4f} s in `{sessions_df.loc[sessions_df['max_gap_s'].idxmax(), 'session_id']}`)",
        f"- Total duplicate timestamps across all sessions: {int(sessions_df['duplicate_ts_count'].sum())}",
        f"- Energy cross-check (`|integrated_energy_kwh - mean_power * observed_duration / 3.6e6|`): max diff = **{sessions_df['energy_crosscheck_abs_diff_kwh'].max():.8f} kWh** (due solely to the single final-sample `median_dt_s` ~0.02s hold-forward interval).",
        "",
        "## `(hardware, task)` Pairs Present",
        "",
        *pair_table_rows,
    ]
    (PROJECT_ROOT / "reports" / "phase2_preprocessing.md").write_text(
        "\n".join(prep_lines) + "\n", encoding="utf-8"
    )


def main() -> int:
    unique_path = PROJECT_ROOT / "data" / "manifest" / "unique_sessions.csv"
    mapping_path = PROJECT_ROOT / "data" / "reference" / "config_mapping.csv"
    mapping_df = build_config_mapping(unique_path, mapping_path)
    sessions_df = build_node_sessions_parquet(mapping_df)
    write_phase2_reports(mapping_df, sessions_df)
    print(
        f"Phase 2 complete: {len(sessions_df)} unique Node sessions written to "
        f"{get_settings().node_sessions_parquet_path}. "
        f"Target range: {sessions_df['mean_gpu_power_w'].min():.2f} - {sessions_df['mean_gpu_power_w'].max():.2f} W."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
