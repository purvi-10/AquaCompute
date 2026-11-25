# AquaCompute Confirmed Workload Feature Definitions

All features below are strictly pre-execution configuration parameters verified from `Node_Dataset` filenames and README documentation.

| Field | Type | Required For | Allowed / Observed Values | Nullability & Notes |
|---|---|---|---|---|
| `hardware` | string (categorical) | all tasks | `H100`, `B200` | Required; 8-GPU node SKU |
| `task` | string (categorical) | all tasks | `image_generation`, `llm_text_generation` | Required |
| `model_size_level` | string (categorical) | all tasks | `image_generation`: `128`, `256`, `512`; `llm_text_generation`: `1B`, `3B`, `8B` | Required; diffusion base-channel level or LLM size tag from filename (no `.txt` parameter counts used) |
| `batch_size` | integer | all tasks | `image_generation`: `128..512` (`128, 256, 512`); `llm_text_generation`: `2..32` (`2, 16, 32`) | Required |
| `image_size` | integer | `image_generation` | `H100`: `16..64` (`16, 32, 64`); `B200`: `32..128` (`32, 64, 128`) | Required for `image_generation`; `null` for `llm_text_generation` |
| `sequence_length` | integer | `llm_text_generation` | `1024..4096` (`1024, 2048, 4096`) | Required for `llm_text_generation`; `null` for `image_generation` |
| `zero_stage` | string (categorical) | `llm_text_generation` | `z1`, `z2`, `z3` | Required for `llm_text_generation`; `null` for `image_generation` |

## Excluded / Unverifiable Fields
- `optimizer`: Not reported for `Node_Dataset`; left `null` and excluded from modelling.
- Parameter counts from `.txt` notes: Excluded (inconsistent `128 -> 107M` vs `128 -> 1.7B` note in H100 folder).
- Runtime telemetry (`gpu*_utilization_percent`, `gpu*_mem_*`, `gpu*_temp_C`, `cpu_*`): Excluded to prevent target leakage.
