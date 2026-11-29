"""Prediction engine HTTP client with internal service-to-service authentication."""

from __future__ import annotations

import os
from typing import Any

import httpx


class PredictionEngineClient:
    """Client for securely invoking the separate teammate prediction engine microservice."""

    def __init__(self, base_url: str | None = None, token: str | None = None) -> None:
        self.base_url = (
            base_url
            or os.getenv("PREDICTION_ENGINE_URL")
            or "http://127.0.0.1:8001"
        ).rstrip("/")
        self.token = (
            token
            or os.getenv("AQUACOMPUTE_INTERNAL_TOKEN")
            or os.getenv("INTERNAL_SERVICE_KEY")
            or ""
        ).strip()

    @property
    def headers(self) -> dict[str, str]:
        """Generate headers attaching the X-Internal-Token authentication header."""
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self.token:
            headers["X-Internal-Token"] = self.token
        return headers

    def check_health(self) -> dict[str, Any]:
        """Query the unauthenticated health endpoint."""
        with httpx.Client(timeout=10.0) as client:
            res = client.get(f"{self.base_url}/api/v1/health")
            res.raise_for_status()
            return res.json()

    def predict_gpu_power(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Invoke protected /api/v1/predict/gpu-power endpoint."""
        with httpx.Client(timeout=15.0) as client:
            res = client.post(
                f"{self.base_url}/api/v1/predict/gpu-power",
                json=payload,
                headers=self.headers,
            )
            res.raise_for_status()
            return res.json()

    def estimate_gpu_energy(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Invoke protected /api/v1/estimate/gpu-energy endpoint."""
        with httpx.Client(timeout=15.0) as client:
            res = client.post(
                f"{self.base_url}/api/v1/estimate/gpu-energy",
                json=payload,
                headers=self.headers,
            )
            res.raise_for_status()
            return res.json()

    def account_water(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Invoke protected /api/v1/water/account endpoint."""
        with httpx.Client(timeout=15.0) as client:
            res = client.post(
                f"{self.base_url}/api/v1/water/account",
                json=payload,
                headers=self.headers,
            )
            res.raise_for_status()
            return res.json()

    def lookup_aware(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Invoke protected /api/v1/aware/lookup endpoint."""
        with httpx.Client(timeout=15.0) as client:
            res = client.post(
                f"{self.base_url}/api/v1/aware/lookup",
                json=payload,
                headers=self.headers,
            )
            res.raise_for_status()
            return res.json()

    def combined_analysis(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Invoke protected /api/v1/analysis/combined endpoint."""
        with httpx.Client(timeout=15.0) as client:
            res = client.post(
                f"{self.base_url}/api/v1/analysis/combined",
                json=payload,
                headers=self.headers,
            )
            res.raise_for_status()
            return res.json()
