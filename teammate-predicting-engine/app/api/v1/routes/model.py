"""Model info, supported options, GPU power prediction, and GPU energy routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from app.dependencies import get_energy_service, get_prediction_service
from app.schemas.workload import (
    EstimateGpuEnergyRequest,
    EstimateGpuEnergyResponse,
    ModelInfoResponse,
    ModelOptionsResponse,
    PredictGpuPowerRequest,
    PredictGpuPowerResponse,
)
from app.services.energy_service import EnergyService
from app.services.prediction_service import PredictionService

router = APIRouter(tags=["model-and-energy"])


@router.get("/model/info", response_model=ModelInfoResponse)
def get_model_info(
    request: Request,
    pred_svc: PredictionService = Depends(get_prediction_service),
) -> ModelInfoResponse:
    data = pred_svc.get_model_info()
    return ModelInfoResponse(**data, request_id=request.state.request_id)


@router.get("/model/options", response_model=ModelOptionsResponse)
def get_model_options(
    request: Request,
    pred_svc: PredictionService = Depends(get_prediction_service),
) -> ModelOptionsResponse:
    data = pred_svc.get_model_options()
    return ModelOptionsResponse(**data, request_id=request.state.request_id)


@router.post("/predict/gpu-power", response_model=PredictGpuPowerResponse)
def predict_gpu_power(
    body: PredictGpuPowerRequest,
    request: Request,
    pred_svc: PredictionService = Depends(get_prediction_service),
) -> PredictGpuPowerResponse:
    data = pred_svc.predict_gpu_power(body.workload)
    return PredictGpuPowerResponse(**data, request_id=request.state.request_id)


@router.post("/estimate/gpu-energy", response_model=EstimateGpuEnergyResponse)
def estimate_gpu_energy(
    body: EstimateGpuEnergyRequest,
    request: Request,
    energy_svc: EnergyService = Depends(get_energy_service),
) -> EstimateGpuEnergyResponse:
    data = energy_svc.estimate_gpu_energy(body.workload, body.duration_seconds)
    return EstimateGpuEnergyResponse(**data, request_id=request.state.request_id)
