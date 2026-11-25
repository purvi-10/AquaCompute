"""Pre-declared evaluation, cross-validation, and model selection configuration.

All rules, seeds, folds, and empirical validation error percentiles are fixed
here BEFORE running model evaluation.
"""

from __future__ import annotations

RANDOM_SEED = 42
N_BOOTSTRAP = 2000
BOOTSTRAP_CI_LEVEL = 0.95
EMPIRICAL_ERROR_PERCENTILE = 90
MIN_SESSIONS_FOR_PER_HARDWARE_BAND = 10
MATERIAL_BAND_DIFF_RATIO = 0.25  # Use per-hardware error band only if spreads differ by >= 25%

DATASET_DOI = "10.6084/m9.figshare.31654879"
DATASET_LICENSE_NOTE = (
    "Workload dataset listed under CC BY-NC-ND 4.0; raw/processed data and model "
    "artefacts are not redistributed or committed to Git."
)

FEATURE_COLUMNS: tuple[str, ...] = (
    "hardware",
    "task",
    "model_size_level",
    "batch_size",
    "image_size",
    "sequence_length",
    "zero_stage",
)

CATEGORICAL_FEATURES: tuple[str, ...] = (
    "hardware",
    "task",
    "model_size_level",
    "zero_stage",
)

NUMERIC_FEATURES: tuple[str, ...] = (
    "batch_size",
    "image_size",
    "sequence_length",
)

TARGET_COLUMN = "mean_gpu_power_w"

# Ordered strictly from simplest to most complex for the pre-declared selection rule.
SIMPLICITY_ORDER: tuple[str, ...] = (
    "global_mean",
    "group_mean",
    "ridge",
    "random_forest",
    "gradient_boosting",
)

BASELINE_MODEL_NAME = "group_mean"
