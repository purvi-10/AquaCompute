# AquaCompute Backend API Contract (DRAFT)

> **Contract Version:** `0.1` (DRAFT — workload feature names will be finalised to `1.0` after Phase 2 data preprocessing confirms exact configuration fields)
> **Base Path:** `/api/v1`
> **Format:** JSON, `snake_case`, explicit unit suffixes (`_w`, `_kwh`, `_litres`, `_m3_world_eq`, `_seconds`).
> **Headers & Metadata:** Every response includes `request_id` in the body and `X-Request-ID` in the HTTP response headers.
> **Statuses:** `predicted`, `computed`, `illustrative`, `unconfirmed_basis`, `unavailable`, `not_requested`. Mock responses carry `"mock": true`.

---

## Endpoints

### 1. `GET /api/v1/health`
Response:
```json
{
  "status": "ok | degraded",
  "contract_version": "0.1",
  "modules": {
    "model": "ready | unavailable | mock",
    "water": "ready | unavailable | mock",
    "aware": "ready | unavailable | mock",
    "router": "ready | unavailable | mock"
  },
  "request_id": "uuid"
}
```

### 2. `GET /api/v1/model/info`
Returns: `model_id`, `version`, `trained_on`, `region_note`, `boundary`, `limitations[]`, `request_id`.

### 3. `GET /api/v1/model/options`
Returns supported domain: `hardware` list, `tasks` with `required_fields`, `allowed_values`, `numeric_ranges`, and `tested_values`, `request_id`.

### 4. `POST /api/v1/predict/gpu-power`
Request:
```json
{
  "workload": {
    "hardware": "string",
    "task": "string"
  }
}
```
Response:
- `prediction`: `{mean_gpu_power_w, boundary: "Sum of 8 GPU board power readings. Excludes CPU, memory, networking, cooling and facility overhead.", gpu_count: 8}`
- `empirical_validation_error`: `{basis, n_sessions, statistic, scope, lower_w, upper_w, display_text, caveat}`
- `input_check`: `{support_status: "supported | supported_with_warnings", warnings: []}`
- `model`: `{model_id, version, trained_on, region_note}`
- `mock`: `false`
- `request_id`

### 5. `POST /api/v1/estimate/gpu-energy`
Request: `{workload, duration_seconds}`
Response:
- `gpu_energy`: `{value_kwh, formula, boundary: "GPU components only. Not complete IT energy.", is_complete_it_energy: false, empirical_validation_error: {lower_kwh, upper_kwh, caveat}}`
- `power`: power prediction block
- `input_check`: input check block
- `warnings`: includes steady-power assumption; warns above 900 s (sessions observed in 15-minute windows)
- `request_id`

### 6. `GET /api/v1/water/scenarios`
Returns scenarios from the infrastructure CSV with `scenario_id`, `data_status`, `geographic_scope`, `reporting_period`, `boundary`, `source` (`null` stays `null`), plus `request_id`.

### 7. `POST /api/v1/water/account`
Request: `{scenario_id, it_energy_kwh (> 0), it_energy_boundary: "full_it_equipment | illustrative_demo"}`
Response:
- `inputs`: `{it_energy_kwh, it_energy_boundary, derived_from_gpu_prediction: false}`
- `scenario`: scenario metadata block
- `facility_energy`, `site_water`, `indirect_water`, `total_water` (each with `status`, `value` or `null`, `formula`, `reason` when unavailable)
- `site_withdrawal` (optional)
- `warnings`: `[]`
- `request_id`

### 8. `POST /api/v1/aware/lookup`
Request: `{latitude, longitude, month (optional 1..12), resolution: "basin" (default) | "subnational_fallback", country (fallback only), region (fallback only)}`
Response: `{status: "matched | unavailable", resolution, basin_id, cf: {value, unit: "m3 world-equivalent per m3", period: "annual | month", sector}, location: {input_crs, is_demonstration_point}, reason, warnings, request_id}`

### 9. `POST /api/v1/aware/characterize`
Request: `{water_consumed_litres (>= 0), water_basis: "confirmed_consumption | illustrative_demo", location}`
Response: `{scarcity_footprint: {value_m3_world_eq, formula: "(litres / 1000) x CF"}, cf, status, warnings, request_id}`

### 10. `POST /api/v1/router/route`
Request: `{payload: <any JSON object>}`
Response: `{status: "mock", mock: true, result: {echo: payload}, warnings: [...], request_id}`

### 11. `POST /api/v1/analysis/combined`
Request: `{workload (optional), duration_seconds (optional), water: {scenario_id, it_energy_kwh, it_energy_boundary} (optional), location (optional)}`
Response:
- `gpu_energy`: `{status, result}`
- `water`: `{status, result}`
- `scarcity`: `{status, result}`
- `integrity`: `{gpu_energy_used_in_water_calculation: false, gpu_energy_is_complete_it_energy: false}`
- `request_id`

---

## Error Format (all non-2xx)
```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable description",
    "details": {},
    "request_id": "uuid"
  }
}
```
Codes:
- `422`: `VALIDATION_ERROR`, `MISSING_REQUIRED_FEATURE`, `UNSUPPORTED_CATEGORY`, `UNSUPPORTED_COMBINATION`, `OUT_OF_SUPPORTED_RANGE`, `NOT_CONSUMPTION_BASIS`, `IT_ENERGY_BOUNDARY_REJECTED`
- `404`: `UNKNOWN_SCENARIO`
- `503`: `MODULE_UNAVAILABLE`
- `502`: `ROUTER_BAD_RESPONSE`
- `504`: `ROUTER_TIMEOUT`
- `500`: `INTERNAL_ERROR`
