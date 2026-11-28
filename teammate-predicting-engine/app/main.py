"""FastAPI application entrypoint, lifespan resource loading, middleware, and error handlers."""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_v1_router
from app.config import Settings, get_settings
from app.errors import AquaComputeError
from app.logging_config import configure_logging
from app.services.aware_service import AwareService, load_aware_data
from app.services.energy_service import EnergyService
from app.services.model_loader import load_model_bundle
from app.services.prediction_service import PredictionService
from app.services.router_client import build_router_client
from app.services.water_service import WaterService, load_water_scenarios

logger = logging.getLogger("aquacompute.api")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure the FastAPI application."""
    cfg = settings or get_settings()
    configure_logging(cfg.aquacompute_log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        t0 = time.perf_counter()
        # Only initialize modules not already injected (allows clean test overrides).
        if not hasattr(app.state, "prediction_service"):
            bundle = load_model_bundle(cfg.model_path, cfg.model_metadata_path)
            app.state.prediction_service = PredictionService(bundle)
        if not hasattr(app.state, "energy_service"):
            app.state.energy_service = EnergyService(
                app.state.prediction_service,
                max_duration_seconds=cfg.aquacompute_max_duration_seconds,
            )
        if not hasattr(app.state, "water_service"):
            water_data = load_water_scenarios(cfg.infrastructure_csv_path)
            app.state.water_service = WaterService(water_data)
        if not hasattr(app.state, "aware_service"):
            aware_data = load_aware_data(
                cfg.aware_gpkg_path,
                cfg.aware_native_xlsx_path,
                cfg.aware_subnational_xlsx_path,
            )
            app.state.aware_service = AwareService(aware_data)
        if not hasattr(app.state, "router_client"):
            app.state.router_client = build_router_client(cfg.aquacompute_router_mode)

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        logger.info("AquaCompute backend startup completed in %.1f ms", elapsed_ms)
        yield

    app = FastAPI(
        title="AquaCompute Backend API",
        version=cfg.contract_version,
        description="Global AI data-centre GPU power, GPU energy, water accounting, and AWARE scarcity characterization API.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context_middleware(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = req_id
        t0 = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - t0) * 1000.0
        response.headers["X-Request-ID"] = req_id
        logger.info(
            "method=%s path=%s status=%d duration_ms=%.2f request_id=%s",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
            req_id,
        )
        return response

    def _error_response(status_code: int, code: str, message: str, details: dict, req_id: str) -> JSONResponse:
        return JSONResponse(
            status_code=status_code,
            content={
                "error": {
                    "code": code,
                    "message": message,
                    "details": details,
                    "request_id": req_id,
                }
            },
            headers={"X-Request-ID": req_id},
        )

    @app.exception_handler(AquaComputeError)
    async def handle_domain_error(request: Request, exc: AquaComputeError) -> JSONResponse:
        req_id = getattr(request.state, "request_id", str(uuid.uuid4()))
        return _error_response(exc.status_code, exc.code, exc.message, exc.details, req_id)

    @app.exception_handler(RequestValidationError)
    async def handle_fastapi_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        req_id = getattr(request.state, "request_id", str(uuid.uuid4()))
        safe_errors = [
            {"loc": list(e.get("loc", [])), "msg": str(e.get("msg", "")), "type": str(e.get("type", ""))}
            for e in exc.errors()
        ]
        return _error_response(
            422,
            "VALIDATION_ERROR",
            "Request body or parameter validation failed.",
            {"errors": safe_errors},
            req_id,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        req_id = getattr(request.state, "request_id", str(uuid.uuid4()))
        logger.exception("Unhandled internal error request_id=%s", req_id, exc_info=exc)
        return _error_response(
            500,
            "INTERNAL_ERROR",
            "An unexpected internal error occurred.",
            {},
            req_id,
        )

    app.include_router(api_v1_router)
    return app


app = create_app()
