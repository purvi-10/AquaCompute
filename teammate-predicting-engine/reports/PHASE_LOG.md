# AquaCompute Phase Log

Checklist of phases:
- [x] Phase 0: Workspace and environment
- [x] Phase 1: Dataset inspection
- [x] Phase 2: Data preprocessing
- [x] Phase 3: ML prediction engine
- [x] Phase 4: GPU energy estimation
- [x] Phase 5: Water accounting engine
- [x] Phase 6: AWARE water-scarcity engine
- [x] Phase 7: FastAPI backend
- [x] Phase 8: Router and frontend integration readiness
- [x] Phase 9: Testing and debugging
- [x] Phase 10: Demonstration readiness

---

## Phase 0: Workspace and environment
- **Status:** COMPLETE WITH LIMITATIONS (Python 3.14.7 used instead of 3.11/3.12 because only Python 3.14.7 and 3.15.2 are installed on this host; all required libraries including `geopandas`, `pyogrio`, `shapely`, `pyproj`, `scikit-learn`, `fastapi`, `pydantic`, `pyarrow` installed and passed verification.)
- **Files created or modified:**
  - `.gitignore`, `.env.example`, `README.md`, `requirements.txt`
  - `app/__init__.py`, `app/config.py`, `app/api/__init__.py`, `app/api/v1/__init__.py`, `app/api/v1/routes/__init__.py`, `app/schemas/__init__.py`, `app/services/__init__.py`
  - `ml/__init__.py`, `ml/data_processing/__init__.py`, `ml/features/__init__.py`, `ml/training/__init__.py`, `ml/evaluation/__init__.py`, `ml/eda/__init__.py`
  - `docs/PROJECT_CONTEXT.md`, `docs/api_contract.md`
  - `scripts/verify_env.py`
  - `tests/__init__.py`, `tests/conftest.py`, `tests/unit/test_phase0_hygiene.py`
  - `.gitkeep` placeholders in `data/manifest/`, `data/reference/`, `models/`, `docs/examples/`, `tests/api/`, `tests/data/`, `tests/contract/`, `tests/e2e/`
  - `reports/PHASE_LOG.md`
- **Work completed:**
  - Inspected Git repo at `AquaCompute/` (clean working tree on `feature/prediction-engine` at `87f7100`), created local branch `dev/backend-mvp`.
  - Created `.venv` and installed pinned requirements (`requirements.txt`).
  - Implemented `app/config.py` with `AQUACOMPUTE_DATA_DIR` priority (`env` -> `.env` -> `.data/`) and read-only raw file discovery (supporting both nested layout and the flat/zip layout observed in `C:\AquaComputeData\raw`).
  - Created draft API contract `docs/api_contract.md` (`0.1`) and `docs/PROJECT_CONTEXT.md`.
- **Tests executed & actual results:**
  - `AquaCompute\.venv\Scripts\python.exe AquaCompute\scripts\verify_env.py`: exited 0 (`Environment verification PASSED.`, all 16 required + 1 optional library OK; workload zip, infrastructure CSV, operator xlsx, AWARE xlsx/gpkg all `[FOUND]` under `C:\AquaComputeData\raw`).
  - `AquaCompute\.venv\Scripts\python.exe -m pytest AquaCompute\tests\unit\test_phase0_hygiene.py -v`: **2 passed, 0 failed, 0 skipped**.
