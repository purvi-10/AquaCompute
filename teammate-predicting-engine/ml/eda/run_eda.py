"""Phase 3 Exploratory Data Analysis (EDA) on unique Node_Dataset sessions."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import get_settings
from ml.data_processing.workload_reader import list_workload_entries, open_workload_stream
from ml.features.target import GPU_POWER_COLUMNS


def compute_within_session_stability(sessions_df: pd.DataFrame) -> pd.DataFrame:
    """Measure within-session power stability across early/mid/late thirds."""
    settings = get_settings()
    entries_map = {e.relative_path: e for e in list_workload_entries(settings)}
    rows = []
    for _, srow in sessions_df.iterrows():
        entry = entries_map[srow["canonical_path"]]
        with open_workload_stream(entry, settings) as stream:
            df = pd.read_csv(stream, usecols=list(GPU_POWER_COLUMNS))
        total_w = df[list(GPU_POWER_COLUMNS)].sum(axis=1).to_numpy(dtype=np.float64)
        n = len(total_w)
        t1 = float(np.mean(total_w[: n // 3]))
        t2 = float(np.mean(total_w[n // 3 : 2 * n // 3]))
        t3 = float(np.mean(total_w[2 * n // 3 :]))
        rows.append(
            {
                "session_id": srow["session_id"],
                "hardware": srow["hardware"],
                "task": srow["task"],
                "mean_w": float(np.mean(total_w)),
                "std_w": float(np.std(total_w)),
                "cv": float(np.std(total_w) / np.mean(total_w)),
                "third1_w": t1,
                "third2_w": t2,
                "third3_w": t3,
                "max_third_drift_pct": float(max(abs(t1 - t2), abs(t2 - t3), abs(t1 - t3)) / np.mean(total_w) * 100.0),
            }
        )
    return pd.DataFrame(rows)


def generate_eda_figures(df: pd.DataFrame, stab_df: pd.DataFrame, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Counts & target distribution by (hardware, task)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    counts = df.groupby(["hardware", "task"]).size().unstack(fill_value=0)
    counts.plot(kind="bar", ax=axes[0], rot=0)
    axes[0].set_title("Session Counts by Hardware and Task (n=32)")
    axes[0].set_ylabel("Sessions")

    groups = []
    labels = []
    for (hw, task), grp in df.groupby(["hardware", "task"]):
        groups.append(grp["mean_gpu_power_w"].to_numpy())
        labels.append(f"{hw}\n{task}")
    axes[1].boxplot(groups, tick_labels=labels)
    axes[1].set_title("Time-Weighted Mean 8-GPU Power by (Hardware, Task)")
    axes[1].set_ylabel("Mean GPU Power (W)")
    fig.tight_layout()
    fig.savefig(out_dir / "counts_and_target_by_group.png", dpi=150)
    plt.close(fig)

    # 2. One-factor-at-a-time effects: Diffusion (image_generation)
    img_df = df[df["task"] == "image_generation"].copy()
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.2))
    for ax, factor, title in [
        (axes[0], "batch_size", "Diffusion: Batch Size (ModelSize=128, Img=32)"),
        (axes[1], "image_size", "Diffusion: Image Size (ModelSize=128, BS=128)"),
        (axes[2], "model_size_level", "Diffusion: Model Size Level (Img=32, BS=128)"),
    ]:
        if factor == "batch_size":
            sub = img_df[(img_df["model_size_level"] == "128") & (img_df["image_size"] == 32)]
        elif factor == "image_size":
            sub = img_df[(img_df["model_size_level"] == "128") & (img_df["batch_size"] == 128)]
        else:
            sub = img_df[(img_df["image_size"] == 32) & (img_df["batch_size"] == 128)]
        for hw, hgrp in sub.groupby("hardware"):
            hgrp_s = hgrp.sort_values(factor)
            ax.plot(hgrp_s[factor].astype(str), hgrp_s["mean_gpu_power_w"], marker="o", label=hw)
        ax.set_title(title)
        ax.set_ylabel("Mean GPU Power (W)")
        ax.legend()
    fig.tight_layout()
    fig.savefig(out_dir / "ofat_image_generation.png", dpi=150)
    plt.close(fig)

    # 3. One-factor-at-a-time effects: LLM (llm_text_generation)
    llm_df = df[df["task"] == "llm_text_generation"].copy()
    fig, axes = plt.subplots(2, 2, figsize=(11, 8))
    slices = [
        (axes[0, 0], "batch_size", (llm_df["model_size_level"] == "8B") & (llm_df["sequence_length"] == 2048) & (llm_df["zero_stage"] == "z3"), "LLM: Batch Size (8B, Seq=2048, z3)"),
        (axes[0, 1], "model_size_level", (llm_df["batch_size"] == 16) & (llm_df["sequence_length"] == 2048) & (llm_df["zero_stage"] == "z3"), "LLM: Model Size (BS=16, Seq=2048, z3)"),
        (axes[1, 0], "sequence_length", (llm_df["model_size_level"] == "8B") & (llm_df["batch_size"] == 16) & (llm_df["zero_stage"] == "z3"), "LLM: Sequence Length (8B, BS=16, z3)"),
        (axes[1, 1], "zero_stage", (llm_df["model_size_level"] == "8B") & (llm_df["batch_size"] == 16) & (llm_df["sequence_length"] == 2048), "LLM: ZeRO Stage (8B, BS=16, Seq=2048)"),
    ]
    for ax, factor, mask, title in slices:
        sub = llm_df[mask]
        for hw, hgrp in sub.groupby("hardware"):
            if factor == "model_size_level":
                order = {"1B": 1, "3B": 3, "8B": 8}
                hgrp_s = hgrp.assign(_ord=hgrp[factor].map(order)).sort_values("_ord")
            else:
                hgrp_s = hgrp.sort_values(factor)
            ax.plot(hgrp_s[factor].astype(str), hgrp_s["mean_gpu_power_w"], marker="o", label=hw)
        ax.set_title(title)
        ax.set_ylabel("Mean GPU Power (W)")
        ax.legend()
    fig.tight_layout()
    fig.savefig(out_dir / "ofat_llm_text_generation.png", dpi=150)
    plt.close(fig)

    # 4. Within-session stability & sampling diagnostics
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    axes[0].scatter(stab_df["mean_w"], stab_df["cv"] * 100.0)
    axes[0].set_title("Within-Session Coefficient of Variation vs Mean Power")
    axes[0].set_xlabel("Session Mean Power (W)")
    axes[0].set_ylabel("Within-Session CV (%)")

    axes[1].bar(range(len(df)), df["max_gap_s"])
    axes[1].axhline(1.0, color="red", linestyle="--", label="1.0s threshold")
    axes[1].set_title("Max Sampling Gap per Session (s)")
    axes[1].set_xlabel("Session Index (NODE_001..NODE_032)")
    axes[1].set_ylabel("Max Gap (s)")
    axes[1].legend()
    fig.tight_layout()
    fig.savefig(out_dir / "stability_and_gaps.png", dpi=150)
    plt.close(fig)


def write_eda_summary(df: pd.DataFrame, stab_df: pd.DataFrame, out_dir: Path) -> None:
    grp_stats = df.groupby(["hardware", "task"])["mean_gpu_power_w"].agg(["count", "min", "mean", "std", "max"])
    lines = [
        "# Phase 3 Exploratory Data Analysis Summary",
        "",
        "## Data Limits (Critical Context)",
        "- **Small sample size:** Only **32** unique 8-GPU Node sessions exist.",
        "- **Two hardware types only:** NVIDIA `H100` (16 sessions) and `B200` (16 sessions).",
        "- **One-factor-at-a-time (OFAT) experimental design:** Factors are varied one at a time around a default configuration per task (`ModelSize=128, ImageSize=32, BatchSize=128` for diffusion; `8B, SeqLength=2048, z3, BatchSize=16` for LLM), so multi-factor interactions are almost completely unobserved.",
        "- **Fixed 15-minute observation windows:** Every session spans ~899.98 s (~15 min).",
        "",
        "## Observations vs Hypotheses",
        f"- **OBSERVATION (Hardware & Task Shifts):** Mean 8-GPU power varies strongly by `(hardware, task)`: "
        + "; ".join(
            f"{hw}/{task}: n={int(r['count'])}, mean={r['mean']:.1f} W (range {r['min']:.1f}-{r['max']:.1f} W)"
            for (hw, task), r in grp_stats.iterrows()
        )
        + ".",
        "- **OBSERVATION (Sampling & Gaps):** Median sampling interval is 0.020 s across all 32 sessions; only 1 session (`NODE_010`) has a gap > 1.0 s (`2.7709 s`).",
        f"- **OBSERVATION (Within-Session Variability):** Within-session power CV ranges from {stab_df['cv'].min()*100:.1f}% to {stab_df['cv'].max()*100:.1f}%, and third-of-session drift ranges from {stab_df['max_third_drift_pct'].min():.2f}% to {stab_df['max_third_drift_pct'].max():.2f}%.",
        "- **HYPOTHESIS (Factor Scaling):** Larger batch size, model size, and image size generally increase mean GPU power within each hardware/task slice, though non-monotonic cases (e.g., `H100` diffusion BatchSize 256 vs 128, or ZeRO stage z1/z2/z3) appear and cannot be robustly separated from session noise without repeated runs.",
        "- **HYPOTHESIS (Generalisation Risk):** Because the training matrix lacks full factorial coverage, predictions at untested factor combinations or outside the two hardware/task types carry high extrapolation risk.",
        "",
        "## Generated Figures",
        "- `reports/eda/counts_and_target_by_group.png`",
        "- `reports/eda/ofat_image_generation.png`",
        "- `reports/eda/ofat_llm_text_generation.png`",
        "- `reports/eda/stability_and_gaps.png`",
    ]
    (out_dir / "eda_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    settings = get_settings()
    df = pd.read_parquet(settings.node_sessions_parquet_path)
    stab_df = compute_within_session_stability(df)
    out_dir = PROJECT_ROOT / "reports" / "eda"
    generate_eda_figures(df, stab_df, out_dir)
    write_eda_summary(df, stab_df, out_dir)
    print(f"EDA complete: figures and summary written to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
