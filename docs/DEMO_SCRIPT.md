# AquaCompute Live Demonstration Script

## 1. Startup Commands (PowerShell)
Start the FastAPI backend in Terminal 1:
```powershell
$env:AQUACOMPUTE_DATA_DIR = "C:/AquaComputeData"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Wait for `AquaCompute backend startup completed` (~1.3 s), then verify health in Terminal 2:
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/health" -Method GET | ConvertTo-Json -Depth 5
```

---

## 2. Demo Scenarios & Real Observed Responses

### Scenario A: Supported GPU Power Prediction (`H100` Diffusion)
**Request:** `POST /api/v1/predict/gpu-power`
```json
{
  "workload": {
    "hardware": "H100",
    "task": "image_generation",
    "model_size_level": "128",
    "batch_size": 128,
    "image_size": 32
  }
}
```
**Real Observed Response (`200 OK`):**
```json
{
  "prediction": {
    "mean_gpu_power_w": 1871.484,
    "boundary": "Sum of 8 GPU board power readings. Excludes CPU, memory, networking, cooling and facility overhead.",
    "gpu_count": 8
  },
  "empirical_validation_error": {
    "basis": "leave_one_session_out_abs_error_p90",
    "n_sessions": 32,
    "statistic": "90th_percentile_absolute_error",
    "scope": "pooled",
    "lower_w": 1205.974,
    "upper_w": 2536.993,
    "display_text": "90th-percentile absolute out-of-fold error: 665.51 W (pooled, n=32; centered interval 1206.0 to 2537.0 W) — empirical historical error statistic, not a prediction interval or accuracy guarantee.",
    "caveat": "90th-percentile absolute out-of-fold error (665.51 W): an empirical historical error statistic from leave-one-session-out validation, NOT a prediction interval, confidence interval, or accuracy guarantee. Errors for new configurations are expected to be larger."
  },
  "input_check": {
    "support_status": "supported",
    "warnings": []
  },
  "model": {
    "model_id": "aquacompute-node-gpu-power-gradient_boosting",
    "version": "1.0.0",
    "trained_on": "32 unique Node_Dataset sessions (8-GPU H100 and B200)",
    "region_note": "Global workload model; not trained or validated on India-specific workloads."
  },
  "mock": false
}
```

### Scenario B: GPU Energy Estimate (`B200` LLM, 1 hour = 3600 s)
**Request:** `POST /api/v1/estimate/gpu-energy`
```json
{
  "workload": {
    "hardware": "B200",
    "task": "llm_text_generation",
    "model_size_level": "8B",
    "batch_size": 16,
    "sequence_length": 2048,
    "zero_stage": "z3"
  },
  "duration_seconds": 3600
}
```
**Real Observed Response (`200 OK`):**
- `gpu_energy.value_kwh`: `5.248973` (`lower_kwh`: `4.583464`, `upper_kwh`: `5.914483`)
- `gpu_energy.boundary`: `"GPU components only. Not complete IT energy."` (`is_complete_it_energy: false`)
- `power.prediction.mean_gpu_power_w`: `5248.973`
- `warnings`: steady-power assumption + `>900 s` window extrapolation warning.

### Scenario C: Unsupported Input Rejected Cleanly (`RTX3060`)
**Request:** `POST /api/v1/predict/gpu-power`
```json
{
  "workload": {
    "hardware": "RTX3060",
    "task": "image_generation",
    "model_size_level": "128",
    "batch_size": 128,
    "image_size": 32
  }
}
```
**Real Observed Response (`422 Unprocessable Entity`):**
```json
{
  "error": {
    "code": "UNSUPPORTED_CATEGORY",
    "message": "Unsupported hardware 'RTX3060'. Supported hardware: ['B200', 'H100'].",
    "details": {
      "field": "hardware",
      "value": "RTX3060",
      "allowed_values": ["B200", "H100"]
    },
    "request_id": "faeac750-29e9-40fa-8bbe-7508ec7c30a6"
  }
}
```
*No prediction or band is returned.*

