"""API v1 router aggregator."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.v1.routes import analysis, aware, health, model, router, water
from app.auth import verify_internal_token

api_v1_router = APIRouter(prefix="/api/v1")

# Health check remains accessible without authentication for liveness/readiness probes
api_v1_router.include_router(health.router)

# Sensitive compute, prediction, energy, water, and analysis routes require service-to-service authentication
api_v1_router.include_router(model.router, dependencies=[Depends(verify_internal_token)])
api_v1_router.include_router(water.router, dependencies=[Depends(verify_internal_token)])
api_v1_router.include_router(aware.router, dependencies=[Depends(verify_internal_token)])
api_v1_router.include_router(router.router, dependencies=[Depends(verify_internal_token)])
api_v1_router.include_router(analysis.router, dependencies=[Depends(verify_internal_token)])
