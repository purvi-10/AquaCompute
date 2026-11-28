"""Phase 8 tests: router adapter mock vs real stub behavior."""

from __future__ import annotations

import pytest

from app.errors import ModuleUnavailableError
from app.services.router_client import MockRouterClient, RealRouterClient, build_router_client


def test_router_adapter_modes() -> None:
    mock = build_router_client("mock")
    assert isinstance(mock, MockRouterClient)
    out = mock.route({"job": "x"})
    assert out["status"] == "mock"
    assert out["mock"] is True
    assert out["result"] == {"echo": {"job": "x"}}
    assert any("Mock adapter" in w for w in out["warnings"])

    real = build_router_client("real")
    assert isinstance(real, RealRouterClient)
    with pytest.raises(ModuleUnavailableError) as exc:
        real.route({"job": "x"})
    assert exc.value.code == "MODULE_UNAVAILABLE"

    with pytest.raises(ValueError):
        build_router_client("invalid_mode")
