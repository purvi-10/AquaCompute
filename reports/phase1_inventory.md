# Phase 1 Dataset Inventory & Audit Comparison

Generated read-only from `AQUACOMPUTE_DATA_DIR/raw`.

## 1. Raw Assets Manifest

| asset_name | relative_to_raw | size_bytes | sha256 |
| --- | --- | --- | --- |
| workload_zip | High-resolution-AI-Data-Center-Training-Workloads-Dataset_FigShare.zip | 209685111 | c0ccebea568612f5445b70c3baa7ce659935a949e5cc8f345a0af907739fa6f3 |
| infrastructure_csv | infrastructure_water_factors (3).csv | 6151 | b9644753136bad0da13991684f23d042c76e830cca21867c434036d225c9d447 |
| operator_pue_wue_xlsx | Operator_Reported_PUE_WUE_2024_2025.xlsx | 22696 | 244c0e4b4dce5938ef769c2aab7b08c3f961ab69f2d23dba2f64e39b1a6e9fcf |
| aware_native_xlsx | AWARE20_Native_CFs.xlsx | 4448155 | ca68e65e82bfc270b5478f9cc7d0ba54eba44d26b5a50dd148e057cb216836dd |
| aware_subnational_xlsx | AWARE20_Subnational_Resolution.xlsx | 3400966 | f20bb6782d0a9171e5d9b0b075599bf814c3e90a569ca51ba219255b78af61b7 |
| aware_gpkg | AWARE20_Native_CFs_geospatial.gpkg | 5337088 | fef8f3d2761bf6c87a1173b00393747a89654b6cce5b42de9ef94b0247aa6bb8 |

## 2. Workload Dataset Deduplication Summary

- Total workload CSV paths inspected: **95** (`Node_Dataset`: 42, `Single_Machine_Dataset`: 53)
- Byte-identical duplicates removed: **23** (canonical rule: lexicographically first relative path per SHA-256)
- Unique sessions: **72** (`Node_Dataset`: 32, `Single_Machine_Dataset`: 40)
- Separation rule verified: `Node_Dataset` (primary) and `Single_Machine_Dataset` (secondary) are inspected separately and never combined; infrastructure and AWARE tables are excluded from all ML tables.

## 3. Node_Dataset Inspection (Primary Training Source — 8-GPU H100/B200)

- Unique sessions: **32**
- Distinct column schemas across sessions: **1** (61 columns)
- Always-empty columns across all 32 sessions: `['cpu_power_W', 'cpu_temp_C']`
- GPU power columns: `['gpu0_power_W', 'gpu1_power_W', 'gpu2_power_W', 'gpu3_power_W', 'gpu4_power_W', 'gpu5_power_W', 'gpu6_power_W', 'gpu7_power_W']` (units: Watts, `W`)
- Row count range: min=45000, median=45000, max=45000
- Median sampling interval across sessions: min=0.0200s, max=0.0200s
- Maximum sampling interval observed: 2.7709s
- Total duplicate timestamps across all 32 sessions: 0
- Total negative dt across all 32 sessions: 0
- Total gaps > 1s across all 32 sessions: 1
- Total nulls in `gpu0..7_power_W`: 0
- Min / Max single-GPU power observed: 114.50 W / 1069.53 W
- Implausible readings (<0 W or >1500 W): neg=0, >1500W=0
- Summed GPU power change fraction between consecutive rows: min=0.7726, median=0.8213, max=0.8722

### Per-Session Node Summary

