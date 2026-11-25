"""Generate real request/response JSON examples for every API endpoint into docs/examples/."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.main import create_app


def main() -> int:
    examples_dir = PROJECT_ROOT / "docs" / "examples"
    examples_dir.mkdir(parents=True, exist_ok=True)

    app = create_app()
    with TestClient(app) as client:
        cases = [
            ("health", "GET", "/api/v1/health", None),
            ("model_info", "GET", "/api/v1/model/info", None),
            ("model_options", "GET", "/api/v1/model/options", None),
            (
                "predict_gpu_power",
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
            ),
            (
                "estimate_gpu_energy",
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
                    "duration_seconds": 3600,
                },
            ),
            ("water_scenarios", "GET", "/api/v1/water/scenarios", None),
            (
                "water_account_illustrative",
                "POST",
                "/api/v1/water/account",
                {
                    "scenario_id": "SC004",
                    "it_energy_kwh": 10.0,
                    "it_energy_boundary": "illustrative_demo",
                },
            ),
            (
                "aware_lookup_bhubaneswar",
                "POST",
                "/api/v1/aware/lookup",
                {"latitude": 20.296, "longitude": 85.825, "resolution": "basin"},
            ),
            (
                "aware_characterize_illustrative",
                "POST",
                "/api/v1/aware/characterize",
                {
                    "water_consumed_litres": 26.0,
                    "water_basis": "illustrative_demo",
                    "location": {"latitude": 20.296, "longitude": 85.825, "resolution": "basin"},
                },
            ),
            (
                "router_route_mock",
                "POST",
                "/api/v1/router/route",
                {"payload": {"job_id": "demo-001", "candidate_regions": ["us-east", "odisha-demo"]}},
            ),
            (
                "analysis_combined",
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
                    "water": {
                        "scenario_id": "SC004",
                        "it_energy_kwh": 10.0,
                        "it_energy_boundary": "illustrative_demo",
                    },
                    "location": {"latitude": 20.296, "longitude": 85.825, "resolution": "basin"},
                },
            ),
        ]

        for name, method, path, body in cases:
            if method == "GET":
                resp = client.get(path)
            else:
                resp = client.post(path, json=body)
            assert resp.status_code == 200, f"{name} failed with {resp.status_code}: {resp.text}"
            payload = {
                "endpoint": f"{method} {path}",
                "status_code": resp.status_code,
                "request": body,
                "response": resp.json(),
            }
            (examples_dir / f"{name}.json").write_text(
                json.dumps(payload, indent=2) + "\n", encoding="utf-8"
            )

    print(f"Generated {len(cases)} real API example files in {examples_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
