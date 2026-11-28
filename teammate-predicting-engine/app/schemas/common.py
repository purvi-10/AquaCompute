"""Common response, health, and error Pydantic v2 schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ErrorDetail(BaseModel):
    code: str = Field(..., description="Machine-readable AquaCompute error code.")
    message: str = Field(..., description="Human-readable error description.")
    details: dict[str, Any] = Field(default_factory=dict, description="Structured error context.")
    request_id: str = Field(..., description="Correlation request ID.")


class ErrorResponse(BaseModel):
    error: ErrorDetail


class ModulesStatus(BaseModel):
    model: Literal["ready", "unavailable", "mock"]
    water: Literal["ready", "unavailable", "mock"]
    aware: Literal["ready", "unavailable", "mock"]
    router: Literal["ready", "unavailable", "mock"]


class HealthResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "ok",
                "contract_version": "1.0",
                "modules": {
                    "model": "ready",
                    "water": "ready",
                    "aware": "ready",
                    "router": "mock",
                },
                "request_id": "11111111-2222-3333-4444-555555555555",
            }
        }
    )

    status: Literal["ok", "degraded"]
    contract_version: str
    modules: ModulesStatus
    request_id: str