- **Known issues and blockers:**
  - Workload datasets are packaged inside `High-resolution-AI-Data-Center-Training-Workloads-Dataset_FigShare.zip` under `C:\AquaComputeData\raw\` rather than extracted directories; Phase 1 will inspect and hash directly from the zip read-only without modifying `raw/`.
- **Next phase:** Phase 1 — Dataset inspection.

---

## Phase 1: Dataset inspection
- **Status:** COMPLETE
- **Files created or modified:**
  - `ml/data_processing/workload_reader.py`
  - `ml/data_processing/inspect_datasets.py`
  - `scripts/verify_data.py`
  - `data/manifest/raw_manifest.csv`, `data/manifest/duplicates.csv`, `data/manifest/unique_sessions.csv`, `data/manifest/raw_assets_manifest.csv`
  - `reports/phase1_inventory.md`
  - `tests/data/test_phase1_manifest.py`
- **Work completed:**
  - Built streamed SHA-256 manifests directly from `High-resolution-AI-Data-Center-Training-Workloads-Dataset_FigShare.zip` and raw assets in `C:\AquaComputeData\raw` without modifying `raw/`.
  - Confirmed 95 CSV paths (42 Node, 53 Single_Machine), 23 byte-identical duplicates, and 72 unique sessions (32 Node_Dataset, 40 Single_Machine_Dataset) using lexicographically first canonical paths.
  - Inspected all 32 Node sessions (all 45,000 rows, 61 columns, `cpu_power_W` & `cpu_temp_C` always empty, 0 GPU power nulls, 0 duplicate timestamps, 1 gap > 1s (`2.7709s` in `NODE_010`), single-GPU range `114.50 W`–`1069.53 W`) and all 40 Single_Machine sessions separately (`latin-1`, 2 footer/non-ts rows per file, `DD.MM.YYYY`).
  - Inspected `infrastructure_water_factors (3).csv` (4 scenarios: `SC001`–`SC003` published/unconfirmed WUE/null WCF, `SC004` illustrative), both AWARE workbooks, and `AWARE20_Native_CFs_geospatial.gpkg` (CRS `EPSG:4326`, FID `Basin_ID`, 11,661 polygons, 9,406 matching Native workbook, 2,255 null-factor polygons).
  - Documented full findings and Audit Comparison in `reports/phase1_inventory.md`.
- **Tests executed & actual results:**
  - `AquaCompute\.venv\Scripts\python.exe AquaCompute\ml\data_processing\inspect_datasets.py`: exited 0 (`95 raw CSVs, 23 duplicates, 72 unique sessions (32 Node, 40 Single_Machine)`).
  - `AquaCompute\.venv\Scripts\python.exe AquaCompute\scripts\verify_data.py`: exited 0 (`Data verification PASSED`).
  - `AquaCompute\.venv\Scripts\python.exe -m pytest AquaCompute\tests\data\test_phase1_manifest.py -v`: **2 passed, 0 failed, 0 skipped**.
- **Known issues and blockers:** None.
- **Next phase:** Phase 2 — Data preprocessing.

---

## Phase 2: Data preprocessing
- **Status:** COMPLETE
- **Files created or modified:**
  - `ml/features/target.py`
  - `ml/data_processing/build_node_sessions.py`
  - `data/reference/config_mapping.csv`
  - `reports/phase2_leakage_register.md`, `reports/phase2_preprocessing.md`
  - `docs/feature_definitions.md`, `docs/api_contract.md` (updated to version `1.0`)
  - `app/config.py` (`contract_version = "1.0"`), `.gitignore`
  - `tests/data/test_phase2_preprocessing.py`
  - External processed artefact: `C:\AquaComputeData\processed\node_sessions.parquet` (not committed)
- **Work completed:**
  - Created explicit `data/reference/config_mapping.csv` mapping all 32 unique Node sessions to pre-execution features with typo notes (`Lamma->llama`, `Deepspeedds_z*->z*`, `Sequance_length_cut`, `DeepSpeed_parallel_sitting`); left `optimizer` null and unused; excluded `.txt` parameter counts.
  - Implemented `time_weighted_mean_power` in `ml/features/target.py` (hold-forward interval weighting, zero weight for duplicate timestamps, median positive dt for final sample, exclusion & flagging of missing GPU readings, integrated energy cross-check).
  - Generated `node_sessions.parquet` (32 rows; `mean_gpu_power_w` range `1396.00 W` to `5884.32 W`; max energy cross-check diff `0.00003269 kWh`).
  - Documented all 61 raw columns in `reports/phase2_leakage_register.md` and finalised API Contract `1.0`.
- **Tests executed & actual results:**
  - `AquaCompute\.venv\Scripts\python.exe AquaCompute\ml\data_processing\build_node_sessions.py`: exited 0 (`32 unique Node sessions written`).
  - `AquaCompute\.venv\Scripts\python.exe AquaCompute\scripts\verify_data.py`: exited 0 (`Data verification PASSED`).
  - `AquaCompute\.venv\Scripts\python.exe -m pytest AquaCompute\tests\data -v`: **7 passed, 0 failed, 0 skipped**.
- **Known issues and blockers:** None.
- **Next phase:** Phase 3 — ML prediction engine.

---

## Phase 3: ML prediction engine
- **Status:** COMPLETE
- **Files created or modified:**
  - `ml/eda/run_eda.py`, `reports/eda/eda_summary.md`, `reports/eda/*.png`
  - `ml/evaluation/config.py`, `ml/evaluation/evaluate.py`
  - `ml/training/train.py`, `reports/phase3_model_evaluation.md`
  - `app/errors.py`, `app/services/estimators.py`, `app/services/model_loader.py`, `app/services/input_validation.py`, `app/services/prediction_service.py`
  - `tests/unit/test_phase3_model_and_validation.py`, `.gitignore`
  - Local untracked model artefacts: `models/gpu_power_model.joblib`, `models/gpu_power_model_metadata.json`
- **Work completed:**
  - Generated Phase 3 EDA plots and summary (`reports/eda/eda_summary.md`) with `OBSERVATION`/`HYPOTHESIS` labels and explicit data limits.
  - Pre-declared LOSO-CV (32 folds), seed (`42`), bootstrap (`2000` resamples), 90th-percentile empirical error band, and simplicity-first selection rule in `ml/evaluation/config.py`.
  - Evaluated `global_mean` (MAE 1153.67 W), `group_mean` (MAE 778.45 W), `ridge` (MAE 487.29 W), `random_forest` (MAE 511.89 W), and `gradient_boosting` (MAE 281.62 W [185.29, 385.46], RMSE 404.34 W, MAPE 9.58%, R² 0.8996). Selected `gradient_boosting` (paired diff vs `group_mean`: -496.83 W [-622.50, -371.90]); `pooled` p90 abs error band = 665.51 W (`diff_ratio` = 0.196 < 0.25).
  - Fitted final pipeline on all 32 unique Node sessions, saved model + metadata with SHA-256 and `supported_domain`.
  - Implemented runtime `model_loader` (checksum & library check, zero `ml/` imports), strict `input_validation`, and `prediction_service`.
- **Tests executed & actual results:**
  - `AquaCompute\.venv\Scripts\python.exe AquaCompute\ml\eda\run_eda.py`: exited 0.
  - `AquaCompute\.venv\Scripts\python.exe AquaCompute\ml\training\train.py`: exited 0.
  - `AquaCompute\.venv\Scripts\python.exe -m pytest AquaCompute\tests\unit\test_phase3_model_and_validation.py -v`: **6 passed, 0 failed, 0 skipped**.
- **Known issues and blockers:** None (leave-one-hardware-out MAE is ~941-965 W, confirming runtime must reject unsupported hardware/combinations).
- **Next phase:** Phase 4 — GPU energy estimation.

---

## Phase 4: GPU energy estimation
- **Status:** COMPLETE
- **Files created or modified:**
  - `app/services/energy_service.py`
  - `tests/unit/test_phase4_energy.py`
  - `reports/PHASE_LOG.md`
- **Work completed:**
  - Implemented `compute_gpu_energy_from_power` and `EnergyService.estimate_gpu_energy` (`energy_kwh = power_w * duration_seconds / 3_600_000`, identically scaled empirical error band, steady-power warning, >900 s extrapolation warning, explicit GPU-component-only boundary `is_complete_it_energy=False`, strict rejection of non-positive or >`AQUACOMPUTE_MAX_DURATION_SECONDS` durations, zero coupling to water/PUE/WUE).
- **Tests executed & actual results:**
  - `AquaCompute\.venv\Scripts\python.exe -m pytest AquaCompute\tests\unit\test_phase4_energy.py -v`: **10 passed, 0 failed, 0 skipped**.
- **Known issues and blockers:** None.
- **Next phase:** Phase 5 — Water accounting engine.

---

## Phase 5: Water accounting engine
- **Status:** COMPLETE
- **Files created or modified:**
  - `app/services/water_service.py`
  - `tests/unit/test_phase5_water.py`
  - `reports/PHASE_LOG.md`
- **Work completed:**
  - Implemented `load_water_scenarios` and `WaterService` using real columns from `infrastructure_water_factors (3).csv` (`scenario_id`, `WUE_L_per_kWh`, `WUE_metric_type`, `PUE`, `grid_WCF_L_per_kWh`, `geographic_scope`, `measurement_boundary`, `data_status`, `factor_year`, sources).
  - Enforced `it_energy_boundary` (`full_it_equipment` | `illustrative_demo` only -> `IT_ENERGY_BOUNDARY_REJECTED` otherwise), `UNKNOWN_SCENARIO` (404), null PUE/WCF unavailability, `unconfirmed_basis` handling, separate `site_withdrawal` reporting, anti-double-counting when boundary includes indirect water, and `illustrative` labeling.
- **Tests executed & actual results:**
  - `AquaCompute\.venv\Scripts\python.exe -m pytest AquaCompute\tests\unit\test_phase5_water.py -v`: **4 passed, 0 failed, 0 skipped** (including real CSV tests for `SC001` and `SC004`).
- **Known issues and blockers:** None (real CSV contains no verified Indian infrastructure factors; `SC001`–`SC003` have unconfirmed WUE basis and null WCF).
- **Next phase:** Phase 6 — AWARE water-scarcity engine.

---

## Phase 6: AWARE water-scarcity engine
- **Status:** COMPLETE
- **Files created or modified:**
  - `app/services/aware_service.py`
  - `tests/unit/test_phase6_aware.py`
  - `reports/PHASE_LOG.md`
- **Work completed:**
  - Implemented `load_aware_data` and `AwareService` (`lookup` & `characterize`) reading real CRS from `AWARE20_Native_CFs_geospatial.gpkg` (`EPSG:4326`), transforming `EPSG:4326` inputs via `pyproj`, indexing with `shapely.STRtree`, matching boundary-inclusively via `covers()`, rejecting `NO_BASIN_MATCH` / `AMBIGUOUS_MATCH` / `NULL_CF_POLYGON` cleanly, and separating monthly vs annual CFs plus arithmetic-mean warnings.
  - Added `subnational_fallback` resolution from `AWARE20_Subnational_Resolution.xlsx` (`CFs_unspecified`) with `'NotDefined'` -> `null` and strict non-blending.
  - Verified Bhubaneswar demonstration point `(20.296, 85.825)`: matched `Basin_ID = 45858`, `CF_annual_unspecified = 5.66 m3 world-eq/m3` (exact match to earlier audit values `45858` and `5.66`), flagged `is_demonstration_point=True`; verified Odisha subnational fallback `25.13637`.
- **Tests executed & actual results:**
  - `AquaCompute\.venv\Scripts\python.exe -m pytest AquaCompute\tests\unit\test_phase6_aware.py -v`: **3 passed, 0 failed, 0 skipped**.
- **Known issues and blockers:** None.
- **Next phase:** Phase 7 — FastAPI backend.

---

## Phase 7: FastAPI backend
- **Status:** COMPLETE
- **Files created or modified:**
  - `app/logging_config.py`, `app/dependencies.py`, `app/main.py`
  - `app/services/router_client.py`
  - `app/schemas/common.py`, `app/schemas/workload.py`, `app/schemas/water.py`, `app/schemas/aware.py`, `app/schemas/router.py`, `app/schemas/analysis.py`
  - `app/api/v1/router.py`, `app/api/v1/routes/{health,model,water,aware,router,analysis}.py`
  - `scripts/export_openapi.py`, `scripts/generate_examples.py`
  - `docs/openapi.json`, `docs/examples/*.json` (11 real endpoint examples)
  - `reports/phase7_live_outputs.json`, `reports/PHASE_LOG.md`
  - `tests/api/test_phase7_api.py`, `tests/contract/test_openapi_and_examples.py`
- **Work completed:**
  - Implemented FastAPI app with lifespan startup (loading model, water, AWARE, and router once; graceful degraded mode if a module fails), CORS (`AQUACOMPUTE_CORS_ORIGINS`), `X-Request-ID` + structured request logging, typed exception handlers (`422`, `404`, `502`, `503`, `504`, `500` without stack traces), and all 11 `/api/v1` endpoints.
  - Exported `docs/openapi.json` (11 paths) and generated real request/response JSON pairs in `docs/examples/`.
  - Verified live `uvicorn` server across all 11 endpoints via `Invoke-RestMethod` (`health=ok`, `power=1871.484 W`, `energy=5.248973 kWh`, `water=26.0 L`, `basin=45858`, `cf=5.66`, `scarcity=0.14716 m3 world-eq`).
- **Tests executed & actual results:**
  - `AquaCompute\.venv\Scripts\python.exe AquaCompute\scripts\export_openapi.py`: exited 0 (`11 paths`).
  - `AquaCompute\.venv\Scripts\python.exe AquaCompute\scripts\generate_examples.py`: exited 0 (`11 real API example files`).
  - `AquaCompute\.venv\Scripts\python.exe -m pytest AquaCompute\tests\api AquaCompute\tests\contract -v`: **18 passed, 0 failed, 0 skipped**.
  - Live `uvicorn` + `Invoke-RestMethod` across all 11 endpoints: exited 0 (`LIVE_UVICORN_OK endpoints=11`).
- **Known issues and blockers:** Note: in this Windows environment, `TestClient` / `uvicorn` require unsandboxed execution because the sandbox blocks local loopback socket creation.
- **Next phase:** Phase 8 — Router and frontend integration readiness.

---

## Phase 8: Router and frontend integration readiness
- **Status:** COMPLETE WITH LIMITATIONS (Router teammate interface `docs/router_interface.md` not yet supplied; `MockRouterClient` active and `RealRouterClient` raises `MODULE_UNAVAILABLE`; frontend teammate integration awaiting frontend connection.)
- **Files created or modified:**
  - `docs/router_interface.md`, `docs/frontend_integration.md`, `docs/integration_issues.md`
  - `scripts/smoke_test.py`
  - `tests/api/test_cors.py`, `tests/unit/test_phase8_router_adapter.py`
  - `reports/PHASE_LOG.md`
- **Work completed:**
  - Documented the teammate router contract collection template and swap checklist in `docs/router_interface.md` and frontend integration & mandatory scientific display rules in `docs/frontend_integration.md`.
  - Created `scripts/smoke_test.py` testing all 14 valid/invalid checks against a live FastAPI server.
  - Verified CORS origin enforcement (`http://localhost:3000`, `http://localhost:5173` allowed; disallowed origins rejected) and router adapter mode switching (`mock` vs `real` stub).
- **Tests executed & actual results:**
  - `AquaCompute\.venv\Scripts\python.exe -m pytest AquaCompute\tests\api\test_cors.py AquaCompute\tests\unit\test_phase8_router_adapter.py -v`: **2 passed, 0 failed, 0 skipped**.
  - Live `uvicorn` + `scripts\smoke_test.py --base-url http://127.0.0.1:8010`: **14/14 checks PASS, 0 failures**.
- **Known issues and blockers:** Real router integration pending teammate completion of `docs/router_interface.md`.
- **Next phase:** Phase 9 — Testing and debugging.

---

## Phase 9: Testing and debugging
- **Status:** COMPLETE
- **Files created or modified:**
  - `tests/e2e/test_e2e_workflow.py`
  - `scripts/rebuild_pipeline.py`
  - `docs/examples/*.json` (refreshed after full pipeline rebuild)
  - `reports/PHASE_LOG.md`
- **Work completed:**
  - Implemented `tests/e2e/test_e2e_workflow.py` covering the full 12-part E2E flow (health, options, valid prediction, energy estimate, 422 invalid inputs with no prediction, `SC004` illustrative & `SC001` unconfirmed real water accounting, GPU-only boundary rejection, Bhubaneswar AWARE lookup, refusal of unconfirmed water characterization, combined endpoint with all sections & with model module disabled, and mock router).
  - Implemented `scripts/rebuild_pipeline.py` rebuilding manifest verification, `node_sessions.parquet`, EDA, LOSO evaluation/training, and OpenAPI export end-to-end (`24.55s` total).
  - Measured backend startup time: `1330.4 ms` (~1.33 s); verified `git status` contains zero data or model artefacts.
- **Tests executed & actual results:**
  - `AquaCompute\.venv\Scripts\python.exe AquaCompute\scripts\rebuild_pipeline.py`: exited 0 (`24.55s`).
  - `AquaCompute\.venv\Scripts\python.exe -m pytest AquaCompute\tests -v`: **53 passed, 0 failed, 0 skipped** (`21.54s`).
- **Known issues and blockers:** None for backend/ML; API/E2E tests require unsandboxed execution on Windows due to loopback socket restrictions in the sandbox.
- **Next phase:** Phase 10 — Demonstration readiness.

---

## Phase 10: Demonstration readiness
- **Status:** COMPLETE
- **Files created or modified:**
  - `README.md`
  - `docs/DEMO_SCRIPT.md`, `docs/known_issues.md`, `docs/LICENSE_DECISIONS.md`
  - `reports/model_card.md`, `reports/data_card.md`, `reports/FINAL_REPORT.md`, `reports/PHASE_LOG.md`
- **Work completed:**
  - Finalised `README.md` with PowerShell setup, `AQUACOMPUTE_DATA_DIR`, run/rebuild/test commands, architecture, contract version `1.0`, citations (`10.6084/m9.figshare.31654879`, `10.5281/zenodo.15133241`), and limitations.
  - Created `docs/DEMO_SCRIPT.md` using real captured responses across supported, unsupported (`422`), illustrative (`SC004`), unconfirmed (`SC001`), AWARE Bhubaneswar (`45858` / `5.66`), and combined endpoints, plus exact talking points for all limitations.
  - Created `reports/model_card.md`, `reports/data_card.md`, `docs/known_issues.md`, `docs/LICENSE_DECISIONS.md` (all artefacts marked `'not yet decided'`), and `reports/FINAL_REPORT.md`.
- **Tests executed & actual results:**
  - Final verification run on `tests/` and `git status` / `git log` executed at Phase 10 close.
- **Known issues and blockers:** Real router and frontend teammate integrations remain outside this repo until teammate contracts/code are connected (`AQUACOMPUTE_ROUTER_MODE=mock`).
- **Next phase:** None (MVP complete).

---

## Final Scientific Validation and Correction Audit
- **Status:** COMPLETE
- **Files created or modified:**
  - `ml/training/train.py`, `reports/phase3_model_evaluation.md`, `reports/model_card.md`, `reports/FINAL_REPORT.md`
  - `app/services/prediction_service.py`, `app/services/energy_service.py`, `app/services/aware_service.py`
  - `README.md`, `docs/DEMO_SCRIPT.md`, `docs/frontend_integration.md`, `docs/api_contract.md`, `docs/examples/*.json`
  - `tests/unit/test_phase6_aware.py`, `reports/PHASE_LOG.md`
- **Work completed:**
  - **ML Model-Selection & Bootstrap Audit:** Verified paired session-level bootstrap MAE differences against `gradient_boosting` (`ridge` vs `gradient_boosting`: `+205.67 W` [95% CI: `72.63, 352.46`]; `random_forest` vs `gradient_boosting`: `+230.27 W` [95% CI: `112.24, 384.69]`). Because both 95% CIs have strictly positive lower bounds (`ci_low > 0`), both simpler candidates are clearly worse than `gradient_boosting`; `gradient_boosting` remains selected under the pre-declared rule without altering OOF predictions. Documented percentile bootstrap limitations (finite-sample bias on `R²` at `n=32`, evidenced by `global_mean` point estimate `-0.065557` vs `ci_high = -0.065607`, and fold-overlap non-independence).
  - **Error-Band Terminology:** Replaced `"±665.51 W validation error band"` / `"±665.5 W"` wording across `prediction_service.py`, `energy_service.py`, `train.py`, `model_card.md`, `FINAL_REPORT.md`, `README.md`, `DEMO_SCRIPT.md`, `frontend_integration.md`, `api_contract.md`, and regenerated `docs/examples/*.json` with `"90th-percentile absolute out-of-fold error: 665.51 W"` and explicit wording that it is an empirical historical error statistic, not a prediction interval or accuracy guarantee.
  - **AWARE Service Hardening:** Added `_parse_bool_flag` (handles bool, `"True"`/`"False"`, `NaN`/blank cleanly), `_to_non_negative_cf` + runtime negative-CF rejection, and defensive Shapely `>= 2.0` `STRtree` integer-index compatibility handling (`shapely==2.2.0` pinned).
  - **Regression Tests:** Added 3 targeted tests in `tests/unit/test_phase6_aware.py` covering blank/`"False"`/`"True"` arithmetic-mean flags, negative CF rejection at load and runtime, and Shapely `STRtree` integer-index compatibility alongside existing Bhubaneswar, characterization, and missing-CF tests.
- **Tests executed & actual results:**
  - `AquaCompute\.venv\Scripts\python.exe AquaCompute\scripts\rebuild_pipeline.py`: exited 0 (`24.45 s`).
  - `AquaCompute\.venv\Scripts\python.exe AquaCompute\scripts\generate_examples.py`: exited 0 (`11` real API example files regenerated).
  - `AquaCompute\.venv\Scripts\python.exe -m pytest AquaCompute\tests -v`: **56 passed, 0 failed, 0 skipped** (`22.57 s`).
- **Known issues and blockers:** Router teammate contract (`docs/router_interface.md`) and frontend integration remain external/pending (`AQUACOMPUTE_ROUTER_MODE=mock`).

---

## Final Evaluation Code Audit (`ml/evaluation/evaluate.py`)
- **Status:** COMPLETE
- **Files created or modified:**
  - `ml/evaluation/evaluate.py`, `ml/training/train.py`
  - `reports/phase3_model_evaluation.md`, `reports/model_card.md`, `reports/FINAL_REPORT.md`, `reports/PHASE_LOG.md`
  - `tests/unit/test_phase3_model_and_validation.py`
- **Work completed:**
  - **Index alignment fix & regression test:** Reset DataFrame indices (`df = df.reset_index(drop=True)`) and switched subgroup/stress-test slicing to positional NumPy indexing/masks (`np.flatnonzero`, `.iloc[mask]`) in `run_loso_cv()` and `run_stress_tests()`. Added `test_non_consecutive_dataframe_index_alignment` verifying identical OOF predictions, subgroup breakdowns, and stress-test outputs across consecutive, non-consecutive (`[100, 107, ...]`), and reversed (`[200, 199, ...]`) DataFrame indices.
  - **Complete paired model-selection table:** Exposed Ridge vs Gradient Boosting (`+205.67 W`, 95% CI `[72.63, 352.46]`, **clearly worse**), Random Forest vs Gradient Boosting (`+230.27 W`, 95% CI `[112.24, 384.69]`, **clearly worse**), and Group Mean vs Gradient Boosting (`+496.83 W`, 95% CI `[371.90, 622.50]`, **clearly worse**) in `reports/phase3_model_evaluation.md`, `reports/model_card.md`, and `reports/FINAL_REPORT.md`. `gradient_boosting` remains selected under the pre-declared rule.
  - **Bootstrap & multiplicity documentation:** Documented that bootstrap CIs resample fixed OOF predictions without model retraining (conditional on fixed OOF predictions), that treating 32 predominantly OFAT sessions as exchangeable bootstrap units is an approximation, that multiple paired comparisons are unadjusted for multiplicity, and that intervals are not universal generalisation guarantees.
- **Tests executed & actual results:**
  - `AquaCompute\.venv\Scripts\python.exe AquaCompute\scripts\rebuild_pipeline.py`: exited 0 (`24.84 s`).
  - `AquaCompute\.venv\Scripts\python.exe -m pytest AquaCompute\tests -v`: **57 passed, 0 failed, 0 skipped**.
- **Known issues and blockers:** External router contract and frontend integration remain pending (`AQUACOMPUTE_ROUTER_MODE=mock`).
