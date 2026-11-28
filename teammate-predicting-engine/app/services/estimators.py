"""Inference-capable baseline estimators (kept free of training/ml imports)."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin


class GroupMeanRegressor(BaseEstimator, RegressorMixin):
    """Predict group mean by (hardware, task), falling back to global training mean."""

    def __init__(self, group_cols: tuple[str, str] = ("hardware", "task")) -> None:
        self.group_cols = group_cols

    def fit(self, X: pd.DataFrame, y: pd.Series | np.ndarray) -> "GroupMeanRegressor":
        y_arr = np.asarray(y, dtype=np.float64)
        self.global_mean_ = float(np.mean(y_arr))
        df_tmp = X[list(self.group_cols)].copy()
        df_tmp["_target"] = y_arr
        grouped = df_tmp.groupby(list(self.group_cols), dropna=False)["_target"].mean()
        self.group_means_: dict[tuple, float] = {
            tuple(idx) if isinstance(idx, tuple) else (idx,): float(val)
            for idx, val in grouped.items()
        }
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        preds = []
        cols = list(self.group_cols)
        for _, row in X[cols].iterrows():
            key = tuple(row[c] for c in cols)
            preds.append(self.group_means_.get(key, self.global_mean_))
        return np.asarray(preds, dtype=np.float64)
