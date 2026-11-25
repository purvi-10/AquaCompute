"""Router adapter interface, mock adapter, and real-adapter stub."""

from __future__ import annotations

from abc import ABC, abstractmethod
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
    """Placeholder stub for the teammate router integration."""

    mode = "real"

    def route(self, payload: dict[str, Any]) -> dict[str, Any]:
        raise ModuleUnavailableError(
            "router",
            "Real router adapter is not configured yet. Provide docs/router_interface.md and implement RealRouterClient.",
        )


def build_router_client(mode: str) -> RouterClient:
    normalized = (mode or "mock").strip().lower()
    if normalized == "mock":
        return MockRouterClient()
    if normalized == "real":
        return RealRouterClient()
    raise ValueError(f"Unsupported AQUACOMPUTE_ROUTER_MODE '{mode}'. Expected 'mock' or 'real'.")
