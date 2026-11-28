"""Pydantic v2 schemas for combined analysis endpoint."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict

from app.schemas.aware import AwareLocationRequest
from app.schemas.water import WaterAccountRequest


class CombinedAnalysisRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "workload": {
                    "hardware": "H100",
                    "task": "image_generation",
                    "model_size_level": "128",
                    "batch_size": 128,
                    "image_size": 32,
                },
                "duration_seconds": 900,
                "water": {
                    "scenario_id": "SC004",
                    "it_energy_kwh": 10.0,
                    "it_energy_boundary": "illustrative_demo",
                },
                "location": {
                    "latitude": 20.296,
                    "longitude": 85.825,
                    "resolution": "basin",
                },
            }
        }
    )

    workload: dict[str, Any] | None = None
    duration_seconds: float | None = None
    water: WaterAccountRequest | None = None
    location: AwareLocationRequest | None = None


class CombinedSection(BaseModel):
    status: str
    result: dict[str, Any] | None = None


class IntegrityBlock(BaseModel):
    gpu_energy_used_in_water_calculation: bool = False
    gpu_energy_is_complete_it_energy: bool = False


class CombinedAnalysisResponse(BaseModel):
    gpu_energy: CombinedSection
    water: CombinedSection
    scarcity: CombinedSection
    integrity: IntegrityBlock
    request_id: str