| session_id | canonical_path | rows | cols | ts_start | ts_end | duration_s | ts_na | dup_ts | neg_dt | median_dt_s | max_dt_s | gaps_over_1s | gpu_nulls | gpu_min_w | gpu_max_w | implausible_neg | implausible_high_gt1500w | power_change_count | power_change_frac |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NODE_001 | Node_Dataset/Image Generation Diffusion Models/B200/Batch_size_impact/Image_generation_B200_8GPU_Node_ModelSize128_ImageSize32_BatchSize128.csv | 45000 | 61 | 2025-09-17 14:18:31.396487 | 2025-09-17 14:33:31.376468 | 899.98 | 0 | 0 | 0 | 0.019999 | 0.114051 | 0 | 0 | 187.584 | 599.122 | 0 | 0 | 37616 | 0.8359 |
| NODE_002 | Node_Dataset/Image Generation Diffusion Models/B200/Batch_size_impact/Image_generation_B200_8GPU_Node_ModelSize128_ImageSize32_BatchSize256.csv | 45000 | 61 | 2025-09-17 14:37:04.686715 | 2025-09-17 14:52:04.666669 | 899.98 | 0 | 0 | 0 | 0.019999 | 0.101307 | 0 | 0 | 188.145 | 756.545 | 0 | 0 | 36045 | 0.801 |
| NODE_003 | Node_Dataset/Image Generation Diffusion Models/B200/Batch_size_impact/Image_generation_B200_8GPU_Node_ModelSize128_ImageSize32_BatchSize512.csv | 45000 | 61 | 2025-09-17 14:54:01.065180 | 2025-09-17 15:09:01.045033 | 899.98 | 0 | 0 | 0 | 0.019999 | 0.106639 | 0 | 0 | 187.923 | 756.907 | 0 | 0 | 36964 | 0.8214 |
| NODE_004 | Node_Dataset/Image Generation Diffusion Models/B200/Image_size_impact/Image_generation_B200_8GPU_Node_ModelSize128_ImageSize128_BatchSize128.csv | 45000 | 61 | 2025-09-17 16:12:50.133693 | 2025-09-17 16:27:50.113637 | 899.98 | 0 | 0 | 0 | 0.019999 | 0.116689 | 0 | 0 | 192.57 | 751.814 | 0 | 0 | 36502 | 0.8112 |
| NODE_005 | Node_Dataset/Image Generation Diffusion Models/B200/Image_size_impact/Image_generation_B200_8GPU_Node_ModelSize128_ImageSize64_BatchSize128.csv | 45000 | 61 | 2025-09-17 15:49:26.915567 | 2025-09-17 16:04:26.895528 | 899.98 | 0 | 0 | 0 | 0.019999 | 0.106497 | 0 | 0 | 189.387 | 853.755 | 0 | 0 | 37072 | 0.8238 |
| NODE_006 | Node_Dataset/Image Generation Diffusion Models/B200/Model_size_impact/Image_generation_B200_8GPU_Node_ModelSize256_ImageSize32_BatchSize128.csv | 45000 | 61 | 2025-09-17 15:11:33.656895 | 2025-09-17 15:26:33.636899 | 899.98 | 0 | 0 | 0 | 0.019999 | 0.090967 | 0 | 0 | 188.077 | 770.887 | 0 | 0 | 36806 | 0.8179 |
| NODE_007 | Node_Dataset/Image Generation Diffusion Models/B200/Model_size_impact/Image_generation_B200_8GPU_Node_ModelSize512_ImageSize32_BatchSize128.csv | 45000 | 61 | 2025-09-17 15:33:04.002491 | 2025-09-17 15:48:03.982512 | 899.98 | 0 | 0 | 0 | 0.019999 | 0.107053 | 0 | 0 | 188.111 | 1019.602 | 0 | 0 | 36164 | 0.8037 |
| NODE_008 | Node_Dataset/Image Generation Diffusion Models/H100/Batch_size_impact/Image_generation_H100_8GPU_Node_ModelSize128_ImageSize32_BatchSize128.csv | 45000 | 61 | 2025-09-16 17:37:24.574983 | 2025-09-16 17:52:24.554864 | 899.98 | 0 | 0 | 0 | 0.02 | 0.095077 | 0 | 0 | 114.873 | 474.196 | 0 | 0 | 36163 | 0.8036 |
| NODE_009 | Node_Dataset/Image Generation Diffusion Models/H100/Batch_size_impact/Image_generation_H100_8GPU_Node_ModelSize128_ImageSize32_BatchSize256.csv | 45000 | 61 | 2025-09-16 17:56:46.453658 | 2025-09-16 18:11:46.433455 | 899.98 | 0 | 0 | 0 | 0.02 | 0.092542 | 0 | 0 | 114.963 | 334.141 | 0 | 0 | 36327 | 0.8073 |
| NODE_010 | Node_Dataset/Image Generation Diffusion Models/H100/Batch_size_impact/Image_generation_H100_8GPU_Node_ModelSize128_ImageSize32_BatchSize512.csv | 45000 | 61 | 2025-09-16 18:17:10.856092 | 2025-09-16 18:32:10.835852 | 899.98 | 0 | 0 | 0 | 0.02 | 2.770877 | 1 | 0 | 114.497 | 587.317 | 0 | 0 | 35832 | 0.7963 |
| NODE_011 | Node_Dataset/Image Generation Diffusion Models/H100/Image_size_impact/Image_generation_H100_8GPU_Node_ModelSize128_ImageSize16_BatchSize128.csv | 45000 | 61 | 2025-09-16 20:36:54.925406 | 2025-09-16 20:51:54.905339 | 899.98 | 0 | 0 | 0 | 0.02 | 0.057078 | 0 | 0 | 116.939 | 317.305 | 0 | 0 | 38255 | 0.8501 |
| NODE_012 | Node_Dataset/Image Generation Diffusion Models/H100/Image_size_impact/Image_generation_H100_8GPU_Node_ModelSize128_ImageSize64_BatchSize128.csv | 45000 | 61 | 2025-09-16 20:15:26.512729 | 2025-09-16 20:30:26.492647 | 899.98 | 0 | 0 | 0 | 0.02 | 0.432859 | 0 | 0 | 117.087 | 593.171 | 0 | 0 | 38540 | 0.8565 |
| NODE_013 | Node_Dataset/Image Generation Diffusion Models/H100/Model_size_impact/Image_generation_H100_8GPU_Node_ModelSize256_ImageSize32_BatchSize128.csv | 45000 | 61 | 2025-09-16 18:35:30.106576 | 2025-09-16 18:50:30.086434 | 899.98 | 0 | 0 | 0 | 0.02 | 0.097894 | 0 | 0 | 116.314 | 570.049 | 0 | 0 | 34764 | 0.7726 |
| NODE_014 | Node_Dataset/Image Generation Diffusion Models/H100/Model_size_impact/Image_generation_H100_8GPU_Node_ModelSize512_ImageSize32_BatchSize128.csv | 45000 | 61 | 2025-09-16 18:53:29.440591 | 2025-09-16 19:08:29.420406 | 899.98 | 0 | 0 | 0 | 0.02 | 0.091735 | 0 | 0 | 117.281 | 757.604 | 0 | 0 | 38051 | 0.8456 |
| NODE_015 | Node_Dataset/Text Generation LLMs/B200/Batch_size/LLM_B200_8GPU_Node_Lamma8B_SeqLength2048_Deepspeedds_z3_BatchSize16.csv | 45000 | 61 | 2025-09-22 02:23:02.876169 | 2025-09-22 02:38:02.856322 | 899.98 | 0 | 0 | 0 | 0.019999 | 0.136973 | 0 | 0 | 189.562 | 1031.889 | 0 | 0 | 37155 | 0.8257 |
| NODE_016 | Node_Dataset/Text Generation LLMs/B200/Batch_size/LLM_B200_8GPU_Node_Lamma8B_SeqLength2048_Deepspeedds_z3_BatchSize2.csv | 45000 | 61 | 2025-09-22 02:05:42.531081 | 2025-09-22 02:20:42.511236 | 899.98 | 0 | 0 | 0 | 0.019999 | 0.122029 | 0 | 0 | 188.876 | 497.256 | 0 | 0 | 38357 | 0.8524 |
| NODE_017 | Node_Dataset/Text Generation LLMs/B200/Batch_size/LLM_B200_8GPU_Node_Lamma8B_SeqLength2048_Deepspeedds_z3_BatchSize32.csv | 45000 | 61 | 2025-09-22 02:40:39.358000 | 2025-09-22 02:55:39.337990 | 899.98 | 0 | 0 | 0 | 0.019999 | 0.168266 | 0 | 0 | 192.19 | 1009.146 | 0 | 0 | 36443 | 0.8099 |
| NODE_018 | Node_Dataset/Text Generation LLMs/B200/DeepSpeed_parallel_sitting/LLM_B200_8GPU_Node_Lamma8B_SeqLength2048_Deepspeedds_z1_BatchSize16.csv | 45000 | 61 | 2025-09-22 03:16:11.878816 | 2025-09-22 03:31:11.858794 | 899.98 | 0 | 0 | 0 | 0.019999 | 0.318058 | 0 | 0 | 188.693 | 1006.487 | 0 | 0 | 37568 | 0.8349 |
| NODE_019 | Node_Dataset/Text Generation LLMs/B200/DeepSpeed_parallel_sitting/LLM_B200_8GPU_Node_Lamma8B_SeqLength2048_Deepspeedds_z2_BatchSize16.csv | 45000 | 61 | 2025-09-22 02:58:53.029387 | 2025-09-22 03:13:53.009375 | 899.98 | 0 | 0 | 0 | 0.019999 | 0.162518 | 0 | 0 | 189.834 | 1056.889 | 0 | 0 | 37482 | 0.833 |
| NODE_020 | Node_Dataset/Text Generation LLMs/B200/Model_Size/LLM_B200_8GPU_Node_Lamma1B_SeqLength2048_Deepspeedds_z3_BatchSize16.csv | 45000 | 61 | 2025-09-22 04:25:29.822777 | 2025-09-22 04:40:29.802658 | 899.98 | 0 | 0 | 0 | 0.019999 | 0.122128 | 0 | 0 | 189.215 | 746.491 | 0 | 0 | 36552 | 0.8123 |
| NODE_021 | Node_Dataset/Text Generation LLMs/B200/Model_Size/LLM_B200_8GPU_Node_Lamma3B_SeqLength2048_Deepspeedds_z3_BatchSize16.csv | 45000 | 61 | 2025-09-22 04:07:40.945605 | 2025-09-22 04:22:40.925716 | 899.98 | 0 | 0 | 0 | 0.019999 | 0.137585 | 0 | 0 | 189.87 | 881.204 | 0 | 0 | 36939 | 0.8209 |
| NODE_022 | Node_Dataset/Text Generation LLMs/B200/Sequance_length_cut/LLM_B200_8GPU_Node_Lamma8B_SeqLength1024_Deepspeedds_z3_BatchSize16.csv | 45000 | 61 | 2025-09-22 03:33:40.819667 | 2025-09-22 03:48:40.799600 | 899.98 | 0 | 0 | 0 | 0.019999 | 0.165049 | 0 | 0 | 190.874 | 1037.465 | 0 | 0 | 36677 | 0.8151 |
| NODE_023 | Node_Dataset/Text Generation LLMs/B200/Sequance_length_cut/LLM_B200_8GPU_Node_Lamma8B_SeqLength4096_Deepspeedds_z3_BatchSize16.csv | 45000 | 61 | 2025-09-22 03:50:32.787536 | 2025-09-22 04:05:32.767553 | 899.98 | 0 | 0 | 0 | 0.019999 | 0.146787 | 0 | 0 | 190.731 | 1069.529 | 0 | 0 | 36947 | 0.8211 |
| NODE_024 | Node_Dataset/Text Generation LLMs/H100/Batch_size/LLM_H100_8GPU_Node_Lamma8B_SeqLength2048_Deepspeedds_z3_BatchSize16.csv | 45000 | 61 | 2025-09-20 12:52:20.302184 | 2025-09-20 13:07:20.282116 | 899.98 | 0 | 0 | 0 | 0.02 | 0.077083 | 0 | 0 | 120.082 | 725.676 | 0 | 0 | 36565 | 0.8126 |
| NODE_025 | Node_Dataset/Text Generation LLMs/H100/Batch_size/LLM_H100_8GPU_Node_Lamma8B_SeqLength2048_Deepspeedds_z3_BatchSize2.csv | 45000 | 61 | 2025-09-20 12:15:03.217126 | 2025-09-20 12:30:03.197075 | 899.98 | 0 | 0 | 0 | 0.02 | 0.072411 | 0 | 0 | 117.357 | 465.504 | 0 | 0 | 39248 | 0.8722 |
| NODE_026 | Node_Dataset/Text Generation LLMs/H100/Batch_size/LLM_H100_8GPU_Node_Lamma8B_SeqLength2048_Deepspeedds_z3_BatchSize32.csv | 45000 | 61 | 2025-09-20 13:16:04.351842 | 2025-09-20 13:31:04.331802 | 899.98 | 0 | 0 | 0 | 0.02 | 0.088301 | 0 | 0 | 122.416 | 914.096 | 0 | 0 | 35866 | 0.797 |
| NODE_027 | Node_Dataset/Text Generation LLMs/H100/DeepSpeed_parallel_sitting/LLM_H100_8GPU_Node_Lamma8B_SeqLength2048_Deepspeedds_z1_BatchSize16.csv | 45000 | 61 | 2025-09-20 20:14:41.234484 | 2025-09-20 20:29:41.214496 | 899.98 | 0 | 0 | 0 | 0.02 | 0.157533 | 0 | 0 | 119.348 | 771.537 | 0 | 0 | 36878 | 0.8195 |
| NODE_028 | Node_Dataset/Text Generation LLMs/H100/DeepSpeed_parallel_sitting/LLM_H100_8GPU_Node_Lamma8B_SeqLength2048_Deepspeedds_z2_BatchSize16.csv | 45000 | 61 | 2025-09-20 13:34:06.189698 | 2025-09-20 13:49:06.169604 | 899.98 | 0 | 0 | 0 | 0.02 | 0.188876 | 0 | 0 | 119.705 | 812.037 | 0 | 0 | 38258 | 0.8502 |
| NODE_029 | Node_Dataset/Text Generation LLMs/H100/Model_Size/LLM_H100_8GPU_Node_Lamma1B_SeqLength2048_Deepspeedds_z3_BatchSize16.csv | 45000 | 61 | 2025-09-20 19:52:49.813955 | 2025-09-20 20:07:49.793873 | 899.98 | 0 | 0 | 0 | 0.02 | 0.119894 | 0 | 0 | 118.234 | 654.09 | 0 | 0 | 37039 | 0.8231 |
| NODE_030 | Node_Dataset/Text Generation LLMs/H100/Model_Size/LLM_H100_8GPU_Node_Lamma3B_SeqLength2048_Deepspeedds_z3_BatchSize16.csv | 45000 | 61 | 2025-09-20 19:36:09.669766 | 2025-09-20 19:51:09.649771 | 899.98 | 0 | 0 | 0 | 0.02 | 0.121585 | 0 | 0 | 118.664 | 765.922 | 0 | 0 | 38123 | 0.8472 |
| NODE_031 | Node_Dataset/Text Generation LLMs/H100/Sequance_length_cut/LLM_H100_8GPU_Node_Lamma8B_SeqLength1024_Deepspeedds_z3_BatchSize16.csv | 45000 | 61 | 2025-09-20 14:06:31.018336 | 2025-09-20 14:21:30.998245 | 899.98 | 0 | 0 | 0 | 0.02 | 0.071235 | 0 | 0 | 119.18 | 771.958 | 0 | 0 | 37873 | 0.8416 |
| NODE_032 | Node_Dataset/Text Generation LLMs/H100/Sequance_length_cut/LLM_H100_8GPU_Node_Lamma8B_SeqLength4096_Deepspeedds_z3_BatchSize16.csv | 45000 | 61 | 2025-09-20 14:26:03.801239 | 2025-09-20 14:41:03.781151 | 899.98 | 0 | 0 | 0 | 0.02 | 0.119873 | 0 | 0 | 120.136 | 739.971 | 0 | 0 | 37309 | 0.8291 |

