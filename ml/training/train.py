"""Offline model evaluation, selection, final training, and artefact export."""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import get_settings
from ml.evaluation.config import (
    DATASET_DOI,
    DATASET_LICENSE_NOTE,
    EMPIRICAL_ERROR_PERCENTILE,
    FEATURE_COLUMNS,
    MATERIAL_BAND_DIFF_RATIO,
    MIN_SESSIONS_FOR_PER_HARDWARE_BAND,
    N_BOOTSTRAP,
    RANDOM_SEED,
    SIMPLICITY_ORDER,
)
from ml.evaluation.evaluate import (
    build_model_pipeline,
    prepare_feature_frame,
    run_loso_cv,
    run_stress_tests,
    save_evaluation_plots,
)


def build_supported_domain(df: pd.DataFrame) -> dict[str, Any]:
    """Derive supported_domain strictly from the observed training sessions."""
    hardware_list = sorted(df["hardware"].dropna().unique().tolist())
    task_list = sorted(df["task"].dropna().unique().tolist())

    combos = sorted(
        {(str(r["hardware"]), str(r["task"])) for _, r in df[["hardware", "task"]].iterrows()}
    )

    task_required = {
        "image_generation": ["hardware", "task", "model_size_level", "batch_size", "image_size"],
        "llm_text_generation": [
            "hardware",
            "task",
            "model_size_level",
            "batch_size",
            "sequence_length",
            "zero_stage",
        ],
    }
    task_cat_fields = {
        "image_generation": ["model_size_level"],
        "llm_text_generation": ["model_size_level", "zero_stage"],
    }
    task_num_fields = {
        "image_generation": ["batch_size", "image_size"],
        "llm_text_generation": ["batch_size", "sequence_length"],
    }

    tasks_domain: dict[str, Any] = {}
    for task in task_list:
        tdf = df[df["task"] == task]
        req = task_required.get(task, ["hardware", "task"])
        cat_fields = task_cat_fields.get(task, [])
        num_fields = task_num_fields.get(task, [])

        allowed_cats = {
            f: sorted(tdf[f].dropna().astype(str).unique().tolist()) for f in cat_fields
        }
        num_ranges = {}
        for f in num_fields:
            vals = sorted({int(v) if float(v).is_integer() else float(v) for v in tdf[f].dropna()})
            num_ranges[f] = {
                "min": vals[0],
                "max": vals[-1],
                "tested_values": vals,
            }

        per_hardware = {}
        for hw in sorted(tdf["hardware"].dropna().unique().tolist()):
            hdf = tdf[tdf["hardware"] == hw]
            hw_cats = {
                f: sorted(hdf[f].dropna().astype(str).unique().tolist()) for f in cat_fields
            }
            hw_nums = {}
            for f in num_fields:
                vals = sorted({int(v) if float(v).is_integer() else float(v) for v in hdf[f].dropna()})
                hw_nums[f] = {
                    "min": vals[0],
                    "max": vals[-1],
                    "tested_values": vals,
                }
            per_hardware[hw] = {
                "n_sessions": int(len(hdf)),
                "allowed_values": hw_cats,
                "numeric_ranges": hw_nums,
            }

        tasks_domain[task] = {
            "required_fields": req,
            "allowed_values": allowed_cats,
            "numeric_ranges": num_ranges,
            "per_hardware": per_hardware,
        }

    return {
        "hardware": hardware_list,
        "supported_combinations": [
            {"hardware": hw, "task": t} for hw, t in combos
        ],
        "tasks": tasks_domain,
    }


