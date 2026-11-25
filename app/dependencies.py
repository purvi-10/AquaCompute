"""FastAPI dependency providers reading initialized services from app.state."""

from __future__ import annotations

from fastapi import Request

from app.services.aware_service import AwareService
from app.services.energy_service import EnergyService
from app.services.prediction_service import PredictionService
from app.services.router_client import RouterClient
from app.services.water_service import WaterService


def get_prediction_service(request: Request) -> PredictionService:
    return request.app.state.prediction_service


def get_energy_service(request: Request) -> EnergyService:
    return request.app.state.energy_service


def get_water_service(request: Request) -> WaterService:
    return request.app.state.water_service


def get_aware_service(request: Request) -> AwareService:
    return request.app.state.aware_service


def get_router_client(request: Request) -> RouterClient:
    return request.app.state.router_client
