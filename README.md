# AquaCompute Backend & Prediction Engine

Globally applicable AI data-centre **GPU power prediction**, **GPU energy estimation**, **water accounting**, and **AWARE 2.0 water-scarcity characterization** FastAPI platform (MVP).

- **API Contract Version:** `1.0` (`docs/api_contract.md`, `docs/openapi.json`)
- **Active Branch:** `dev/backend-mvp`

---

## Architecture & Module Ownership

| Component | Path | Owner | Status |
|---|---|---|---|
| ML Training & Evaluation (offline) | `ml/` | Backend / ML Owner | Complete (`gradient_boosting` selected via LOSO-CV) |
| Runtime Prediction, Energy, Water, AWARE | `app/services/` | Backend / ML Owner | Complete & verified |
| FastAPI REST API (`/api/v1`) | `app/api/v1/` | Backend / ML Owner | Complete (`11` endpoints) |
| Router Adapter (`mock` default) | `app/services/router_client.py` | Interface Owned; Engine by Teammate | Mock active (`docs/router_interface.md`) |
| Frontend UI | *(teammate repo/folder)* | Teammate | Integration guide in `docs/frontend_integration.md` |

**Key Architectural Boundaries:**
- `app/` never imports `ml/`. Training runs offline and exports `models/gpu_power_model.joblib` + `models/gpu_power_model_metadata.json` (gitignored).
- `prediction_service`, `energy_service`, `water_service`, and `aware_service` are strictly independent. GPU-component energy never feeds into water accounting.
- Raw datasets under `AQUACOMPUTE_DATA_DIR/raw` are strictly read-only and never committed to Git.

---

## External Data Location (`AQUACOMPUTE_DATA_DIR`)

Resolution priority in `app/config.py`:
1. Real environment variable `AQUACOMPUTE_DATA_DIR`
2. `.env` file in the repository root (`AQUACOMPUTE_DATA_DIR=C:/AquaComputeData`)
3. Fallback `<project_root>/.data`

Expected external files under `AQUACOMPUTE_DATA_DIR/raw` (flat or nested layout):
- `High-resolution-AI-Data-Center-Training-Workloads-Dataset_FigShare.zip` (or extracted `Node_Dataset/` and `Single_Machine_Dataset/`)
- `infrastructure_water_factors (3).csv`
- `Operator_Reported_PUE_WUE_2024_2025.xlsx` (source verification only; unused in calculations)
- `AWARE20_Native_CFs.xlsx`
- `AWARE20_Subnational_Resolution.xlsx`
- `AWARE20_Native_CFs_geospatial.gpkg`

Generated processed dataset: `AQUACOMPUTE_DATA_DIR/processed/node_sessions.parquet`.

---

## PowerShell Setup, Run, Rebuild & Test Commands

### 1. Environment Setup
```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env if AQUACOMPUTE_DATA_DIR differs from C:/AquaComputeData
.\.venv\Scripts\python.exe scripts/verify_env.py
```

### 2. Rebuild Offline ML Artefacts (from Raw Data)
```powershell
.\.venv\Scripts\python.exe scripts/rebuild_pipeline.py
```

### 3. Run the FastAPI Server
```powershell
$env:AQUACOMPUTE_DATA_DIR = "C:/AquaComputeData"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
OpenAPI Swagger UI: `http://127.0.0.1:8000/docs`

### 4. Run Tests & Live Smoke Test
```powershell
# Full pytest suite (unit, data, API, contract, E2E)
.\.venv\Scripts\python.exe -m pytest tests -v

# Live smoke test against running server
.\.venv\Scripts\python.exe scripts/smoke_test.py --base-url http://127.0.0.1:8000
```

---

## Citations & Licence Cautions
- **AI Training Workloads Dataset:** Ahmed Abd Elaziz Elsayed, Abdullah Azhar Al-Obaidi, Hany E.Z. Farag (2025), FigShare DOI: `10.6084/m9.figshare.31654879` (listed under **CC BY-NC-ND 4.0**). Do not redistribute raw/processed data or commit model artefacts. See `docs/LICENSE_DECISIONS.md`.
- **AWARE 2.0 Characterization Factors:** Georg Seitfudem, Markus Berger, Hannes Müller Schmied, & Anne-Marie Boulay (2025), Zenodo DOI: `10.5281/zenodo.15133241`, CC BY 4.0.

---

## Key Scientific Limitations
1. **Global workload model, not India-trained/validated:** Trained on 32 unique 8-GPU `Node_Dataset` sessions (`H100`, `B200`); India/Odisha (Bhubaneswar `20.296, 85.825`) is an AWARE water-scarcity demonstration point only.
2. **GPU-component power/energy only:** Excludes CPU, memory, networking, storage, cooling, and facility overhead.
3. **90th-percentile absolute out-of-fold error is not a guarantee:** The 90th-percentile absolute out-of-fold error (`665.51 W`) is an empirical historical error statistic, not a prediction interval or accuracy guarantee.
4. **No verified Indian infrastructure factors:** `SC001`–`SC003` are Americas/US Microsoft factors with unconfirmed WUE basis and null WCF; `SC004` is explicitly illustrative.
5. **Mock router:** `POST /api/v1/router/route` runs `MockRouterClient` until teammate contract `docs/router_interface.md` is supplied.