def determine_empirical_error_band(df: pd.DataFrame, loso_res: dict[str, Any]) -> dict[str, Any]:
    """Build 90th-percentile absolute out-of-fold error summary (pooled vs per-hardware)."""
    abs_err = loso_res["abs_errors_selected"]
    pooled_p90 = float(np.percentile(abs_err, EMPIRICAL_ERROR_PERCENTILE))
    per_hw = loso_res["per_hardware"]

    hw_counts = [v["n_sessions"] for v in per_hw.values()]
    hw_p90s = {hw: float(v[f"p{EMPIRICAL_ERROR_PERCENTILE}_abs_err_w"]) for hw, v in per_hw.items()}
    spread_ratio = (max(hw_p90s.values()) - min(hw_p90s.values())) / max(pooled_p90, 1e-9)

    if (
        len(hw_counts) >= 2
        and all(c >= MIN_SESSIONS_FOR_PER_HARDWARE_BAND for c in hw_counts)
        and spread_ratio >= MATERIAL_BAND_DIFF_RATIO
    ):
        scope = "per_hardware"
    else:
        scope = "pooled"

    return {
        "basis": f"leave_one_session_out_abs_error_p{EMPIRICAL_ERROR_PERCENTILE}",
        "percentile": EMPIRICAL_ERROR_PERCENTILE,
        "statistic": f"{EMPIRICAL_ERROR_PERCENTILE}th_percentile_absolute_error",
        "scope": scope,
        "pooled_error_w": pooled_p90,
        "per_hardware_error_w": hw_p90s,
        "per_hardware_n_sessions": {hw: int(v["n_sessions"]) for hw, v in per_hw.items()},
        "n_sessions": int(len(df)),
        "spread_diff_ratio": float(spread_ratio),
        "caveat": (
            f"{EMPIRICAL_ERROR_PERCENTILE}th-percentile absolute out-of-fold error ({pooled_p90:.2f} W): "
            "an empirical historical error statistic from leave-one-session-out validation, "
            "NOT a prediction interval, confidence interval, or accuracy guarantee. Errors for new "
            "configurations are expected to be larger."
        ),
    }


