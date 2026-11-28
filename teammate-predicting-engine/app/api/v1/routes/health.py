"""Health check route."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from app.config import Settings, get_settings
from app.dependencies import (
    get_aware_service,
    get_prediction_service,
    get_router_client,
    get_water_service,
)
from app.schemas.common import HealthResponse, ModulesStatus
from app.services.aware_service import AwareService
from app.services.prediction_service import PredictionService
from app.services.router_client import RouterClient
from app.services.water_service import WaterService

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(
    request: Request,
    settings: Settings = Depends(get_settings),
    pred_svc: PredictionService = Depends(get_prediction_service),
    water_svc: WaterService = Depends(get_water_service),
    aware_svc: AwareService = Depends(get_aware_service),
    router_client: RouterClient = Depends(get_router_client),
) -> HealthResponse:
    model_status = "ready" if pred_svc.is_ready else "unavailable"
    water_status = "ready" if water_svc.is_ready else "unavailable"
    aware_status = "ready" if aware_svc.is_ready else "unavailable"
    router_status = "mock" if getattr(router_client, "mode", "mock") == "mock" else "ready"

    core_ok = all(s == "ready" for s in (model_status, water_status, aware_status))
    return HealthResponse(
        status="ok" if core_ok else "degraded",
        contract_version=settings.contract_version,
        modules=ModulesStatus(
            model=model_status,
            water=water_status,
            aware=aware_status,
            router=router_status,
        ),
        request_id=request.state.request_id,
    )
