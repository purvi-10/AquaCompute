"""Pydantic v2 schemas for the router adapter endpoint."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class RouterRouteRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "payload": {
                    "job_id": "demo-001",
                    "candidate_regions": ["us-east", "odisha-demo"],
                }
            }
        }
    )

    payload: dict[str, Any]


class RouterRouteResponse(BaseModel):
    status: str
    mock: bool
    result: dict[str, Any]
    warnings: list[str]
    request_id: str
