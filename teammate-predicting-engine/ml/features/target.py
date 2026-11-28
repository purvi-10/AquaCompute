"""Target calculation: time-weighted mean of summed 8-GPU power per session.

Each ``gpuN_power_W`` column reports board power for one physical GPU (GPU 0..7).
They are summed once per timestamp without adding CPU or host power.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

GPU_POWER_COLUMNS: tuple[str, ...] = tuple(f"gpu{i}_power_W" for i in range(8))


@dataclass(frozen=True)
class TargetComputationResult:
    """Session-level target power and time-weighting diagnostics."""

    mean_gpu_power_w: float
    observed_duration_s: float
    effective_duration_s: float
    integrated_energy_kwh: float
    energy_from_mean_power_kwh: float
    energy_crosscheck_abs_diff_kwh: float
    row_count: int
    valid_interval_count: int
    duplicate_ts_count: int
    gap_count_gt1s: int
    max_gap_s: float
    median_dt_s: float
    missing_gpu_intervals: int
    has_missing_gpu_power: bool


def time_weighted_mean_power(
    timestamps: pd.Series | np.ndarray | list[float | str],
    gpu_power: pd.DataFrame | pd.Series | np.ndarray,
    gap_threshold_s: float = 1.0,
) -> tuple[float, np.ndarray, TargetComputationResult]:
    """Compute time-weighted mean GPU power (W) using hold-forward intervals.

    Rules:
    - Sum the eight ``gpuN_power_W`` columns per row (never treating NaN as zero).
    - If a row has any missing/non-finite GPU power, that interval receives weight 0
      and is excluded and flagged.
    - Weight for row ``i < n - 1`` is ``t[i+1] - t[i]``; duplicate timestamps (dt == 0)
      receive weight 0.
    - Weight for the last row ``n - 1`` is the median of positive intervals ``dt > 0``.
    - Integrated energy = ``sum(P_i * w_i) / 3_600_000`` kWh.
    """
    if isinstance(timestamps, pd.Series):
        ts_series = timestamps
    else:
        ts_series = pd.Series(timestamps)

    if len(ts_series) < 2:
        raise ValueError("At least 2 samples are required to compute time-weighted power.")

    if pd.api.types.is_numeric_dtype(ts_series):
        t_sec = ts_series.to_numpy(dtype=np.float64)
    else:
        parsed = pd.to_datetime(ts_series, errors="raise")
        t_sec = (parsed - parsed.iloc[0]).dt.total_seconds().to_numpy(dtype=np.float64)

    if not np.all(np.isfinite(t_sec)):
        raise ValueError("Timestamps contain non-finite values.")

    if isinstance(gpu_power, pd.DataFrame):
        missing_cols = [c for c in GPU_POWER_COLUMNS if c not in gpu_power.columns]
        if missing_cols:
            raise ValueError(f"Missing GPU power columns: {missing_cols}")
        power_arr = gpu_power[list(GPU_POWER_COLUMNS)].to_numpy(dtype=np.float64)
        row_valid = np.all(np.isfinite(power_arr), axis=1)
        summed_power = np.where(row_valid, np.sum(power_arr, axis=1), np.nan)
    else:
        summed_power = np.asarray(gpu_power, dtype=np.float64)
        if summed_power.ndim != 1:
            raise ValueError("1D summed power array expected when not passing DataFrame.")
        row_valid = np.isfinite(summed_power)

    if len(summed_power) != len(t_sec):
        raise ValueError("Timestamps and GPU power lengths do not match.")

    diffs = np.diff(t_sec)
    if np.any(diffs < 0):
        raise ValueError("Timestamps must be non-decreasing.")

    duplicate_ts_count = int(np.sum(diffs == 0.0))
    positive_diffs = diffs[diffs > 0.0]
    if len(positive_diffs) == 0:
        raise ValueError("All timestamps are identical; cannot determine sampling interval.")

    median_dt_s = float(np.median(positive_diffs))
    max_gap_s = float(np.max(diffs))
    gap_count_gt1s = int(np.sum(diffs > gap_threshold_s))
    observed_duration_s = float(t_sec[-1] - t_sec[0])

    raw_weights = np.empty(len(t_sec), dtype=np.float64)
    raw_weights[:-1] = diffs
    raw_weights[-1] = median_dt_s

    # Exclude intervals where GPU power is missing (never replace null with 0)
    missing_mask = ~row_valid
    missing_gpu_intervals = int(np.sum(missing_mask))
    has_missing_gpu_power = missing_gpu_intervals > 0

    weights = np.where(row_valid, raw_weights, 0.0)
    total_weight = float(np.sum(weights))
    if total_weight <= 0.0:
        raise ValueError("Total valid time weight is zero.")

    valid_power = np.where(row_valid, summed_power, 0.0)
    weighted_sum = float(np.sum(valid_power * weights))
    mean_gpu_power_w = weighted_sum / total_weight

    integrated_energy_kwh = weighted_sum / 3_600_000.0
    energy_from_mean_power_kwh = (mean_gpu_power_w * observed_duration_s) / 3_600_000.0
    crosscheck_abs_diff = abs(integrated_energy_kwh - energy_from_mean_power_kwh)

    result = TargetComputationResult(
        mean_gpu_power_w=mean_gpu_power_w,
        observed_duration_s=observed_duration_s,
        effective_duration_s=total_weight,
        integrated_energy_kwh=integrated_energy_kwh,
        energy_from_mean_power_kwh=energy_from_mean_power_kwh,
        energy_crosscheck_abs_diff_kwh=crosscheck_abs_diff,
        row_count=len(t_sec),
        valid_interval_count=int(np.sum(weights > 0.0)),
        duplicate_ts_count=duplicate_ts_count,
        gap_count_gt1s=gap_count_gt1s,
        max_gap_s=max_gap_s,
        median_dt_s=median_dt_s,
        missing_gpu_intervals=missing_gpu_intervals,
        has_missing_gpu_power=has_missing_gpu_power,
    )
    return mean_gpu_power_w, weights, result
