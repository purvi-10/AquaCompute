# Model Card: `aquacompute-node-gpu-power-gradient_boosting` (v1.0.0)

## Model Details
- **Model ID:** `aquacompute-node-gpu-power-gradient_boosting`
- **Version:** `1.0.0`
- **Algorithm:** Scikit-learn `Pipeline` (`ColumnTransformer` with fold-local `SimpleImputer` + `OneHotEncoder(handle_unknown="ignore")` + `StandardScaler` -> `GradientBoostingRegressor(n_estimators=100, max_depth=2, learning_rate=0.05, subsample=0.8, random_state=42)`).
- **Training Data:** 32 unique 8-GPU `Node_Dataset` sessions (`H100`: 16, `B200`: 16; `image_generation`: 14, `llm_text_generation`: 18) from FigShare DOI `10.6084/m9.figshare.31654879` (CC BY-NC-ND 4.0).
- **Target:** Time-weighted mean of summed `gpu0_power_W` .. `gpu7_power_W` per session (observed range `1396.00 W` to `5884.32 W`).
- **Features (pre-execution only):** `hardware`, `task`, `model_size_level`, `batch_size`, `image_size`, `sequence_length`, `zero_stage`.

## Intended Use & Out-of-Scope
- **Intended Use:** Estimate steady-state 8-GPU board power (`W`) and component energy (`kWh`) for supported `(H100/B200, image_generation/llm_text_generation)` configurations within observed numeric ranges.
- **Out-of-Scope:** Predicting full IT or facility energy, predicting on consumer/unseen GPUs (e.g. RTX 3060, A100), or claiming India-validated workload accuracy.

## Quantitative Evaluation (Leave-One-Session-Out CV, 32 Folds)
| Model | Pooled MAE (W) [95% CI] | RMSE (W) [95% CI] | MAPE (%) | R² |
|---|---|---|---|---|
| `global_mean` | 1153.67 [930.83, 1383.51] | 1317.27 | 40.54 | -0.0656 |
| `group_mean` | 778.45 [601.92, 964.57] | 940.84 | 24.52 | 0.4564 |
| `ridge` | 487.29 [318.35, 678.54] | 711.82 | 14.29 | 0.6888 |
| `random_forest` | 511.89 [331.16, 727.90] | 766.65 | 16.99 | 0.6391 |
| **`gradient_boosting`** | **281.62 [185.29, 385.46]** | **404.34 [264.65, 535.02]** | **9.58 [6.20, 13.29]** | **0.8996 [0.8039, 0.9550]** |

- **By Hardware (`gradient_boosting`):** `H100` MAE `232.83 W` (p90 `598.69 W`), `B200` MAE `330.40 W` (p90 `729.32 W`).
- **Empirical Validation Error Band:** Pooled 90th-percentile LOSO absolute error = **±665.51 W** (`diff_ratio` = 0.196 < 0.25).
- **Stress Tests:** Leave-One-Hardware-Out MAE is `941.66 W` (`H100` held out) / `964.96 W` (`B200` held out); Leave-One-Factor-Level-Out MAE reaches `1677–2214 W` on held-out LLM sizes/batch sizes.

## Limitations & Ethical/Scientific Cautions
- Trained on unique Node sessions from two GPU types; not India-trained or India-validated; predicts GPU components only.
- One-factor-at-a-time coverage across 32 sessions over ~900 s windows.
- Runtime validation strictly blocks unsupported categories, combinations, and out-of-range inputs (HTTP `422`).