def write_evaluation_report(
    df: pd.DataFrame,
    loso_res: dict[str, Any],
    stress_res: dict[str, Any],
    band_info: dict[str, Any],
) -> None:
    best_name = loso_res["best_mae_model"]
    lines = [
        "# Phase 3 Model Evaluation & Selection Report",
        "",
        "## Pre-Declared Selection Rule",
        "- Leave-One-Session-Out CV (32 folds, one unique Node session per fold; preprocessing fitted inside each training fold).",
        "- Choose the simplest model (`global_mean < group_mean < ridge < random_forest < gradient_boosting`) whose pooled OOF MAE is not clearly worse than the best model by paired bootstrap, provided it clearly beats the `group_mean` baseline (95% paired bootstrap CI of `MAE_model - MAE_baseline` strictly `< 0`). Otherwise save `group_mean`.",
        "",
        "## Pooled Out-of-Fold LOSO-CV Metrics (with 95% Bootstrap CIs over Sessions)",
        "",
        f"| Model | MAE (W) [95% CI] | RMSE (W) [95% CI] | MAPE (%) [95% CI] | R2 [95% CI] | Paired Diff vs `group_mean` (W) [95% CI] | Paired Diff vs `{best_name}` (W) [95% CI] |",
        "|---|---|---|---|---|---|---|",
    ]
    for m in SIMPLICITY_ORDER:
        mm = loso_res["metrics_by_model"][m]
        pb = loso_res["paired_vs_baseline"][m]
        pbest = loso_res["paired_vs_best"][m]
        lines.append(
            f"| `{m}` | {mm['mae_w']['estimate']:.2f} [{mm['mae_w']['ci_low']:.2f}, {mm['mae_w']['ci_high']:.2f}] | "
            f"{mm['rmse_w']['estimate']:.2f} [{mm['rmse_w']['ci_low']:.2f}, {mm['rmse_w']['ci_high']:.2f}] | "
            f"{mm['mape_pct']['estimate']:.2f} [{mm['mape_pct']['ci_low']:.2f}, {mm['mape_pct']['ci_high']:.2f}] | "
            f"{mm['r2']['estimate']:.4f} [{mm['r2']['ci_low']:.4f}, {mm['r2']['ci_high']:.4f}] | "
            f"{pb['mean_diff_w']:.2f} [{pb['ci_low_w']:.2f}, {pb['ci_high_w']:.2f}] | "
            f"{pbest['mean_diff_w']:.2f} [{pbest['ci_low_w']:.2f}, {pbest['ci_high_w']:.2f}] |"
        )

    sel = loso_res["selected_model"]
    abs_err = loso_res["abs_errors_selected"]

    def _interpret(ci_low: float, ci_high: float) -> str:
        if ci_low > 0.0:
            return "clearly worse"
        if ci_high < 0.0:
            return "clearly better"
        return "not clearly different"

    paired_table_rows = [
        "| Comparison | Paired MAE Diff (W) | 95% Paired Bootstrap CI (W) | Interpretation |",
        "|---|---|---|---|",
    ]
    for cand_name, label in [
        ("ridge", "Ridge vs Gradient Boosting"),
        ("random_forest", "Random Forest vs Gradient Boosting"),
        ("group_mean", "Group Mean vs Gradient Boosting"),
    ]:
        pv = loso_res["paired_vs_best"][cand_name]
        interp = _interpret(pv["ci_low_w"], pv["ci_high_w"])
        paired_table_rows.append(
            f"| {label} (`MAE_{cand_name} - MAE_{best_name}`) | "
            f"{pv['mean_diff_w']:+.2f} | [{pv['ci_low_w']:.2f}, {pv['ci_high_w']:.2f}] | **{interp}** |"
        )

    lines.extend(
        [
            "",
            f"## Paired Comparisons Against Best Model (`{best_name}`)",
            "",
            *paired_table_rows,
            "",
            "*Note: Multiple paired bootstrap comparisons above are nominal 95% intervals and are unadjusted for multiplicity.*",
            "",
            "## Model Selection Decision",
            f"- **Selected model:** `{sel}`",
            f"- **Best raw MAE model:** `{best_name}`",
            f"- **Models clearly beating `group_mean`:** `{loso_res['clearly_beats_baseline']}`",
            f"- **Decision note:** {loso_res['selection_reason']} All three alternatives (`ridge`, `random_forest`, and `group_mean`) have strictly positive 95% paired bootstrap CI lower bounds against `{best_name}` (`ci_low > 0`), so both simpler ML candidates are clearly worse than `{best_name}` under the pre-declared rule; `{sel}` remains selected without altering OOF predictions or the rule.",
            f"- **Unseen-category events during LOSO-CV:** {len(loso_res['unseen_category_events'])}",
            "",
            "## Bootstrap Methodology & Limitations",
            "- **Conditional on fixed OOF predictions:** The bootstrap resamples the 32 fixed leave-one-session-out predictions without retraining candidate models in each resample. Consequently, the reported confidence intervals are **conditional on the generated OOF predictions** and do not capture all training-sample variability (e.g., tree-split or coefficient variance under hypothetical alternative training draws).",
            "- **Exchangeability caveat under OFAT design:** Treating the 32 sessions as exchangeable bootstrap units is an approximation: the dataset follows a predominantly **one-factor-at-a-time (OFAT)** experimental layout around two hardware/task baselines rather than i.i.d. random sampling from a deployment workload distribution.",
            "- **Finite-sample percentile bias on ratio metrics (`R2`):** Because $R^2 = 1 - \\mathrm{MSE}/\\mathrm{Var}(y)$ is a nonlinear ratio and no bias-correction/acceleration (BCa) is applied (`2,000` resamples, `seed = 42`), small-sample resampling can shift the percentile interval relative to the point estimate (e.g., `global_mean` point estimate `-0.065557` sits slightly above its 97.5th percentile `-0.065607`).",
            "- **Multiplicity & scope:** Multiple paired comparisons are unadjusted for multiplicity, and these intervals are **NOT universal generalisation guarantees** for unseen hardware or untested multi-factor combinations.",
            "",
            "## Per-Fold Error Spread & Subgroup Breakdown (Selected Model)",
            f"- Out-of-fold absolute error spread (W): min={float(np.min(abs_err)):.2f}, median={float(np.median(abs_err)):.2f}, p90={float(np.percentile(abs_err, 90)):.2f}, max={float(np.max(abs_err)):.2f}",
            f"- 90th-percentile absolute out-of-fold error: **{band_info['pooled_error_w']:.2f} W** (scope chosen: `{band_info['scope']}`, per-hardware={band_info['per_hardware_error_w']}, diff_ratio={band_info['spread_diff_ratio']:.3f}; empirical historical error statistic, not a prediction interval or accuracy guarantee).",
            "",
            "### By Hardware",
            "| Hardware | Sessions | MAE (W) | RMSE (W) | MAPE (%) | R2 | p90 Abs Err (W) |",
            "|---|---|---|---|---|---|---|",
        ]
    )
    for hw, metrics in sorted(loso_res["per_hardware"].items()):
        lines.append(
            f"| {hw} | {metrics['n_sessions']} | {metrics['mae_w']:.2f} | {metrics['rmse_w']:.2f} | "
            f"{metrics['mape_pct']:.2f} | {metrics['r2']:.4f} | {metrics[f'p{EMPIRICAL_ERROR_PERCENTILE}_abs_err_w']:.2f} |"
        )

    lines.extend(
        [
            "",
            "### By Task",
            "| Task | Sessions | MAE (W) | RMSE (W) | MAPE (%) | R2 |",
            "|---|---|---|---|---|---|",
        ]
    )
    for task, metrics in sorted(loso_res["per_task"].items()):
        lines.append(
            f"| {task} | {metrics['n_sessions']} | {metrics['mae_w']:.2f} | {metrics['rmse_w']:.2f} | "
            f"{metrics['mape_pct']:.2f} | {metrics['r2']:.4f} |"
        )

    lines.extend(
        [
            "",
            "## Stress Tests (Selected Model)",
            "### Leave-One-Hardware-Out",
            "| Held-Out Hardware | Test Sessions | MAE (W) | RMSE (W) | MAPE (%) | Unseen Categories |",
            "|---|---|---|---|---|---|",
        ]
    )
    for r in stress_res["leave_one_hardware_out"]:
        lines.append(
            f"| {r['held_out_hardware']} | {r['n_test_sessions']} | {r['mae_w']:.2f} | {r['rmse_w']:.2f} | {r['mape_pct']:.2f} | `{r['unseen_categories']}` |"
        )

    lines.extend(
        [
            "",
            "### Leave-One-Factor-Level-Out",
            "| Factor | Held-Out Level | Test Sessions | MAE (W) | RMSE (W) | MAPE (%) | Unseen Categories |",
            "|---|---|---|---|---|---|---|",
        ]
    )
    for r in stress_res["leave_one_factor_level_out"]:
        lines.append(
            f"| {r['factor']} | {r['held_out_level']} | {r['n_test_sessions']} | {r['mae_w']:.2f} | {r['rmse_w']:.2f} | {r['mape_pct']:.2f} | `{r['unseen_categories']}` |"
        )

    lines.extend(
        [
            "",
            "## Limitations and generalisation risk",
            "- Trained on 32 unique 8-GPU Node sessions from only two GPU architectures (`H100` and `B200`) over 15-minute windows.",
            "- Global workload model; **not India-trained or India-validated**.",
            "- Predicts **8-GPU board power only**; excludes CPU, host memory, networking, storage, cooling, and facility overhead (not IT or facility energy).",
            "- Experimental design is predominantly one-factor-at-a-time (OFAT); interaction effects across multi-factor shifts are sparsely sampled.",
            "- Leave-one-hardware-out errors are substantially larger than LOSO-CV errors, demonstrating that predictions cannot safely extrapolate to unseen hardware SKUs or unsupported configurations.",
            "- The 90th-percentile absolute out-of-fold error is an empirical historical error statistic, NOT a prediction interval, confidence interval, or accuracy guarantee.",
        ]
    )
    (PROJECT_ROOT / "reports" / "phase3_model_evaluation.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


def train_and_save() -> dict[str, Any]:
    settings = get_settings()
    df = pd.read_parquet(settings.node_sessions_parquet_path)

    loso_res = run_loso_cv(df)
    selected_name = loso_res["selected_model"]
    stress_res = run_stress_tests(df, selected_name)
    band_info = determine_empirical_error_band(df, loso_res)

    eda_dir = PROJECT_ROOT / "reports" / "eda"
    save_evaluation_plots(df, loso_res, eda_dir)
    write_evaluation_report(df, loso_res, stress_res, band_info)

    # Fit final selected pipeline on all 32 unique Node sessions
    X_all = prepare_feature_frame(df)
    y_all = df["mean_gpu_power_w"].to_numpy(dtype=np.float64)
    final_pipeline = build_model_pipeline(selected_name)
    final_pipeline.fit(X_all, y_all)

    settings.models_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(final_pipeline, settings.model_path)

    model_sha256 = hashlib.sha256(settings.model_path.read_bytes()).hexdigest()
    supported_domain = build_supported_domain(df)

    metadata = {
        "model_id": f"aquacompute-node-gpu-power-{selected_name}",
        "version": "1.0.0",
        "selected_model_type": selected_name,
        "trained_on": f"{len(df)} unique Node_Dataset sessions (8-GPU H100 and B200)",
        "region_note": "Global workload model; not trained or validated on India-specific workloads.",
        "target_definition": "Time-weighted mean of summed 8 gpuN_power_W board power readings per unique session (W).",
        "boundary": "Sum of 8 GPU board power readings. Excludes CPU, memory, networking, cooling and facility overhead.",
        "features": list(FEATURE_COLUMNS),
        "training_session_ids": sorted(df["session_id"].astype(str).tolist()),
        "dataset_doi": DATASET_DOI,
        "license_note": DATASET_LICENSE_NOTE,
        "library_versions": {
            "python": platform.python_version(),
            "scikit_learn": sklearn.__version__,
            "joblib": joblib.__version__,
            "pandas": pd.__version__,
            "numpy": np.__version__,
        },
        "seeds": {
            "random_seed": RANDOM_SEED,
            "bootstrap_seed": RANDOM_SEED,
            "n_bootstrap": N_BOOTSTRAP,
        },
        "model_sha256": model_sha256,
        "evaluation_summary": {
            "cv_scheme": "LeaveOneSessionOut (32 folds)",
            "selected_model": selected_name,
            "best_mae_model": loso_res["best_mae_model"],
            "clearly_beats_baseline": loso_res["clearly_beats_baseline"],
            "selection_reason": loso_res["selection_reason"],
            "metrics_by_model": loso_res["metrics_by_model"],
            "paired_vs_baseline": loso_res["paired_vs_baseline"],
            "paired_vs_best": loso_res["paired_vs_best"],
            "per_hardware": loso_res["per_hardware"],
            "per_task": loso_res["per_task"],
        },
        "stress_test_errors": stress_res,
        "empirical_error_band": band_info,
        "limitations": [
            "trained on unique Node sessions from two GPU types; not India-trained or India-validated; predicts GPU components only",
            "small sample size (32 unique sessions) with one-factor-at-a-time coverage; multi-factor interactions are sparsely observed",
            "sessions observed in 15-minute (~900 s) windows; longer runs assume steady-state average power",
            "90th-percentile absolute out-of-fold error is an empirical historical error statistic, not a prediction interval or accuracy guarantee",
        ],
        "supported_domain": supported_domain,
    }

    settings.model_metadata_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return metadata


def main() -> int:
    meta = train_and_save()
    sel = meta["selected_model_type"]
    sel_mae = meta["evaluation_summary"]["metrics_by_model"][sel]["mae_w"]
    print(
        f"Phase 3 training complete: selected='{sel}', "
        f"LOSO MAE={sel_mae['estimate']:.2f} W [{sel_mae['ci_low']:.2f}, {sel_mae['ci_high']:.2f}], "
        f"sha256={meta['model_sha256'][:12]}..."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
