"""Strict workload domain validation against model metadata supported_domain.

Validation order:
1. Missing required feature -> MISSING_REQUIRED_FEATURE
2. Unsupported category -> UNSUPPORTED_CATEGORY
3. Unsupported (hardware, task) combination -> UNSUPPORTED_COMBINATION
4. Numeric outside observed [min, max] for that (hardware, task) pair -> OUT_OF_SUPPORTED_RANGE
5. Inside [min, max] but not an observed tested value -> supported_with_warnings

Never performs imputation, defaults, clipping, nearest-value substitution,
extrapolation, or fallback predictions.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from app.errors import ValidationDomainError


@dataclass(frozen=True)
class ValidatedWorkload:
    """Validated workload feature dictionary and input support check."""

    features: dict[str, Any]
    support_status: str  # "supported" | "supported_with_warnings"
    warnings: list[str]


def _is_missing(val: Any) -> bool:
    return val is None or (isinstance(val, str) and val.strip() == "")


def validate_workload_input(
    workload: dict[str, Any],
    supported_domain: dict[str, Any],
    feature_columns: list[str],
) -> ValidatedWorkload:
    """Validate a raw workload dict strictly against supported_domain."""
    if not isinstance(workload, dict):
        raise ValidationDomainError(
            "VALIDATION_ERROR",
            "Workload payload must be a JSON object.",
            {"received_type": type(workload).__name__},
        )

    # 1. Required base keys
    for base_field in ("hardware", "task"):
        if base_field not in workload or _is_missing(workload.get(base_field)):
            raise ValidationDomainError(
                "MISSING_REQUIRED_FEATURE",
                f"Missing required workload feature '{base_field}'.",
                {"missing_field": base_field},
            )

    hardware = str(workload["hardware"])
    task = str(workload["task"])

    # 2. Check hardware & task categories first
    allowed_hw = supported_domain.get("hardware", [])
    tasks_map = supported_domain.get("tasks", {})

    if hardware not in allowed_hw:
        raise ValidationDomainError(
            "UNSUPPORTED_CATEGORY",
            f"Unsupported hardware '{hardware}'. Supported hardware: {allowed_hw}.",
            {"field": "hardware", "value": hardware, "allowed_values": allowed_hw},
        )

    if task not in tasks_map:
        raise ValidationDomainError(
            "UNSUPPORTED_CATEGORY",
            f"Unsupported task '{task}'. Supported tasks: {sorted(tasks_map.keys())}.",
            {"field": "task", "value": task, "allowed_values": sorted(tasks_map.keys())},
        )

    task_spec = tasks_map[task]
    required_fields = task_spec.get("required_fields", ["hardware", "task"])

    # 1b. Missing required task-specific features
    for req in required_fields:
        if req not in workload or _is_missing(workload.get(req)):
            raise ValidationDomainError(
                "MISSING_REQUIRED_FEATURE",
                f"Missing required feature '{req}' for task '{task}'.",
                {"task": task, "missing_field": req, "required_fields": required_fields},
            )

    # 3. Check (hardware, task) combination
    combos = {
        (c["hardware"], c["task"]) for c in supported_domain.get("supported_combinations", [])
    }
    per_hw = task_spec.get("per_hardware", {})
    if (hardware, task) not in combos or hardware not in per_hw:
        raise ValidationDomainError(
            "UNSUPPORTED_COMBINATION",
            f"Unsupported (hardware, task) combination: ({hardware}, {task}).",
            {
                "hardware": hardware,
                "task": task,
                "supported_combinations": supported_domain.get("supported_combinations", []),
            },
        )

    pair_spec = per_hw[hardware]
    pair_allowed_cats = pair_spec.get("allowed_values", {})
    task_allowed_cats = task_spec.get("allowed_values", {})

    # 2b. Check task categorical features against observed categories
    for cat_field, global_cats in task_allowed_cats.items():
        if cat_field in workload and not _is_missing(workload[cat_field]):
            val_str = str(workload[cat_field])
            if val_str not in global_cats:
                raise ValidationDomainError(
                    "UNSUPPORTED_CATEGORY",
                    f"Unsupported category '{val_str}' for '{cat_field}' in task '{task}'.",
                    {"field": cat_field, "value": val_str, "allowed_values": global_cats},
                )
            pair_cats = pair_allowed_cats.get(cat_field, global_cats)
            if val_str not in pair_cats:
                raise ValidationDomainError(
                    "UNSUPPORTED_COMBINATION",
                    f"Category '{val_str}' for '{cat_field}' was not observed for ({hardware}, {task}).",
                    {
                        "field": cat_field,
                        "value": val_str,
                        "hardware": hardware,
                        "task": task,
                        "allowed_values": pair_cats,
                    },
                )

    # 4. Check numeric fields for that (hardware, task) pair
    pair_num_ranges = pair_spec.get("numeric_ranges", {})
    warnings: list[str] = []

    cleaned: dict[str, Any] = {col: None for col in feature_columns}
    cleaned["hardware"] = hardware
    cleaned["task"] = task
    for cat_field in task_allowed_cats:
        if cat_field in cleaned and not _is_missing(workload.get(cat_field)):
            cleaned[cat_field] = str(workload[cat_field])

    for num_field, range_spec in pair_num_ranges.items():
        raw_val = workload.get(num_field)
        if isinstance(raw_val, bool) or not isinstance(raw_val, (int, float)):
            raise ValidationDomainError(
                "VALIDATION_ERROR",
                f"Numeric feature '{num_field}' must be a number, got {type(raw_val).__name__}.",
                {"field": num_field, "value": raw_val},
            )
        num_val = float(raw_val)
        if not math.isfinite(num_val):
            raise ValidationDomainError(
                "VALIDATION_ERROR",
                f"Numeric feature '{num_field}' must be finite.",
                {"field": num_field, "value": raw_val},
            )
        vmin = float(range_spec["min"])
        vmax = float(range_spec["max"])
        if num_val < vmin or num_val > vmax:
            raise ValidationDomainError(
                "OUT_OF_SUPPORTED_RANGE",
                f"'{num_field}'={raw_val} is outside observed range [{vmin}, {vmax}] for ({hardware}, {task}).",
                {
                    "field": num_field,
                    "value": raw_val,
                    "hardware": hardware,
                    "task": task,
                    "min": vmin,
                    "max": vmax,
                    "tested_values": range_spec.get("tested_values", []),
                },
            )

        tested = [float(x) for x in range_spec.get("tested_values", [])]
        if tested and not any(math.isclose(num_val, tv, rel_tol=0.0, abs_tol=1e-9) for tv in tested):
            warnings.append(
                f"'{num_field}'={raw_val} is within observed range [{vmin}, {vmax}] for ({hardware}, {task}) "
                f"but was not directly tested (tested: {range_spec.get('tested_values', [])}); "
                "interpolated prediction carries additional uncertainty."
            )
        cleaned[num_field] = num_val

    support_status = "supported_with_warnings" if warnings else "supported"
    return ValidatedWorkload(features=cleaned, support_status=support_status, warnings=warnings)
