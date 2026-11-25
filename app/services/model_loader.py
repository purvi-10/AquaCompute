"""Model artefact loader with SHA-256 checksum and library-version verification.

Strictly runtime-only: never imports from ``ml/``.
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn

logger = logging.getLogger("aquacompute.model_loader")


@dataclass
class LoadedModelBundle:
    """Loaded model pipeline, verified metadata, and availability status."""

    available: bool
    pipeline: Any | None
    metadata: dict[str, Any] | None
    error_reason: str | None = None


def _major_minor(ver: str) -> tuple[str, str]:
    parts = ver.split(".")
    return (parts[0], parts[1] if len(parts) > 1 else "0")


def load_model_bundle(
    model_path: Path,
    metadata_path: Path,
    strict_library_check: bool = True,
) -> LoadedModelBundle:
    """Load model joblib and metadata JSON once at startup with integrity checks."""
    if not metadata_path.is_file():
        reason = f"Metadata file not found: {metadata_path}"
        logger.warning("Model unavailable: %s", reason)
        return LoadedModelBundle(available=False, pipeline=None, metadata=None, error_reason=reason)

    if not model_path.is_file():
        reason = f"Model artefact not found: {model_path}"
        logger.warning("Model unavailable: %s", reason)
        return LoadedModelBundle(available=False, pipeline=None, metadata=None, error_reason=reason)

    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except Exception as exc:
        reason = f"Failed to parse model metadata JSON: {exc}"
        logger.error("Model unavailable: %s", reason)
        return LoadedModelBundle(available=False, pipeline=None, metadata=None, error_reason=reason)

    expected_sha = metadata.get("model_sha256")
    if not expected_sha:
        reason = "Model metadata missing 'model_sha256' checksum."
        logger.error("Model unavailable: %s", reason)
        return LoadedModelBundle(available=False, pipeline=None, metadata=metadata, error_reason=reason)

    actual_sha = hashlib.sha256(model_path.read_bytes()).hexdigest()
    if actual_sha != expected_sha:
        reason = f"Model SHA-256 checksum mismatch (expected {expected_sha}, got {actual_sha})."
        logger.error("Model unavailable: %s", reason)
        return LoadedModelBundle(available=False, pipeline=None, metadata=metadata, error_reason=reason)

    lib_meta = metadata.get("library_versions", {})
    runtime_libs = {
        "scikit_learn": sklearn.__version__,
        "joblib": joblib.__version__,
        "pandas": pd.__version__,
        "numpy": np.__version__,
    }
    if strict_library_check:
        for lib_key, runtime_ver in runtime_libs.items():
            saved_ver = lib_meta.get(lib_key)
            if saved_ver and _major_minor(str(saved_ver)) != _major_minor(str(runtime_ver)):
                reason = (
                    f"Library major.minor mismatch for {lib_key}: "
                    f"model trained on {saved_ver}, runtime has {runtime_ver}."
                )
                logger.error("Model unavailable: %s", reason)
                return LoadedModelBundle(
                    available=False, pipeline=None, metadata=metadata, error_reason=reason
                )

    try:
        pipeline = joblib.load(model_path)
    except Exception as exc:
        reason = f"Failed to load joblib model artefact: {exc}"
        logger.error("Model unavailable: %s", reason)
        return LoadedModelBundle(available=False, pipeline=None, metadata=metadata, error_reason=reason)

    logger.info(
        "Loaded model '%s' v%s (sha256=%s...)",
        metadata.get("model_id"),
        metadata.get("version"),
        actual_sha[:12],
    )
    return LoadedModelBundle(available=True, pipeline=pipeline, metadata=metadata, error_reason=None)
