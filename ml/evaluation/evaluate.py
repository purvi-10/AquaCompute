"""Model builders, LOSO-CV evaluation, paired bootstrap, and stress tests."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import LeaveOneOut
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from app.services.estimators import GroupMeanRegressor
from ml.evaluation.config import (
    BASELINE_MODEL_NAME,
    BOOTSTRAP_CI_LEVEL,
    CATEGORICAL_FEATURES,
    EMPIRICAL_ERROR_PERCENTILE,
    FEATURE_COLUMNS,
    MATERIAL_BAND_DIFF_RATIO,
    MIN_SESSIONS_FOR_PER_HARDWARE_BAND,
    N_BOOTSTRAP,
    NUMERIC_FEATURES,
    RANDOM_SEED,
    SIMPLICITY_ORDER,
    TARGET_COLUMN,
)


def make_preprocessor() -> ColumnTransformer:
    """Create unfitted ColumnTransformer to fit strictly inside training folds."""
    cat_pipe = Pipeline(
        [
            ("impute", SimpleImputer(strategy="constant", fill_value="NOT_APPLICABLE")),
            ("ohe", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )
    num_pipe = Pipeline(
        [
            ("impute", SimpleImputer(strategy="median", add_indicator=True)),
            ("scale", StandardScaler()),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("cat", cat_pipe, list(CATEGORICAL_FEATURES)),
            ("num", num_pipe, list(NUMERIC_FEATURES)),
        ],
        remainder="drop",
    )


def build_model_pipeline(model_name: str) -> Any:
    """Instantiate an unfitted model/pipeline for a given model name."""
    if model_name == "global_mean":
        return Pipeline([("model", DummyRegressor(strategy="mean"))])
    if model_name == "group_mean":
        return GroupMeanRegressor(group_cols=("hardware", "task"))
    if model_name == "ridge":
        return Pipeline(
            [
                ("prep", make_preprocessor()),
                ("model", Ridge(alpha=1.0, random_state=RANDOM_SEED)),
            ]
        )
    if model_name == "random_forest":
        return Pipeline(
            [
                ("prep", make_preprocessor()),
                (
                    "model",
                    RandomForestRegressor(
                        n_estimators=300,
                        max_depth=4,
                        min_samples_leaf=2,
                        random_state=RANDOM_SEED,
                    ),
                ),
            ]
        )
    if model_name == "gradient_boosting":
        return Pipeline(
            [
                ("prep", make_preprocessor()),
                (
                    "model",
                    GradientBoostingRegressor(
                        n_estimators=100,
                        max_depth=2,
                        learning_rate=0.05,
                        subsample=0.8,
                        random_state=RANDOM_SEED,
                    ),
                ),
            ]
        )
    raise ValueError(f"Unknown model name: {model_name}")


def prepare_feature_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Select confirmed pre-execution features with clean object/float types for sklearn."""
    X = df[list(FEATURE_COLUMNS)].copy()
    for col in CATEGORICAL_FEATURES:
        X[col] = X[col].astype(object).where(X[col].notna(), None)
    for col in NUMERIC_FEATURES:
        X[col] = pd.to_numeric(X[col], errors="coerce").astype(float)
    return X


def compute_pooled_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    mape = float(np.mean(np.abs((y_true - y_pred) / y_true)) * 100.0)
    r2 = float(r2_score(y_true, y_pred))
    return {"mae_w": mae, "rmse_w": rmse, "mape_pct": mape, "r2": r2}


def bootstrap_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    n_boot: int = N_BOOTSTRAP,
    seed: int = RANDOM_SEED,
) -> dict[str, dict[str, float]]:
    """Bootstrap percentile confidence intervals over sessions."""
    rng = np.random.default_rng(seed)
    n = len(y_true)
    alpha = (1.0 - BOOTSTRAP_CI_LEVEL) / 2.0
    maes, rmses, mapes, r2s = [], [], [], []
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        yt = y_true[idx]
        yp = y_pred[idx]
        m = compute_pooled_metrics(yt, yp)
        maes.append(m["mae_w"])
        rmses.append(m["rmse_w"])
        mapes.append(m["mape_pct"])
        # Guard degenerate all-equal y_true resamples
        r2s.append(m["r2"] if np.std(yt) > 1e-12 else float("nan"))

    point = compute_pooled_metrics(y_true, y_pred)
    out = {}
    for key, arr in [("mae_w", maes), ("rmse_w", rmses), ("mape_pct", mapes), ("r2", r2s)]:
        valid = np.asarray([v for v in arr if np.isfinite(v)], dtype=np.float64)
        out[key] = {
            "estimate": point[key],
            "ci_low": float(np.quantile(valid, alpha)),
            "ci_high": float(np.quantile(valid, 1.0 - alpha)),
        }
    return out


