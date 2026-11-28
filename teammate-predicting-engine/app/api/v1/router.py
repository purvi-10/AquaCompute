"""API v1 router aggregator."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.routes import analysis, aware, health, model, router, water

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health.router)
api_v1_router.include_router(model.router)
api_v1_router.include_router(water.router)
api_v1_router.include_router(aware.router)
api_v1_router.include_router(router.router)
api_v1_router.include_router(analysis.router)
