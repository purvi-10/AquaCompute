"""Pydantic v2 schemas for ML model metadata, GPU power prediction, and GPU energy."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ModelInfoResponse(BaseModel):
    model_id: str
    version: str
    trained_on: str
    region_note: str
    boundary: str
    limitations: list[str]
    request_id: str


class ModelOptionsResponse(BaseModel):
    hardware: list[str]
    supported_combinations: list[dict[str, str]]
    tasks: dict[str, Any]
    request_id: str


class PredictGpuPowerRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "workload": {
                    "hardware": "H100",
                    "task": "image_generation",
                    "model_size_level": "128",
                    "batch_size": 128,
                    "image_size": 32,
                }
            }
        }
    )

    workload: dict[str, Any] = Field(..., description="Pre-execution workload configuration object.")


class GpuPowerPredictionBlock(BaseModel):
    mean_gpu_power_w: float = Field(..., description="Predicted 8-GPU board mean power in Watts.")
    boundary: str
    gpu_count: int = Field(8, description="Number of GPUs in the node.")


class EmpiricalValidationErrorPower(BaseModel):
    basis: str
    n_sessions: int
    statistic: str
    scope: str
    lower_w: float
    upper_w: float
    display_text: str
    caveat: str


class InputCheckBlock(BaseModel):
    support_status: Literal["supported", "supported_with_warnings"]
    warnings: list[str]


class ModelSummaryBlock(BaseModel):
    model_id: str
    version: str
    trained_on: str
    region_note: str


class PredictGpuPowerResponse(BaseModel):
    prediction: GpuPowerPredictionBlock
    empirical_validation_error: EmpiricalValidationErrorPower
    input_check: InputCheckBlock
    model: ModelSummaryBlock
    mock: bool = False
    request_id: str


class EstimateGpuEnergyRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "workload": {
                    "hardware": "B200",
                    "task": "llm_text_generation",
                    "model_size_level": "8B",
                    "batch_size": 16,
                    "sequence_length": 2048,
                    "zero_stage": "z3",
                },
                "duration_seconds": 900,
            }
        }
    )

    workload: dict[str, Any]
    duration_seconds: float = Field(..., description="Run duration in seconds (> 0).")


class EmpiricalValidationErrorEnergy(BaseModel):
    lower_kwh: float
    upper_kwh: float
    caveat: str


class GpuEnergyBlock(BaseModel):
    value_kwh: float
    formula: str
    boundary: str
    is_complete_it_energy: bool = False
    empirical_validation_error: EmpiricalValidationErrorEnergy


class PowerSubBlock(BaseModel):
    prediction: GpuPowerPredictionBlock
    empirical_validation_error: EmpiricalValidationErrorPower
    input_check: InputCheckBlock
    model: ModelSummaryBlock
    mock: bool = False


class EstimateGpuEnergyResponse(BaseModel):
    gpu_energy: GpuEnergyBlock
    power: PowerSubBlock
    input_check: InputCheckBlock
    warnings: list[str]
    request_id: str
