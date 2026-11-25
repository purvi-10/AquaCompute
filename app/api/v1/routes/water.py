"""Water accounting routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from app.dependencies import get_water_service
from app.schemas.water import (
    WaterAccountRequest,
    WaterAccountResponse,
    WaterScenariosResponse,
)
from app.services.water_service import WaterService

router = APIRouter(prefix="/water", tags=["water"])


@router.get("/scenarios", response_model=WaterScenariosResponse)
def list_water_scenarios(
    request: Request,
    water_svc: WaterService = Depends(get_water_service),
) -> WaterScenariosResponse:
    scenarios = water_svc.list_scenarios()
    return WaterScenariosResponse(scenarios=scenarios, request_id=request.state.request_id)


@router.post("/account", response_model=WaterAccountResponse)
def account_water(
    body: WaterAccountRequest,
    request: Request,
    water_svc: WaterService = Depends(get_water_service),
) -> WaterAccountResponse:
    res = water_svc.account_water(
        scenario_id=body.scenario_id,
        it_energy_kwh=body.it_energy_kwh,
        it_energy_boundary=body.it_energy_boundary,
    )
    return WaterAccountResponse(**res, request_id=request.state.request_id)
