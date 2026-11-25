"""Router adapter route."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from app.dependencies import get_router_client
from app.schemas.router import RouterRouteRequest, RouterRouteResponse
from app.services.router_client import RouterClient

router = APIRouter(prefix="/router", tags=["router"])


@router.post("/route", response_model=RouterRouteResponse)
def route_workload(
    body: RouterRouteRequest,
    request: Request,
    router_client: RouterClient = Depends(get_router_client),
) -> RouterRouteResponse:
    res = router_client.route(body.payload)
    return RouterRouteResponse(**res, request_id=request.state.request_id)
