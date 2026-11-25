"""Application configuration and path resolution for AquaCompute.

All filesystem paths are resolved through this module using environment
variables, ``.env``, and project-relative defaults. Raw data directories are
strictly read-only.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _parse_dotenv_value(dotenv_path: Path, key: str) -> str | None:
    """Read a single key from a .env file without mutating os.environ."""
    if not dotenv_path.is_file():
        return None
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        if k.strip() == key:
            val = v.strip().strip('"').strip("'")
            return val if val else None
    return None


def resolve_data_dir(
    project_root: Path = PROJECT_ROOT,
) -> tuple[Path, Literal["env", "dotenv", "default_dotdata"]]:
    """Resolve AQUACOMPUTE_DATA_DIR in strict priority order:

    1. Real process environment variable ``AQUACOMPUTE_DATA_DIR``
    2. ``.env`` file in ``project_root``
    3. ``<project_root>/.data`` fallback
    """
    env_val = os.environ.get("AQUACOMPUTE_DATA_DIR", "").strip()
    if env_val:
        return Path(env_val).expanduser().resolve(), "env"

    dotenv_val = _parse_dotenv_value(project_root / ".env", "AQUACOMPUTE_DATA_DIR")
    if dotenv_val:
        p = Path(dotenv_val).expanduser()
        if not p.is_absolute():
            p = project_root / p
        return p.resolve(), "dotenv"

    return (project_root / ".data").resolve(), "default_dotdata"


class Settings(BaseSettings):
    """Runtime settings for the AquaCompute backend."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    project_root: Path = PROJECT_ROOT
    aquacompute_data_dir: str | None = Field(default=None, alias="AQUACOMPUTE_DATA_DIR")
    aquacompute_models_dir: str = Field(default="models", alias="AQUACOMPUTE_MODELS_DIR")
    aquacompute_env: str = Field(default="development", alias="AQUACOMPUTE_ENV")
    aquacompute_log_level: str = Field(default="INFO", alias="AQUACOMPUTE_LOG_LEVEL")
    aquacompute_cors_origins: str = Field(
        default="http://localhost:3000,http://localhost:5173",
        alias="AQUACOMPUTE_CORS_ORIGINS",
    )
    aquacompute_max_duration_seconds: int = Field(
        default=86400, alias="AQUACOMPUTE_MAX_DURATION_SECONDS"
    )
    aquacompute_router_mode: str = Field(default="mock", alias="AQUACOMPUTE_ROUTER_MODE")
    aquacompute_validation_percentile: int = Field(
        default=90, alias="AQUACOMPUTE_VALIDATION_PERCENTILE"
    )
    contract_version: str = "0.1"

    @property
    def data_dir_and_source(self) -> tuple[Path, Literal["env", "dotenv", "default_dotdata"]]:
        return resolve_data_dir(self.project_root)

    @property
    def data_dir(self) -> Path:
        path, _ = self.data_dir_and_source
        return path

    @property
    def data_dir_source(self) -> Literal["env", "dotenv", "default_dotdata"]:
        _, source = self.data_dir_and_source
        return source

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def processed_dir(self) -> Path:
        return self.data_dir / "processed"

    @property
    def models_dir(self) -> Path:
        p = Path(self.aquacompute_models_dir)
        return p if p.is_absolute() else (self.project_root / p).resolve()

    @property
    def model_path(self) -> Path:
        return self.models_dir / "gpu_power_model.joblib"

    @property
    def model_metadata_path(self) -> Path:
        return self.models_dir / "gpu_power_model_metadata.json"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.aquacompute_cors_origins.split(",") if o.strip()]

    def find_raw_path(self, candidates: list[str]) -> Path | None:
        """Return the first existing candidate path relative to ``raw_dir``."""
        for rel in candidates:
            candidate = self.raw_dir / rel
            if candidate.exists():
                return candidate
        return None

    @property
    def workload_node_dir(self) -> Path | None:
        return self.find_raw_path(["workload/Node_Dataset", "Node_Dataset"])

    @property
    def workload_single_machine_dir(self) -> Path | None:
        return self.find_raw_path(
            ["workload/Single_Machine_Dataset", "Single_Machine_Dataset"]
        )

    @property
    def workload_zip_path(self) -> Path | None:
        return self.find_raw_path(
            [
                "workload/High-resolution-AI-Data-Center-Training-Workloads-Dataset_FigShare.zip",
                "High-resolution-AI-Data-Center-Training-Workloads-Dataset_FigShare.zip",
            ]
        )

    @property
    def infrastructure_csv_path(self) -> Path | None:
        direct = self.find_raw_path(
            [
                "infrastructure/infrastructure_water_factors.csv",
                "infrastructure_water_factors.csv",
                "infrastructure_water_factors (3).csv",
            ]
        )
        if direct is not None:
            return direct
        if self.raw_dir.is_dir():
            matches = sorted(self.raw_dir.rglob("infrastructure_water_factors*.csv"))
            if matches:
                return matches[0]
        return None

    @property
    def operator_pue_wue_xlsx_path(self) -> Path | None:
        direct = self.find_raw_path(
            [
                "infrastructure/operator_reported_pue_wue_2024_2025.xlsx",
                "Operator_Reported_PUE_WUE_2024_2025.xlsx",
                "operator_reported_pue_wue_2024_2025.xlsx",
            ]
        )
        if direct is not None:
            return direct
        if self.raw_dir.is_dir():
            matches = sorted(self.raw_dir.rglob("*PUE_WUE*.xlsx"))
            if matches:
                return matches[0]
        return None

    @property
    def aware_native_xlsx_path(self) -> Path | None:
        return self.find_raw_path(
            ["aware/AWARE20_Native_CFs.xlsx", "AWARE20_Native_CFs.xlsx"]
        )

    @property
    def aware_subnational_xlsx_path(self) -> Path | None:
        return self.find_raw_path(
            [
                "aware/AWARE20_Subnational_Resolution.xlsx",
                "AWARE20_Subnational_Resolution.xlsx",
            ]
        )

    @property
    def aware_gpkg_path(self) -> Path | None:
        return self.find_raw_path(
            [
                "aware/AWARE20_Native_CFs_geospatial.gpkg",
                "AWARE20_Native_CFs_geospatial.gpkg",
            ]
        )

    @property
    def node_sessions_parquet_path(self) -> Path:
        return self.processed_dir / "node_sessions.parquet"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