### Scenario D: Illustrative Water Accounting (`SC004`)
**Request:** `POST /api/v1/water/account`
```json
{
  "scenario_id": "SC004",
  "it_energy_kwh": 10.0,
  "it_energy_boundary": "illustrative_demo"
}
```
**Real Observed Response (`200 OK`):**
- `facility_energy`: `12.0 kWh` (`status: "illustrative"`)
- `site_water`: `8.0 L` (`status: "illustrative"`)
- `indirect_water`: `18.0 L` (`status: "illustrative"`)
- `total_water`: `26.0 L` (`status: "illustrative"`)
- `inputs.derived_from_gpu_prediction`: `false`

### Scenario E: Real Infrastructure Scenario With Unconfirmed Basis (`SC001`)
**Request:** `POST /api/v1/water/account`
```json
{
  "scenario_id": "SC001",
  "it_energy_kwh": 100.0,
  "it_energy_boundary": "full_it_equipment"
}
```
**Real Observed Response (`200 OK`):**
- `facility_energy`: `116.0 kWh` (`status: "computed"`)
- `site_water`: `38.0 L` (`status: "unconfirmed_basis"`, reason: `"WUE_metric_type is 'unconfirmed' (not confirmed consumption)."`)
- `indirect_water`: `null` (`status: "unavailable"`, reason: `"grid_WCF_L_per_kWh is null/unavailable (missing WCF is never zero)."`)
- `total_water`: `null` (`status: "unavailable"`)

### Scenario F: AWARE Demonstration Lookup (Bhubaneswar, India)
**Request:** `POST /api/v1/aware/lookup`
```json
{
  "latitude": 20.296,
  "longitude": 85.825,
  "resolution": "basin"
}
```
**Real Observed Response (`200 OK`):**
- `status`: `"matched"`, `resolution`: `"basin"`, `basin_id`: `45858`
- `cf`: `5.66 m3 world-equivalent per m3` (`period: "annual"`, `sector: "unspecified"`)
- `location.is_demonstration_point`: `true`, warning: `"Approximate demonstration point, not a facility location."`

### Scenario G: Combined Endpoint (`POST /api/v1/analysis/combined`)
- `gpu_energy`: `0.467871 kWh` (`status: "predicted"`, `1871.484 W` for `900 s`)
- `water`: `26.0 L` (`status: "illustrative"`, from `SC004` + `10.0 kWh` illustrative IT energy)
- `scarcity`: `0.14716 m3 world-eq` (`status: "illustrative"`, `(26.0 / 1000) * 5.66`)
- `integrity`: `gpu_energy_used_in_water_calculation: false`, `gpu_energy_is_complete_it_energy: false`

---

## 3. What to Say About Each Limitation
1. **GPU only:** *"This prediction covers the 8 GPU boards only; it is not full IT equipment energy and never feeds into facility PUE or WUE."*
2. **Not India-trained:** *"The power model is trained globally on H100 and B200 benchmark sessions; Bhubaneswar is used solely as a geographic demonstration point for AWARE water scarcity."*
3. **32 sessions:** *"Only 32 unique multi-GPU sessions exist in the public benchmark, varied mostly one factor at a time, so unsupported hardware or out-of-range inputs are strictly rejected."*
4. **90th-percentile absolute out-of-fold error is not a guarantee:** *"The 90th-percentile absolute out-of-fold error is 665.51 W — an empirical historical error statistic from leave-one-session-out validation, not a prediction interval or accuracy guarantee."*
5. **Illustrative water values:** *"Scenario SC004 uses explicitly illustrative demo assumptions so the full pipeline can be demonstrated without inventing real facility data."*
6. **No Indian infrastructure data:** *"No verified Indian data-centre PUE, WUE, or grid WCF factors exist in the supplied data; real US/Americas scenarios (`SC001`–`SC003`) truthfully report unconfirmed WUE basis and unavailable totals."*
7. **Mock router:** *"The routing endpoint currently uses an explicit mock adapter (`mock: true`) pending integration with our teammate's router contract."*
