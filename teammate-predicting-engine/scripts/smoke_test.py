"""Live HTTP smoke test against a running AquaCompute FastAPI server."""

from __future__ import annotations

import argparse
import sys
from typing import Any

import httpx


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke-test all AquaCompute API endpoints.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="Server base URL.")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")

    checks: list[tuple[str, str, str, dict[str, Any] | None, int]] = [
        ("health", "GET", "/api/v1/health", None, 200),
        ("model_info", "GET", "/api/v1/model/info", None, 200),
        ("model_options", "GET", "/api/v1/model/options", None, 200),
        (
            "predict_valid",
            "POST",
            "/api/v1/predict/gpu-power",
            {
                "workload": {
                    "hardware": "H100",
                    "task": "image_generation",
                    "model_size_level": "128",
                    "batch_size": 128,
                    "image_size": 32,
                }
            },
            200,
        ),
        (
            "predict_invalid_422",
            "POST",
            "/api/v1/predict/gpu-power",
            {
                "workload": {
                    "hardware": "A100",
                    "task": "image_generation",
                    "model_size_level": "128",
                    "batch_size": 128,
                    "image_size": 32,
                }
            },
            422,
        ),
        (
            "energy_valid",
            "POST",
            "/api/v1/estimate/gpu-energy",
            {
                "workload": {
                    "hardware": "B200",
                    "task": "llm_text_generation",
                    "model_size_level": "8B",
                    "batch_size": 16,
                    "sequence_length": 2048,
                    "zero_stage": "z3",
                },
                "duration_seconds": 1800,
            },
            200,
        ),
        ("water_scenarios", "GET", "/api/v1/water/scenarios", None, 200),
        (
            "water_illustrative",
            "POST",
            "/api/v1/water/account",
            {"scenario_id": "SC004", "it_energy_kwh": 10.0, "it_energy_boundary": "illustrative_demo"},
            200,
        ),
        (
            "water_gpu_rejected_422",
            "POST",
            "/api/v1/water/account",
            {"scenario_id": "SC004", "it_energy_kwh": 10.0, "it_energy_boundary": "gpu_only"},
            422,
        ),
        (
            "aware_lookup_demo",
            "POST",
            "/api/v1/aware/lookup",
            {"latitude": 20.296, "longitude": 85.825, "resolution": "basin"},
            200,
        ),
        (
            "aware_char_valid",
            "POST",
            "/api/v1/aware/characterize",
            {
                "water_consumed_litres": 26.0,
                "water_basis": "illustrative_demo",
                "location": {"latitude": 20.296, "longitude": 85.825},
            },
            200,
        ),
        (
            "aware_char_rejected_422",
            "POST",
            "/api/v1/aware/characterize",
            {
                "water_consumed_litres": 26.0,
                "water_basis": "withdrawal",
                "location": {"latitude": 20.296, "longitude": 85.825},
            },
            422,
        ),
        (
            "router_mock",
            "POST",
            "/api/v1/router/route",
            {"payload": {"job_id": "smoke-test"}},
            200,
        ),
        (
            "combined_valid",
            "POST",
            "/api/v1/analysis/combined",
            {
                "workload": {
                    "hardware": "H100",
                    "task": "image_generation",
                    "model_size_level": "128",
                    "batch_size": 128,
                    "image_size": 32,
                },
                "duration_seconds": 900,
                "water": {"scenario_id": "SC004", "it_energy_kwh": 10.0, "it_energy_boundary": "illustrative_demo"},
                "location": {"latitude": 20.296, "longitude": 85.825},
            },
            200,
        ),
    ]

    failures = 0
    print(f"{'Check':<26} {'Method':<6} {'Path':<30} {'Exp':<4} {'Got':<4} {'Result'}")
    print("-" * 86)
    with httpx.Client(base_url=base, timeout=10.0) as client:
        for name, method, path, body, expected_status in checks:
            resp = client.request(method, path, json=body)
            ok = resp.status_code == expected_status and bool(resp.headers.get("X-Request-ID"))
            if not ok:
                failures += 1
            tag = "PASS" if ok else "FAIL"
            print(f"{name:<26} {method:<6} {path:<30} {expected_status:<4} {resp.status_code:<4} {tag}")

    print("-" * 86)
    print(f"Total checks: {len(checks)}, Failures: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
