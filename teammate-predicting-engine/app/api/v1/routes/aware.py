"""AWARE lookup and water-scarcity characterization routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from app.dependencies import get_aware_service
from app.schemas.aware import (
    AwareCharacterizeRequest,
    AwareCharacterizeResponse,
    AwareLocationRequest,
    AwareLookupResponse,
)
from app.services.aware_service import AwareService

router = APIRouter(prefix="/aware", tags=["aware"])


@router.post("/lookup", response_model=AwareLookupResponse)
def aware_lookup(
    body: AwareLocationRequest,
    request: Request,
    aware_svc: AwareService = Depends(get_aware_service),
) -> AwareLookupResponse:
    res = aware_svc.lookup(
        latitude=body.latitude,
        longitude=body.longitude,
        month=body.month,
        resolution=body.resolution,
        country=body.country,
        region=body.region,
    )
    return AwareLookupResponse(**res, request_id=request.state.request_id)


@router.post("/characterize", response_model=AwareCharacterizeResponse)
def aware_characterize(
    body: AwareCharacterizeRequest,
    request: Request,
    aware_svc: AwareService = Depends(get_aware_service),
) -> AwareCharacterizeResponse:
    res = aware_svc.characterize(
        water_consumed_litres=body.water_consumed_litres,
        water_basis=body.water_basis,
        location=body.location.model_dump(),
    )
    return AwareCharacterizeResponse(**res, request_id=request.state.request_id)
