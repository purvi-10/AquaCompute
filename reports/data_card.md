# AquaCompute Data Card

## 1. AI Training Workloads Dataset (Primary & Secondary)
- **Source:** High-resolution AI Data Center Training Workloads Dataset (FigShare DOI `10.6084/m9.figshare.31654879`), stored read-only at `C:\AquaComputeData\raw\High-resolution-AI-Data-Center-Training-Workloads-Dataset_FigShare.zip`.
- **Licence:** CC BY-NC-ND 4.0 (not redistributed or committed to Git).
- **Inventory & Deduplication:** 95 raw CSV paths (`42` Node, `53` Single_Machine); `23` byte-identical duplicates removed using lexicographically first canonical SHA-256 paths; **72 unique sessions** (`32` `Node_Dataset`, `40` `Single_Machine_Dataset`).
- **Dataset Separation:**
  - `Node_Dataset` (32 unique sessions, 8-GPU `H100` & `B200`, 45,000 rows/session at ~20 ms, ~900 s duration) is the **sole training source**, stored as `C:\AquaComputeData\processed\node_sessions.parquet`.
  - `Single_Machine_Dataset` (40 unique sessions, consumer RTX 3060, `latin-1`, HWiNFO footers) was inspected separately and never used for training.
- **Data Quality:** `cpu_power_W` and `cpu_temp_C` are 100% empty across all 32 Node sessions; 0 GPU power nulls; 0 duplicate timestamps; 1 gap > 1.0 s (`2.7709 s` in `NODE_010`).

## 2. Infrastructure Water & Energy Factors
- **Source:** `infrastructure_water_factors (3).csv` (4 rows: `SC001`–`SC004`). `Operator_Reported_PUE_WUE_2024_2025.xlsx` is source verification only and never used in runtime calculations.
- **Contents:** `SC001`–`SC003` are FY24 Microsoft Americas/Virginia/Arizona published factors with `WUE_metric_type="unconfirmed"` and `grid_WCF_L_per_kWh=null`; `SC004` is an explicit `illustrative` demo scenario (`WUE=0.8`, `PUE=1.2`, `WCF=1.5`). No Indian infrastructure data exists in this file.

## 3. AWARE 2.0 Characterization Factors
- **Source:** Seitfudem et al. (2025), Zenodo DOI `10.5281/zenodo.15133241` (`CC BY 4.0`).
- **Files:** `AWARE20_Native_CFs_geospatial.gpkg` (`EPSG:4326`, FID `Basin_ID`, `11,661` polygons, `2,255` null-CF polygons), `AWARE20_Native_CFs.xlsx` (`native_CFs`: `9,406` basins, all matching GPKG), `AWARE20_Subnational_Resolution.xlsx` (`CFs_unspecified`: `3,652` rows including `36` Indian regions; `'NotDefined'` converted to `null`).
- **Demonstration Point:** Bhubaneswar (`lat=20.296, lon=85.825`) resolves to `Basin_ID=45858` with `annual_unspecified=5.66 m3 world-eq/m3`.
