# Phase 2 Leakage Register (Node_Dataset)

Every raw column in the 61-column `Node_Dataset` schema is classified below.
Only pre-execution configuration features verified from file paths/documentation enter the ML feature matrix.

| Raw Column | Classification | Reason |
|---|---|---|
| `timestamp` | `excluded_timing_only` | Used only to compute hold-forward time weights dt in target calculation. Never used as a model feature. |
| `cpu_utilization_percent` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `cpu_freq_MHz` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `cpu_power_W` | `excluded_empty_and_runtime` | 100% null across all 32 Node sessions and runtime telemetry. |
| `cpu_temp_C` | `excluded_empty_and_runtime` | 100% null across all 32 Node sessions and runtime telemetry. |
| `gpu0_utilization_percent` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu0_mem_utilization` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu0_Power_TDP` | `excluded_telemetry_table_column` | Recorded in telemetry CSVs at runtime; hardware specification is represented by pre-execution 'hardware' category (H100 / B200). |
| `gpu0_mem_used_MB` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu0_mem_total_MB` | `excluded_telemetry_table_column` | Recorded in telemetry CSVs at runtime; hardware specification is represented by pre-execution 'hardware' category (H100 / B200). |
| `gpu0_power_W` | `target_component` | Summed across GPU 0..7 and time-weighted to form session target mean_gpu_power_w. Never used as a feature. |
| `gpu0_temp_C` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu1_utilization_percent` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu1_mem_utilization` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu1_Power_TDP` | `excluded_telemetry_table_column` | Recorded in telemetry CSVs at runtime; hardware specification is represented by pre-execution 'hardware' category (H100 / B200). |
| `gpu1_mem_used_MB` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu1_mem_total_MB` | `excluded_telemetry_table_column` | Recorded in telemetry CSVs at runtime; hardware specification is represented by pre-execution 'hardware' category (H100 / B200). |
| `gpu1_power_W` | `target_component` | Summed across GPU 0..7 and time-weighted to form session target mean_gpu_power_w. Never used as a feature. |
| `gpu1_temp_C` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu2_utilization_percent` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu2_mem_utilization` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu2_Power_TDP` | `excluded_telemetry_table_column` | Recorded in telemetry CSVs at runtime; hardware specification is represented by pre-execution 'hardware' category (H100 / B200). |
| `gpu2_mem_used_MB` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu2_mem_total_MB` | `excluded_telemetry_table_column` | Recorded in telemetry CSVs at runtime; hardware specification is represented by pre-execution 'hardware' category (H100 / B200). |
| `gpu2_power_W` | `target_component` | Summed across GPU 0..7 and time-weighted to form session target mean_gpu_power_w. Never used as a feature. |
| `gpu2_temp_C` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu3_utilization_percent` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu3_mem_utilization` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu3_Power_TDP` | `excluded_telemetry_table_column` | Recorded in telemetry CSVs at runtime; hardware specification is represented by pre-execution 'hardware' category (H100 / B200). |
| `gpu3_mem_used_MB` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu3_mem_total_MB` | `excluded_telemetry_table_column` | Recorded in telemetry CSVs at runtime; hardware specification is represented by pre-execution 'hardware' category (H100 / B200). |
| `gpu3_power_W` | `target_component` | Summed across GPU 0..7 and time-weighted to form session target mean_gpu_power_w. Never used as a feature. |
| `gpu3_temp_C` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu4_utilization_percent` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu4_mem_utilization` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu4_Power_TDP` | `excluded_telemetry_table_column` | Recorded in telemetry CSVs at runtime; hardware specification is represented by pre-execution 'hardware' category (H100 / B200). |
| `gpu4_mem_used_MB` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu4_mem_total_MB` | `excluded_telemetry_table_column` | Recorded in telemetry CSVs at runtime; hardware specification is represented by pre-execution 'hardware' category (H100 / B200). |
| `gpu4_power_W` | `target_component` | Summed across GPU 0..7 and time-weighted to form session target mean_gpu_power_w. Never used as a feature. |
| `gpu4_temp_C` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu5_utilization_percent` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu5_mem_utilization` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu5_Power_TDP` | `excluded_telemetry_table_column` | Recorded in telemetry CSVs at runtime; hardware specification is represented by pre-execution 'hardware' category (H100 / B200). |
| `gpu5_mem_used_MB` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu5_mem_total_MB` | `excluded_telemetry_table_column` | Recorded in telemetry CSVs at runtime; hardware specification is represented by pre-execution 'hardware' category (H100 / B200). |
| `gpu5_power_W` | `target_component` | Summed across GPU 0..7 and time-weighted to form session target mean_gpu_power_w. Never used as a feature. |
| `gpu5_temp_C` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu6_utilization_percent` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu6_mem_utilization` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu6_Power_TDP` | `excluded_telemetry_table_column` | Recorded in telemetry CSVs at runtime; hardware specification is represented by pre-execution 'hardware' category (H100 / B200). |
| `gpu6_mem_used_MB` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu6_mem_total_MB` | `excluded_telemetry_table_column` | Recorded in telemetry CSVs at runtime; hardware specification is represented by pre-execution 'hardware' category (H100 / B200). |
| `gpu6_power_W` | `target_component` | Summed across GPU 0..7 and time-weighted to form session target mean_gpu_power_w. Never used as a feature. |
| `gpu6_temp_C` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu7_utilization_percent` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu7_mem_utilization` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu7_Power_TDP` | `excluded_telemetry_table_column` | Recorded in telemetry CSVs at runtime; hardware specification is represented by pre-execution 'hardware' category (H100 / B200). |
| `gpu7_mem_used_MB` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |
| `gpu7_mem_total_MB` | `excluded_telemetry_table_column` | Recorded in telemetry CSVs at runtime; hardware specification is represented by pre-execution 'hardware' category (H100 / B200). |
| `gpu7_power_W` | `target_component` | Summed across GPU 0..7 and time-weighted to form session target mean_gpu_power_w. Never used as a feature. |
| `gpu7_temp_C` | `excluded_runtime_telemetry` | Runtime telemetry (utilisation, memory usage, temperature, CPU frequency) unavailable before job execution; using it would cause target leakage. |

## Verified Pre-Execution Features (Filename & Dataset Documentation)

| Field | Role | Source |
|---|---|---|
| `hardware` | model_feature | Verified from filename (`H100` or `B200`) |
| `task` | model_feature | Verified from filename/folder (`image_generation` or `llm_text_generation`) |
| `model_size_level` | model_feature | Verified from filename (`128`, `256`, `512` for diffusion; `1B`, `3B`, `8B` for LLM). `.txt` parameter counts excluded per scientific rules. |
| `batch_size` | model_feature | Verified from filename (`BatchSize*`) |
| `image_size` | model_feature | Verified from filename (`ImageSize*` for `image_generation`; null for `llm_text_generation`) |
| `sequence_length` | model_feature | Verified from filename (`SeqLength*` for `llm_text_generation`; null for `image_generation`) |
| `zero_stage` | model_feature | Verified from filename (`Deepspeedds_z*` -> `z1`/`z2`/`z3` for `llm_text_generation`; null for `image_generation`) |
| `gpu_count` | metadata_constant | Always 8 across all 32 Node sessions; constant, not needed as predictor |
| `model_family` | metadata_redundant_with_task | 1-to-1 with `task` (`diffusion` <-> `image_generation`, `llama` <-> `llm_text_generation`) |
| `optimizer` | excluded_unverifiable | Not specified in Node_Dataset filenames or documentation; left null and unused |
