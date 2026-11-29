"""Service-to-service authentication for AquaCompute Prediction Engine."""

from __future__ import annotations

import hmac
import os
from fastapi import Header, Request

from app.errors import AquaComputeError


def verify_internal_token(
    request: Request,
    x_internal_token: str | None = Header(default=None, alias="X-Internal-Token"),
) -> str:
    """Validate internal service-to-service authentication token.

    Security guarantees:
    - Uses constant-time comparison (hmac.compare_digest) to prevent timing side-channel attacks.
    - Fails securely if the secret is missing in a production environment.
    - Rejects missing, empty, or invalid tokens with HTTP 401 Unauthorized.
    """
    expected_token = (
        os.getenv("AQUACOMPUTE_INTERNAL_TOKEN")
        or os.getenv("INTERNAL_SERVICE_KEY")
        or ""
    ).strip()

    is_production = (
        os.getenv("AQUACOMPUTE_ENV", "").lower() in ("prod", "production")
        or os.getenv("ENV", "").lower() in ("prod", "production")
        or os.getenv("ENVIRONMENT", "").lower() in ("prod", "production")
    )

    # Fail securely if the secret is missing in production
    if not expected_token:
        if is_production:
            raise AquaComputeError(
                500,
                "SECURITY_CONFIG_ERROR",
                "Internal service authentication secret is missing in production environment.",
            )
        raise AquaComputeError(
            401,
            "UNAUTHORIZED",
            "Internal service token is not configured on server.",
        )

    if not x_internal_token or not x_internal_token.strip():
        raise AquaComputeError(
            401,
            "UNAUTHORIZED",
            "Missing X-Internal-Token header.",
        )

    # Constant-time comparison to prevent timing attacks
    if not hmac.compare_digest(x_internal_token.strip().encode("utf-8"), expected_token.encode("utf-8")):
        raise AquaComputeError(
            401,
            "UNAUTHORIZED",
            "Invalid X-Internal-Token.",
        )

    return x_internal_token
