"""Pydantic v2 schemas for AWARE lookup and scarcity characterization endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AwareLocationRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "latitude": 20.296,
                "longitude": 85.825,
                "resolution": "basin",
            }
        }
    )

    latitude: float
    longitude: float
    month: int | None = Field(default=None, description="Optional month 1..12; annual if omitted.")
    resolution: str = Field(default="basin", description="'basin' (default) or 'subnational_fallback'.")
    country: str | None = Field(default=None, description="Only for subnational_fallback.")
    region: str | None = Field(default=None, description="Only for subnational_fallback.")


class AwareCFBlock(BaseModel):
    value: float
    unit: str
    period: str
    sector: str


class AwareLocationMeta(BaseModel):
    input_crs: str
    layer_crs: str | None = None
    is_demonstration_point: bool


class AwareLookupResponse(BaseModel):
    status: Literal["matched", "unavailable"]
    resolution: str
    basin_id: int | None = None
    cf: AwareCFBlock | None = None
    location: AwareLocationMeta
    reason: str | None = None
    warnings: list[str]
    request_id: str


class AwareCharacterizeRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "water_consumed_litres": 26.0,
                "water_basis": "illustrative_demo",
                "location": {
                    "latitude": 20.296,
                    "longitude": 85.825,
                    "resolution": "basin",
                },
            }
        }
    )

    water_consumed_litres: float
    water_basis: str = Field(
        ...,
        description="Must be 'confirmed_consumption' or 'illustrative_demo'.",
    )
    location: AwareLocationRequest


class ScarcityFootprintBlock(BaseModel):
    value_m3_world_eq: float
    formula: str


class AwareCharacterizeResponse(BaseModel):
    status: str
    scarcity_footprint: ScarcityFootprintBlock | None = None
    cf: AwareCFBlock | None = None
    resolution: str
    basin_id: int | None = None
    location: AwareLocationMeta
    reason: str | None = None
    warnings: list[str]
    request_id: str
