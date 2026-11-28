# AquaCompute Project Context & Non-Negotiable Scientific Rules

## 1. Project Context
AquaCompute is a globally applicable AI data-centre energy and water intelligence platform for a hackathon demonstration on 30 November 2026.
- Backend / ML / Water / AWARE / FastAPI / Testing ownership: ML Prediction Engine, GPU Power & Energy Estimation, Water Accounting, AWARE Characterization, FastAPI Backend, Backend Testing & Integration.
- Teammate ownership: Frontend and Router Engine (do not modify teammate directories or code).

## 2. Autonomy & Engineering Standards
- Modular, clean Python with type hints, docstrings, meaningful comments, environment-variable configuration, and structured logging.
- Never silently use dummy data or invent metrics, factors, or teammate interfaces.
- Never commit raw data, processed data, `.env`, or model artefacts (`*.joblib`) to Git.

## 3. Non-Negotiable Scientific and Data Rules
1. **Global Workload Model**: The workload model is a GLOBAL workload model. Never call it India-trained or India-validated. India/Odisha is only a demonstration location for AWARE water scarcity.
2. **Dataset Separation**: `Node_Dataset` (H100 and B200 eight-GPU nodes) is the primary training source. `Single_Machine_Dataset` is inspected separately and is never used for or combined into the model.
3. **Session-Level Observations**: One unique Node session (unique by file content SHA-256 hash) is one modelling observation. Telemetry rows are not independent samples.
4. **Target & Boundary**: Target is the time-weighted mean of the summed eight `gpuN_power_W` columns per session. GPU energy (kWh) = `mean_gpu_power_w * duration_seconds / 3,600,000`. This is GPU-component energy only: never label it IT energy or facility energy, never apply PUE or WUE to it, and never feed it into water accounting.
5. **Pre-Execution Features Only**: Only configuration known before execution, verified from file names and documentation. No runtime telemetry (power, utilisation, memory use, temperature, clocks), no power-derived column, no timestamps. Do not invent missing parameters; leave unverifiable ones null and unused. Do not use parameter counts from the dataset `.txt` notes.
6. **Evaluation Discipline**: Leave-one-session-out cross-validation (LOSO-CV) is primary. Never split rows of one session across train and test. Fit preprocessing only inside training folds. Compare every model with a simple baseline. Report pooled out-of-fold MAE, RMSE, MAPE, and R² (pooled, not per one-session fold) with bootstrap intervals over sessions. Do not promise or fabricate accuracy. If no model clearly beats the group-mean baseline, the baseline is the saved model.
7. **Water Accounting**: Takes a SEPARATELY supplied IT energy (`full_it_equipment` or `illustrative_demo` only).
   - `W_site = E_IT * WUE_site`
   - `E_facility = E_IT * PUE`
   - `W_indirect = E_facility * WCF`
   - `W_total = W_site + W_indirect`
   - Missing WCF or PUE means unavailable, never zero. Do not assume WUE is consumption: check its basis; unconfirmed basis stays unconfirmed. Withdrawal is reported separately, never as consumption. Do not double count indirect water if the WUE boundary already includes it. Never invent or borrow Indian PUE, WUE, or WCF. International and illustrative scenarios are never labelled as Indian measurements.
8. **AWARE Scarcity Characterization**: Scarcity footprint (`m3 world-eq`) = `(water_consumed_litres / 1000) * CF`. AWARE factors are not water volumes or availability. Native (basin) and Subnational resolutions are never mixed, averaged, or substituted. Read the real CRS from the GeoPackage and transform input coordinates before spatial matching. Never mix monthly and annual factors. Use confirmed or explicitly illustrative water only. WRI risk scores are not AWARE factors.
9. **Data Integrity**: Null is never zero. Raw datasets under `AQUACOMPUTE_DATA_DIR/raw` are strictly read-only. Raw and processed data are never committed to Git.
10. **Service Isolation**: Prediction, water accounting, and AWARE are independent services. Training code (`ml/`) is never imported by the running API (`app/`).
11. **Licensing**: The workload dataset is listed as CC BY-NC-ND 4.0. Do not redistribute raw or processed data or commit model artefacts; see `docs/LICENSE_DECISIONS.md`.
