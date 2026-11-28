# Licence & Redistribution Decisions

> **Note:** No legal conclusions are made here. Distribution status for each artefact is recorded for project governance prior to any public release or redistribution.

| Artefact | Upstream Licence / Provenance | Current Handling in Repo | Redistribution / Licensing Decision |
|---|---|---|---|
| `High-resolution-AI-Data-Center-Training-Workloads-Dataset_FigShare.zip` (raw workload CSVs) | Listed as **CC BY-NC-ND 4.0** (DOI `10.6084/m9.figshare.31654879`) | Stored externally at `AQUACOMPUTE_DATA_DIR/raw`; read-only; never committed | **not yet decided** |
| `node_sessions.parquet` (processed session table) | Derived from CC BY-NC-ND 4.0 workload dataset | Stored externally at `AQUACOMPUTE_DATA_DIR/processed`; gitignored | **not yet decided** |
| `models/gpu_power_model.joblib` & `models/gpu_power_model_metadata.json` | Trained on `Node_Dataset` (CC BY-NC-ND 4.0) | Stored locally in `models/`; gitignored; never committed | **not yet decided** |
| `AWARE20_Native_CFs.xlsx`, `AWARE20_Subnational_Resolution.xlsx`, `AWARE20_Native_CFs_geospatial.gpkg` | AWARE 2.0 (DOI `10.5281/zenodo.15133241`), listed as CC BY 4.0 | Stored externally at `AQUACOMPUTE_DATA_DIR/raw`; gitignored | **not yet decided** |
| `infrastructure_water_factors (3).csv` & `Operator_Reported_PUE_WUE_2024_2025.xlsx` | Compiled from operator sustainability disclosures / Zenodo compilation | Stored externally at `AQUACOMPUTE_DATA_DIR/raw`; never committed | **not yet decided** |
| AquaCompute backend source code (`app/`, `ml/`, `scripts/`, `tests/`, `docs/`) | Project original code | Tracked on local branch `dev/backend-mvp` | **not yet decided** |