def paired_bootstrap_mae_diff(
    y_true: np.ndarray,
    pred_a: np.ndarray,
    pred_b: np.ndarray,
    n_boot: int = N_BOOTSTRAP,
    seed: int = RANDOM_SEED,
) -> dict[str, float]:
    """Bootstrap paired MAE difference: MAE(pred_a) - MAE(pred_b). Negative means A is better."""
    rng = np.random.default_rng(seed)
    n = len(y_true)
    err_a = np.abs(y_true - pred_a)
    err_b = np.abs(y_true - pred_b)
    point_diff = float(np.mean(err_a - err_b))
    diffs = np.empty(n_boot, dtype=np.float64)
    for i in range(n_boot):
        idx = rng.integers(0, n, size=n)
        diffs[i] = float(np.mean(err_a[idx] - err_b[idx]))
    alpha = (1.0 - BOOTSTRAP_CI_LEVEL) / 2.0
    return {
        "mean_diff_w": point_diff,
        "ci_low_w": float(np.quantile(diffs, alpha)),
        "ci_high_w": float(np.quantile(diffs, 1.0 - alpha)),
    }


def _find_unseen_categories(X_train: pd.DataFrame, X_test: pd.DataFrame) -> dict[str, list[str]]:
    unseen: dict[str, list[str]] = {}
    for col in CATEGORICAL_FEATURES:
        train_vals = set(X_train[col].dropna().astype(str).unique())
        test_vals = set(X_test[col].dropna().astype(str).unique())
        diff = sorted(test_vals - train_vals)
        if diff:
            unseen[col] = diff
    return unseen


def run_loso_cv(df: pd.DataFrame) -> dict[str, Any]:
    """Run identical Leave-One-Session-Out CV across all candidate models."""
    # Reset index so pandas labels and 0-based NumPy positional indices cannot misalign.
    df = df.reset_index(drop=True)
    X = prepare_feature_frame(df)
    y = df[TARGET_COLUMN].to_numpy(dtype=np.float64)
    loo = LeaveOneOut()
    folds = list(loo.split(X))

    oof_preds: dict[str, np.ndarray] = {m: np.empty(len(df), dtype=np.float64) for m in SIMPLICITY_ORDER}
    unseen_events: list[dict[str, Any]] = []

    for fold_idx, (train_idx, test_idx) in enumerate(folds):
        assert len(set(train_idx) & set(test_idx)) == 0
        X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
        y_train = y[train_idx]
        unseen = _find_unseen_categories(X_train, X_test)
        if unseen:
            unseen_events.append({"session_id": str(df.iloc[test_idx[0]]["session_id"]), "unseen": unseen})

        for model_name in SIMPLICITY_ORDER:
            est = build_model_pipeline(model_name)
            est.fit(X_train, y_train)
            pred = est.predict(X_test)
            oof_preds[model_name][test_idx] = pred

    metrics_by_model = {
        m: bootstrap_metrics(y, oof_preds[m]) for m in SIMPLICITY_ORDER
    }

    baseline_preds = oof_preds[BASELINE_MODEL_NAME]
    best_model = min(SIMPLICITY_ORDER, key=lambda m: metrics_by_model[m]["mae_w"]["estimate"])
    best_preds = oof_preds[best_model]

    paired_vs_baseline = {
        m: paired_bootstrap_mae_diff(y, oof_preds[m], baseline_preds)
        for m in SIMPLICITY_ORDER
    }
    paired_vs_best = {
        m: paired_bootstrap_mae_diff(y, oof_preds[m], best_preds)
        for m in SIMPLICITY_ORDER
    }

    # Pre-declared selection rule
    clearly_beats_baseline = [
        m
        for m in SIMPLICITY_ORDER
        if m != BASELINE_MODEL_NAME and paired_vs_baseline[m]["ci_high_w"] < 0.0
    ]
    if not clearly_beats_baseline:
        selected_model = BASELINE_MODEL_NAME
        selection_reason = (
            f"No candidate model clearly beat {BASELINE_MODEL_NAME} (upper 95% paired bootstrap "
            f"CI of MAE difference < 0); saved baseline per pre-declared rule."
        )
    else:
        eligible = [
            m
            for m in clearly_beats_baseline
            if paired_vs_best[m]["ci_low_w"] <= 0.0
        ]
        if not eligible:
            eligible = [best_model]
        # Pick simplest eligible model
        selected_model = min(eligible, key=lambda m: SIMPLICITY_ORDER.index(m))
        selection_reason = (
            f"Selected '{selected_model}': simplest model clearly beating {BASELINE_MODEL_NAME} "
            f"whose pooled OOF MAE is not clearly worse than best model '{best_model}'."
        )

    # Breakdowns for selected model (positional indices on reset DataFrame)
    sel_preds = oof_preds[selected_model]
    abs_err = np.abs(y - sel_preds)
    per_hw = {}
    for hw in sorted(df["hardware"].dropna().unique()):
        idx = np.flatnonzero((df["hardware"] == hw).to_numpy())
        m = compute_pooled_metrics(y[idx], sel_preds[idx])
        m["n_sessions"] = int(len(idx))
        m[f"p{EMPIRICAL_ERROR_PERCENTILE}_abs_err_w"] = float(
            np.percentile(abs_err[idx], EMPIRICAL_ERROR_PERCENTILE)
        )
        per_hw[str(hw)] = m

    per_task = {}
    for task in sorted(df["task"].dropna().unique()):
        idx = np.flatnonzero((df["task"] == task).to_numpy())
        m = compute_pooled_metrics(y[idx], sel_preds[idx])
        m["n_sessions"] = int(len(idx))
        per_task[str(task)] = m

    return {
        "y_true": y,
        "oof_preds": oof_preds,
        "metrics_by_model": metrics_by_model,
        "paired_vs_baseline": paired_vs_baseline,
        "paired_vs_best": paired_vs_best,
        "best_mae_model": best_model,
        "clearly_beats_baseline": clearly_beats_baseline,
        "selected_model": selected_model,
        "selection_reason": selection_reason,
        "unseen_category_events": unseen_events,
        "per_hardware": per_hw,
        "per_task": per_task,
        "abs_errors_selected": abs_err,
    }