## 4. Single_Machine_Dataset Inspection (Secondary Only — Never Merged with Node)

- Unique sessions: **40**
- Encoding: `latin-1`; files contain HWiNFO-style metadata/footer rows and mixed date formats (`DD.MM.YYYY`, etc.).
- Observed timestamp date formats across data rows: `{'DD.MM.YYYY': 403254}`
- Data row counts: min=9918, median=10089, max=10187
- Footer/non-timestamp lines per file: min=2, max=2

## 5. Infrastructure Water Factors CSV Inspection

- File: `C:\AquaComputeData\raw\infrastructure_water_factors (3).csv`
- Shape: (4, 16)
- Columns & dtypes: `{'scenario_id': 'str', 'location': 'str', 'country': 'str', 'basin_id': 'float64', 'WUE_L_per_kWh': 'float64', 'WUE_metric_type': 'str', 'PUE': 'float64', 'grid_WCF_L_per_kWh': 'float64', 'factor_year': 'float64', 'WUE_source': 'str', 'PUE_source': 'str', 'WCF_source': 'str', 'geographic_scope': 'str', 'measurement_boundary': 'str', 'data_status': 'str', 'notes': 'str'}`
- Null counts: `{'scenario_id': 0, 'location': 0, 'country': 2, 'basin_id': 4, 'WUE_L_per_kWh': 0, 'WUE_metric_type': 0, 'PUE': 0, 'grid_WCF_L_per_kWh': 3, 'factor_year': 1, 'WUE_source': 0, 'PUE_source': 0, 'WCF_source': 0, 'geographic_scope': 0, 'measurement_boundary': 0, 'data_status': 0, 'notes': 0}`
- Distinct `data_status`: `['published', 'illustrative']`
- Distinct `WUE_metric_type`: `['unconfirmed', 'illustrative_assumption']`
- Distinct `geographic_scope`: `['region', 'state', 'not applicable']`
- Distinct `measurement_boundary` count: 2

