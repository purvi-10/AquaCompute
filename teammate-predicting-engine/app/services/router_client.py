"""Router adapter interface, mock adapter, and real-adapter connecting to Kaushik's router."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
import sys
from typing import Any

from app.errors import ModuleUnavailableError


class RouterClient(ABC):
    """Abstract interface between AquaCompute backend and the teammate router engine."""

    mode: str = "unknown"

    @abstractmethod
    def route(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Execute or mock workload routing for an opaque JSON payload."""


class MockRouterClient(RouterClient):
    """Mock adapter echoing opaque payload until docs/router_interface.md is finalized."""

    mode = "mock"

    def route(self, payload: dict[str, Any]) -> dict[str, Any]:
        return {
            "status": "mock",
            "mock": True,
            "result": {"echo": payload},
            "warnings": ["Mock adapter. No routing was performed."],
        }


class RealRouterClient(RouterClient):
    """Real router adapter integrated with the AquaCompute heuristic router."""

    mode = "real"

    def route(self, payload: dict[str, Any]) -> dict[str, Any]:
        prompt = (
            payload.get("prompt")
            or payload.get("text")
            or payload.get("query")
            or payload.get("job_id")
            or "workload analysis"
        )
        try:
            backend_path = Path(__file__).resolve().parent.parent.parent.parent / "aquacompute" / "backend"
            if str(backend_path) not in sys.path:
                sys.path.insert(0, str(backend_path))
            from router import route as run_route

            routing_result = run_route(str(prompt))
            return {
                "status": "success",
                "mock": False,
                "result": routing_result,
                "warnings": [],
            }
        except Exception as exc:
            return {
                "status": "error",
                "mock": False,
                "result": {"error": str(exc)},
                "warnings": [f"Router execution error: {exc}"],
            }


def build_router_client(mode: str) -> RouterClient:
    normalized = (mode or "mock").strip().lower()
    if normalized == "mock":
        return MockRouterClient()
    if normalized == "real":
        return RealRouterClient()
    raise ValueError(f"Unsupported AQUACOMPUTE_ROUTER_MODE '{mode}'. Expected 'mock' or 'real'.")