def run_stress_tests(df: pd.DataFrame, model_name: str) -> dict[str, Any]:
    """Run Leave-One-Hardware-Out and Leave-One-Factor-Level-Out stress tests."""
    # Reset index and use explicit NumPy masks to prevent positional/label misalignment.
    df = df.reset_index(drop=True)
    X = prepare_feature_frame(df)
    y = df[TARGET_COLUMN].to_numpy(dtype=np.float64)

    # 1. Leave-one-hardware-out
    loho_results = []
    for hw in sorted(df["hardware"].unique()):
        test_mask = (df["hardware"] == hw).to_numpy()
        train_mask = ~test_mask
        est = build_model_pipeline(model_name)
        est.fit(X.iloc[train_mask], y[train_mask])
        preds = est.predict(X.iloc[test_mask])
        m = compute_pooled_metrics(y[test_mask], preds)
        loho_results.append(
            {
                "held_out_hardware": str(hw),
                "n_test_sessions": int(test_mask.sum()),
                "unseen_categories": _find_unseen_categories(X.iloc[train_mask], X.iloc[test_mask]),
                **m,
            }
        )

    # 2. Leave-one-factor-level-out (model_size_level and batch_size)
    lofo_results = []
    for factor in ("model_size_level", "batch_size"):
        for level in sorted(df[factor].dropna().unique(), key=str):
            test_mask = (df[factor].astype(str) == str(level)).to_numpy()
            train_mask = ~test_mask
            if train_mask.sum() < 2 or test_mask.sum() == 0:
                continue
            est = build_model_pipeline(model_name)
            est.fit(X.iloc[train_mask], y[train_mask])
            preds = est.predict(X.iloc[test_mask])
            m = compute_pooled_metrics(y[test_mask], preds) if test_mask.sum() >= 2 else {
                "mae_w": float(np.mean(np.abs(y[test_mask] - preds))),
                "rmse_w": float(np.sqrt(np.mean((y[test_mask] - preds) ** 2))),
                "mape_pct": float(np.mean(np.abs((y[test_mask] - preds) / y[test_mask])) * 100.0),
                "r2": float("nan"),
            }
            lofo_results.append(
                {
                    "factor": factor,
                    "held_out_level": str(level),
                    "n_test_sessions": int(test_mask.sum()),
                    "unseen_categories": _find_unseen_categories(X.iloc[train_mask], X.iloc[test_mask]),
                    **m,
                }
            )

    return {"leave_one_hardware_out": loho_results, "leave_one_factor_level_out": lofo_results}


def save_evaluation_plots(df: pd.DataFrame, loso_res: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    sel = loso_res["selected_model"]
    y_true = loso_res["y_true"]
    y_pred = loso_res["oof_preds"][sel]
    residuals = y_true - y_pred

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    for hw in sorted(df["hardware"].unique()):
        mask = (df["hardware"] == hw).to_numpy()
        axes[0].scatter(y_true[mask], y_pred[mask], label=hw)
    lims = [min(y_true.min(), y_pred.min()) * 0.9, max(y_true.max(), y_pred.max()) * 1.05]
    axes[0].plot(lims, lims, "k--", linewidth=1)
    axes[0].set_title(f"LOSO Actual vs Predicted ({sel})")
    axes[0].set_xlabel("Actual Mean GPU Power (W)")
    axes[0].set_ylabel("Predicted Mean GPU Power (W)")
    axes[0].legend()

    for hw in sorted(df["hardware"].unique()):
        mask = (df["hardware"] == hw).to_numpy()
        axes[1].scatter(y_pred[mask], residuals[mask], label=hw)
    axes[1].axhline(0.0, color="k", linestyle="--", linewidth=1)
    axes[1].set_title(f"LOSO Residuals ({sel})")
    axes[1].set_xlabel("Predicted Mean GPU Power (W)")
    axes[1].set_ylabel("Residual (Actual - Predicted, W)")
    axes[1].legend()

    fig.tight_layout()
    fig.savefig(out_dir / "loso_actual_vs_pred_and_residuals.png", dpi=150)
    plt.close(fig)
