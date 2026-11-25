"""Pydantic v2 schemas for water accounting endpoints."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ScenarioSourceBlock(BaseModel):
    wue_source: str | None = None
    pue_source: str | None = None
    wcf_source: str | None = None


class WaterScenarioItem(BaseModel):
    scenario_id: str
    location: str | None = None
    country: str | None = None
    data_status: str | None = None
    geographic_scope: str | None = None
    reporting_period: str | None = None
    boundary: str | None = None
    source: ScenarioSourceBlock
    wue_metric_type: str | None = None
    wue_l_per_kwh: float | None = None
    pue: float | None = None
    grid_wcf_l_per_kwh: float | None = None


class WaterScenariosResponse(BaseModel):
    scenarios: list[WaterScenarioItem]
    request_id: str


class WaterAccountRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "scenario_id": "SC004",
                "it_energy_kwh": 10.0,
                "it_energy_boundary": "illustrative_demo",
            }
        }
    )

    scenario_id: str
    it_energy_kwh: float = Field(..., description="Separately supplied IT equipment energy in kWh (> 0).")
    it_energy_boundary: str = Field(
        ...,
        description="Must be 'full_it_equipment' or 'illustrative_demo'. GPU-component energy is rejected.",
    )


class WaterInputsBlock(BaseModel):
    it_energy_kwh: float
    it_energy_boundary: str
    derived_from_gpu_prediction: bool = False


class WaterScenarioMeta(BaseModel):
    scenario_id: str
    location: str | None = None
    country: str | None = None
    data_status: str | None = None
    geographic_scope: str | None = None
    reporting_period: str | None = None
    boundary: str | None = None
    source: ScenarioSourceBlock


class FacilityEnergyMetric(BaseModel):
    status: str
    value_kwh: float | None = None
    formula: str
    reason: str | None = None


class WaterMetric(BaseModel):
    status: str
    value_litres: float | None = None
    formula: str
    reason: str | None = None


class WaterAccountResponse(BaseModel):
    inputs: WaterInputsBlock
    scenario: WaterScenarioMeta
    facility_energy: FacilityEnergyMetric
    site_water: WaterMetric
    indirect_water: WaterMetric
    total_water: WaterMetric
    site_withdrawal: WaterMetric | None = None
    warnings: list[str]
    request_id: str
