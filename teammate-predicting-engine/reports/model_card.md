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
| Model | Pooled MAE (W) [95% CI] | RMSE (W) [95% CI] | MAPE (%) [95% CI] | R² [95% CI] | Paired Diff vs `group_mean` (W) [95% CI] | Paired Diff vs `gradient_boosting` (W) [95% CI] |
|---|---|---|---|---|---|---|
| `global_mean` | 1153.67 [930.83, 1383.51] | 1317.27 [1099.37, 1527.02] | 40.54 [29.11, 53.08] | -0.0656 [-0.2567, -0.0656] | +375.22 [81.95, 674.56] | +872.05 [637.26, 1112.74] |
| `group_mean` | 778.45 [601.92, 964.57] | 940.84 [708.02, 1142.93] | 24.52 [18.33, 31.63] | 0.4564 [0.0189, 0.7051] | 0.00 [0.00, 0.00] | +496.83 [371.90, 622.50] |
| `ridge` | 487.29 [318.35, 678.54] | 711.82 [435.47, 954.55] | 14.29 [8.87, 21.43] | 0.6888 [0.3533, 0.8774] | -291.16 [-406.19, -179.31] | +205.67 [72.63, 352.46] |
| `random_forest` | 511.89 [331.16, 727.90] | 766.65 [421.42, 1049.06] | 16.99 [10.39, 25.25] | 0.6391 [0.2380, 0.8887] | -266.56 [-381.77, -161.84] | +230.27 [112.24, 384.69] |
| **`gradient_boosting`** | **281.62 [185.29, 385.46]** | **404.34 [264.65, 535.02]** | **9.58 [6.20, 13.29]** | **0.8996 [0.8039, 0.9550]** | **-496.83 [-622.50, -371.90]** | **0.00 [0.00, 0.00]** |

- **Selection Audit (Pre-Declared Rule):**
  - Ridge vs Gradient Boosting: `+205.67 W` (95% CI: `[72.63, 352.46] W`) — **clearly worse**
  - Random Forest vs Gradient Boosting: `+230.27 W` (95% CI: `[112.24, 384.69] W`) — **clearly worse**
  - Group Mean vs Gradient Boosting: `+496.83 W` (95% CI: `[371.90, 622.50] W`) — **clearly worse**
  - Because all simpler candidates have `ci_low > 0`, none qualifies as "not clearly worse than the best model" under the pre-declared rule; `gradient_boosting` remains selected.
- **Bootstrap Limitations:** The bootstrap resamples the 32 **fixed** OOF predictions without retraining models, so intervals are **conditional on the generated OOF predictions** and do not capture all training-sample variability. Treating 32 predominantly **one-factor-at-a-time (OFAT)** sessions as exchangeable bootstrap units is an approximation; multiple paired comparisons are **unadjusted for multiplicity**; percentile bootstrap on `R²` at `n=32` shows slight finite-sample bias (`global_mean` point estimate `-0.065557` vs `ci_high = -0.065607`). These intervals are **NOT universal generalisation guarantees**.
- **By Hardware (`gradient_boosting`):** `H100` MAE `232.83 W` (`90th-percentile abs error: 598.69 W`), `B200` MAE `330.40 W` (`90th-percentile abs error: 729.32 W`).
- **Empirical Historical Error Statistic:** 90th-percentile absolute out-of-fold error: **665.51 W** (`pooled` scope, `diff_ratio = 0.196 < 0.25`). This is an empirical historical error statistic, NOT a prediction interval or accuracy guarantee.
- **Stress Tests:** Leave-One-Hardware-Out MAE is `941.66 W` (`H100` held out) / `964.96 W` (`B200` held out); Leave-One-Factor-Level-Out MAE reaches `1677–2214 W` on held-out LLM sizes/batch sizes.

## Limitations & Ethical/Scientific Cautions
- Trained on unique Node sessions from two GPU types; not India-trained or India-validated; predicts GPU components only.
- One-factor-at-a-time coverage across 32 sessions over ~900 s windows.
- Runtime validation strictly blocks unsupported categories, combinations, and out-of-range inputs (HTTP `422`).
