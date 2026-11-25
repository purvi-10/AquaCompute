"""Typed domain exceptions and FastAPI error mapping for AquaCompute."""

from __future__ import annotations

from typing import Any


class AquaComputeError(Exception):
    """Base application error carrying HTTP status, error code, and details."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}


class ValidationDomainError(AquaComputeError):
    """422 domain validation error."""

    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(422, code, message, details)


class UnknownScenarioError(AquaComputeError):
    """404 unknown infrastructure water scenario."""

    def __init__(self, scenario_id: str) -> None:
        super().__init__(
            404,
            "UNKNOWN_SCENARIO",
            f"Unknown water accounting scenario '{scenario_id}'.",
            {"scenario_id": scenario_id},
        )


class ModuleUnavailableError(AquaComputeError):
    """503 required module is unavailable."""

    def __init__(self, module_name: str, reason: str) -> None:
        super().__init__(
            503,
            "MODULE_UNAVAILABLE",
            f"Module '{module_name}' is unavailable: {reason}",
            {"module": module_name, "reason": reason},
        )


class RouterBadResponseError(AquaComputeError):
    """502 router returned an invalid response."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(502, "ROUTER_BAD_RESPONSE", message, details)


class RouterTimeoutError(AquaComputeError):
    """504 router request timed out."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(504, "ROUTER_TIMEOUT", message, details)
