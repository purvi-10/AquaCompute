# AquaCompute Frontend Integration Guide

## 1. Starting the Backend (Windows PowerShell)
```powershell
$env:AQUACOMPUTE_DATA_DIR = "C:/AquaComputeData"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
- **Base URL:** `http://127.0.0.1:8000/api/v1`
- **API Contract Version:** `1.0` (verified at `GET /api/v1/health`)
- **OpenAPI Spec:** `docs/openapi.json` (and live Swagger UI at `/docs`)
- **CORS:** Controlled by `AQUACOMPUTE_CORS_ORIGINS` (default: `http://localhost:3000,http://localhost:5173`).

---

## 2. Example Calls
All real request/response JSON pairs are saved under `docs/examples/`:
- `GET /api/v1/health` -> check `status` (`ok` | `degraded`) and `modules`
- `GET /api/v1/model/options` -> populate dropdowns and min/max constraints dynamically from `tasks` and `supported_combinations`
- `POST /api/v1/predict/gpu-power` -> `docs/examples/predict_gpu_power.json`
- `POST /api/v1/estimate/gpu-energy` -> `docs/examples/estimate_gpu_energy.json`
- `GET /api/v1/water/scenarios` -> `docs/examples/water_scenarios.json`
- `POST /api/v1/water/account` -> `docs/examples/water_account_illustrative.json`
- `POST /api/v1/aware/lookup` -> `docs/examples/aware_lookup_bhubaneswar.json`
- `POST /api/v1/aware/characterize` -> `docs/examples/aware_characterize_illustrative.json`
- `POST /api/v1/router/route` -> `docs/examples/router_route_mock.json`
- `POST /api/v1/analysis/combined` -> `docs/examples/analysis_combined.json`

Every response includes `request_id` in the JSON body and `X-Request-ID` in the HTTP response headers.

---

## 3. Standard Error Body (All Non-2xx Responses)
```json
{
  "error": {
    "code": "OUT_OF_SUPPORTED_RANGE",
    "message": "'batch_size'=4096 is outside observed range [128, 512] for (H100, image_generation).",
    "details": {},
    "request_id": "..."
  }
}
```
Error codes:
- `422`: `VALIDATION_ERROR`, `MISSING_REQUIRED_FEATURE`, `UNSUPPORTED_CATEGORY`, `UNSUPPORTED_COMBINATION`, `OUT_OF_SUPPORTED_RANGE`, `NOT_CONSUMPTION_BASIS`, `IT_ENERGY_BOUNDARY_REJECTED`
- `404`: `UNKNOWN_SCENARIO`
- `503`: `MODULE_UNAVAILABLE`
- `502`: `ROUTER_BAD_RESPONSE`
- `504`: `ROUTER_TIMEOUT`
- `500`: `INTERNAL_ERROR`

---

## 4. Status-to-UI Mapping
| Backend Status / Flag | UI Presentation |
|---|---|
| `predicted` | Show ML prediction with GPU-components-only boundary and empirical validation error range. |
| `computed` | Show calculated value with formula and verified factor provenance. |
| `illustrative` | Render a prominent **"ILLUSTRATIVE / DEMO ONLY"** badge; never present as measured or Indian data. |
| `unconfirmed_basis` | Show value with **"UNCONFIRMED BASIS — NOT CONFIRMED CONSUMPTION"** badge; explain why consumption total & AWARE scarcity are unavailable. |
| `unavailable` | Show `"Unavailable"` and display `reason` text (never show `0` for missing data). |
| `not_requested` | Omit or show `"Not requested"`. |
| `mock: true` | Show a **"MOCK ADAPTER — NO ROUTING PERFORMED"** badge; never present as a real routing result. |

---

## 5. Mandatory Scientific Display Rules
1. **Boundary Label:** Always display predicted power (`W`) and energy (`kWh`) with their unit and explicit label **`GPU components only`** (never label as IT energy or facility energy).
2. **Error Statistic Label:** Display `empirical_validation_error.display_text` directly beneath the prediction (e.g., `90th-percentile absolute out-of-fold error: 665.51 W`). Explicitly state that this is an **empirical historical error statistic, not a prediction interval or accuracy guarantee**. **NEVER** call it a confidence interval, prediction interval, guarantee, or accuracy percentage.
3. **Interpolated Input Warnings:** When `input_check.support_status === "supported_with_warnings"`, display all strings in `input_check.warnings`.
4. **Unsupported Inputs (HTTP 422):** Show `error.code`, `error.message`, and guide the user using `GET /api/v1/model/options`. **NEVER** display a predicted number or error band when validation fails.
5. **Model Metadata:** Always display `model.version` (e.g., `1.0.0`), `model.model_id`, and `model.region_note` (`Global workload model; not India-trained or India-validated`).
6. **Water & Scarcity Isolation:** Water accounting accepts only separately supplied IT energy (`full_it_equipment` or `illustrative_demo`), never GPU-component energy.