| scenario_id | location | country | WUE_L_per_kWh | WUE_metric_type | PUE | grid_WCF_L_per_kWh | factor_year | geographic_scope | data_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SC001 | Microsoft owned datacenters - Americas region (fleet average) | nan | 0.38 | unconfirmed | 1.16 | nan | 2024.0 | region | published |
| SC002 | Microsoft owned datacenters - Virginia (state-level average) | United States | 0.18 | unconfirmed | 1.14 | nan | 2024.0 | state | published |
| SC003 | Microsoft owned datacenters - Arizona (state-level average) | United States | 1.52 | unconfirmed | 1.13 | nan | 2024.0 | state | published |
| SC004 | ILLUSTRATIVE demo scenario - not a real data centre | nan | 0.8 | illustrative_assumption | 1.2 | 1.5 | nan | not applicable | illustrative |

## 6. AWARE Workbooks & GeoPackage Inspection

### AWARE20_Native_CFs.xlsx
- Sheets: `['Readme', 'native_CFs', 'native_CFs_maxdepr', '2019_all_pHWC', '2019_agri_pHWC', '2019_nonagri_pHWC']`
  - `Readme`: 29 rows, columns=['AWARE2.0 - native Characterization Factors', None, None]
  - `native_CFs`: 9406 rows, columns=['Basin_ID', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec', 'annual_unspecified', 'annual_agri', 'annual_nonagri', 'annual_unspecified_is_arithm_mean', 'annual_agri_is_arithm_mean', 'annual_nonagri_is_arithm_mean']
  - `native_CFs_maxdepr`: 9406 rows, columns=['Basin_ID', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec', 'annual_unspecified', 'annual_agri', 'annual_nonagri']
  - `2019_all_pHWC`: 9406 rows, columns=['Basin_ID', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec', 'annual_sum']
  - `2019_agri_pHWC`: 9406 rows, columns=['Basin_ID', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec', 'annual_sum']
  - `2019_nonagri_pHWC`: 9406 rows, columns=['Basin_ID', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec', 'annual_sum']
- Null counts in `native_CFs`: `{'Basin_ID': 0, 'Jan': 0, 'Feb': 0, 'Mar': 0, 'Apr': 0, 'May': 0, 'Jun': 0, 'Jul': 0, 'Aug': 0, 'Sep': 0, 'Oct': 0, 'Nov': 0, 'Dec': 0, 'annual_unspecified': 0, 'annual_agri': 0, 'annual_nonagri': 0, 'annual_unspecified_is_arithm_mean': 0, 'annual_agri_is_arithm_mean': 0, 'annual_nonagri_is_arithm_mean': 0}`

### AWARE20_Subnational_Resolution.xlsx
- Sheets: `['Readme', 'CFs_unspecified', 'CFs_agri', 'CFs_nonagri', 'pHWC_all', 'pHWC_agri', 'pHWC_nonagri']`
  - `Readme`: 32 rows, columns=['AWARE2.0 - subnational aggregations', None, None]
  - `CFs_unspecified`: 3652 rows, columns=['country', '1st_order_admin_region', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec', 'Annual']
  - `CFs_agri`: 3652 rows, columns=['country', '1st_order_admin_region', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec', 'Annual']
  - `CFs_nonagri`: 3652 rows, columns=['country', '1st_order_admin_region', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec', 'Annual']
  - `pHWC_all`: 3652 rows, columns=['country', '1st_order_admin_region', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec', 'Annual']
  - `pHWC_agri`: 3652 rows, columns=['country', '1st_order_admin_region', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec', 'Annual']
  - `pHWC_nonagri`: 3652 rows, columns=['country', '1st_order_admin_region', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec', 'Annual']
- Indian rows in `CFs_unspecified`: **36**
- `'NotDefined'` counts in `CFs_unspecified`: `{'country': 0, '1st_order_admin_region': 0, 'Jan': 168, 'Feb': 168, 'Mar': 167, 'Apr': 167, 'May': 167, 'Jun': 167, 'Jul': 167, 'Aug': 167, 'Sep': 168, 'Oct': 168, 'Nov': 168, 'Dec': 168, 'Annual': 167}`

### AWARE20_Native_CFs_geospatial.gpkg
- Layers: `[['AWARE20_Native_CFs_geospatial', 'MultiPolygon'], ['layer_styles', None]]`
- CRS: `EPSG:4326`
- FID column: `Basin_ID`
- Feature count: 11661
- Factor attributes: `['CF_Jan', 'CF_Feb', 'CF_Mar', 'CF_Apr', 'CF_May', 'CF_Jun', 'CF_Jul', 'CF_Aug', 'CF_Sep', 'CF_Oct', 'CF_Nov', 'CF_Dec', 'CF_annual_unspecified', 'CF_annual_agri', 'CF_annual_nonagri']`
- Null factor polygon counts: `{'CF_Jan': 2255, 'CF_Feb': 2255, 'CF_Mar': 2255, 'CF_Apr': 2255, 'CF_May': 2255, 'CF_Jun': 2255, 'CF_Jul': 2255, 'CF_Aug': 2255, 'CF_Sep': 2255, 'CF_Oct': 2255, 'CF_Nov': 2255, 'CF_Dec': 2255, 'CF_annual_unspecified': 2255, 'CF_annual_agri': 2255, 'CF_annual_nonagri': 2255}`
- Basin_ID agreement with Native workbook: `{'workbook_basin_col': 'Basin_ID', 'workbook_count': 9406, 'gpkg_count': 11661, 'in_both': 9406, 'only_in_workbook': [], 'only_in_workbook_count': 0, 'only_in_gpkg': [2, 3, 4, 5, 6, 7, 8, 9, 10, 11], 'only_in_gpkg_count': 2255}`

## 7. Audit comparison

| Check | Expected (Audit) | Observed | Status |
|---|---|---|---|
| Total raw CSV paths | 95 | 95 | **MATCHED** |
| Byte-identical duplicates | 23 | 23 | **MATCHED** |
| Total unique sessions | 72 | 72 | **MATCHED** |
| Unique Node_Dataset sessions | 32 | 32 | **MATCHED** |
| Unique Single_Machine_Dataset sessions | 40 | 40 | **MATCHED** |
| Rows per Node session | ~45,000 | min=45000, median=45000, max=45000 | **MATCHED** |
| Empty CPU power & CPU temp columns (Node) | entirely empty | cpu_power_W, cpu_temp_C | **MATCHED** |
