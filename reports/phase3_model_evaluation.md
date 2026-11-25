# Phase 3 Model Evaluation & Selection Report

## Pre-Declared Selection Rule
- Leave-One-Session-Out CV (32 folds, one unique Node session per fold; preprocessing fitted inside each training fold).
- Choose the simplest model (`global_mean < group_mean < ridge < random_forest < gradient_boosting`) whose pooled OOF MAE is not clearly worse than the best model by paired bootstrap, provided it clearly beats the `group_mean` baseline (95% paired bootstrap CI of `MAE_model - MAE_baseline` strictly `< 0`). Otherwise save `group_mean`.

## Pooled Out-of-Fold LOSO-CV Metrics (with 95% Bootstrap CIs over Sessions)

| Model | MAE (W) [95% CI] | RMSE (W) [95% CI] | MAPE (%) [95% CI] | R2 [95% CI] | Paired Diff vs `group_mean` (W) [95% CI] | Paired Diff vs `gradient_boosting` (W) [95% CI] |
|---|---|---|---|---|---|---|
| `global_mean` | 1153.67 [930.83, 1383.51] | 1317.27 [1099.37, 1527.02] | 40.54 [29.11, 53.08] | -0.0656 [-0.2567, -0.0656] | 375.22 [81.95, 674.56] | 872.05 [637.26, 1112.74] |
| `group_mean` | 778.45 [601.92, 964.57] | 940.84 [708.02, 1142.93] | 24.52 [18.33, 31.63] | 0.4564 [0.0189, 0.7051] | 0.00 [0.00, 0.00] | 496.83 [371.90, 622.50] |
| `ridge` | 487.29 [318.35, 678.54] | 711.82 [435.47, 954.55] | 14.29 [8.87, 21.43] | 0.6888 [0.3533, 0.8774] | -291.16 [-406.19, -179.31] | 205.67 [72.63, 352.46] |
| `random_forest` | 511.89 [331.16, 727.90] | 766.65 [421.42, 1049.06] | 16.99 [10.39, 25.25] | 0.6391 [0.2380, 0.8887] | -266.56 [-381.77, -161.84] | 230.27 [112.24, 384.69] |
| `gradient_boosting` | 281.62 [185.29, 385.46] | 404.34 [264.65, 535.02] | 9.58 [6.20, 13.29] | 0.8996 [0.8039, 0.9550] | -496.83 [-622.50, -371.90] | 0.00 [0.00, 0.00] |

## Paired Comparisons Against Best Model (`gradient_boosting`)
- **Ridge vs Gradient Boosting (`MAE_ridge - MAE_gbr`):** mean diff = **+205.67 W**, 95% paired bootstrap CI = **[72.63, 352.46] W**. Because `ci_low > 0` (`72.63 W > 0`), Ridge is statistically worse than Gradient Boosting.
- **Random Forest vs Gradient Boosting (`MAE_rf - MAE_gbr`):** mean diff = **+230.27 W**, 95% paired bootstrap CI = **[112.24, 384.69] W**. Because `ci_low > 0` (`112.24 W > 0`), Random Forest is statistically worse than Gradient Boosting.

## Model Selection Decision
- **Selected model:** `gradient_boosting`
- **Best raw MAE model:** `gradient_boosting`
- **Models clearly beating `group_mean`:** `['ridge', 'random_forest', 'gradient_boosting']`
- **Decision note:** Selected 'gradient_boosting': simplest model clearly beating group_mean whose pooled OOF MAE is not clearly worse than best model 'gradient_boosting'. Both simpler candidates (`ridge` and `random_forest`) have strictly positive 95% paired bootstrap CI lower bounds against `gradient_boosting` and therefore fail the "not clearly worse than the best model" condition; `gradient_boosting` remains selected without altering OOF predictions or the pre-declared rule.
- **Unseen-category events during LOSO-CV:** 0

## Bootstrap Methodology & Limitations (Including R² CIs)
- **Method:** Non-parametric percentile bootstrap (`2,000` resamples with replacement over `n = 32` sessions, `seed = 42`).
- **Finite-sample percentile bias on ratio metrics (`R2`):** Because $R^2 = 1 - \mathrm{MSE}/\mathrm{Var}(y)$ is a nonlinear ratio and no bias-correction/acceleration (BCa) is applied, small-sample resampling can shift the percentile interval relative to the point estimate. Specifically, for `global_mean`, the point estimate (`-0.065557`) lies slightly above the 97.5th percentile (`-0.065607`; both round to `-0.0656`).
- **OOF residual non-independence:** Resampling `(y_i, y_hat_i)` pairs treats LOSO out-of-fold predictions as independent, ignoring minor fold-to-fold correlation from overlapping training sets (each pair of folds shares 30 of 31 training sessions).
- **Design scope:** Bootstrap intervals reflect within-study session sampling variability only and cannot measure extrapolation error for unseen hardware or multi-factor interactions.

## Per-Fold Error Spread & Subgroup Breakdown (Selected Model)
- Out-of-fold absolute error spread (W): min=5.11, median=170.22, p90=665.51, max=1312.67
- 90th-percentile absolute out-of-fold error: **665.51 W** (scope chosen: `pooled`, per-hardware={'B200': 729.3245158802913, 'H100': 598.6901264952751}, diff_ratio=0.196; empirical historical error statistic, not a prediction interval or accuracy guarantee).

### By Hardware
| Hardware | Sessions | MAE (W) | RMSE (W) | MAPE (%) | R2 | p90 Abs Err (W) |
|---|---|---|---|---|---|---|
| B200 | 16 | 330.40 | 470.13 | 8.40 | 0.8520 | 729.32 |
| H100 | 16 | 232.83 | 325.51 | 10.76 | 0.9109 | 598.69 |

### By Task
| Task | Sessions | MAE (W) | RMSE (W) | MAPE (%) | R2 |
|---|---|---|---|---|---|
| image_generation | 14 | 290.07 | 436.53 | 11.66 | 0.7870 |
| llm_text_generation | 18 | 275.04 | 377.41 | 7.96 | 0.8615 |

## Stress Tests (Selected Model)
### Leave-One-Hardware-Out
| Held-Out Hardware | Test Sessions | MAE (W) | RMSE (W) | MAPE (%) | Unseen Categories |
|---|---|---|---|---|---|
| B200 | 16 | 964.96 | 1037.22 | 24.08 | `{'hardware': ['B200']}` |
| H100 | 16 | 941.66 | 977.47 | 37.14 | `{'hardware': ['H100']}` |

### Leave-One-Factor-Level-Out
| Factor | Held-Out Level | Test Sessions | MAE (W) | RMSE (W) | MAPE (%) | Unseen Categories |
|---|---|---|---|---|---|---|
| model_size_level | 128 | 10 | 757.25 | 911.57 | 28.64 | `{'model_size_level': ['128']}` |
| model_size_level | 1B | 2 | 946.17 | 947.14 | 32.72 | `{'model_size_level': ['1B']}` |
| model_size_level | 256 | 2 | 32.36 | 37.98 | 1.23 | `{'model_size_level': ['256']}` |
| model_size_level | 3B | 2 | 776.34 | 779.25 | 20.85 | `{'model_size_level': ['3B']}` |
| model_size_level | 512 | 2 | 121.17 | 121.41 | 4.96 | `{'model_size_level': ['512']}` |
| model_size_level | 8B | 14 | 1677.42 | 1803.09 | 35.80 | `{'model_size_level': ['8B'], 'zero_stage': ['z1', 'z2']}` |
| batch_size | 128 | 10 | 586.39 | 966.10 | 17.18 | `{'model_size_level': ['256', '512']}` |
| batch_size | 16 | 14 | 1710.21 | 1822.36 | 38.38 | `{'model_size_level': ['1B', '3B'], 'zero_stage': ['z1', 'z2']}` |
| batch_size | 2 | 2 | 2214.37 | 2217.75 | 87.92 | `{}` |
| batch_size | 256 | 2 | 222.32 | 223.70 | 11.42 | `{}` |
| batch_size | 32 | 2 | 529.27 | 591.62 | 9.74 | `{}` |
| batch_size | 512 | 2 | 95.77 | 99.49 | 4.44 | `{}` |

## Limitations and generalisation risk
- Trained on 32 unique 8-GPU Node sessions from only two GPU architectures (`H100` and `B200`) over 15-minute windows.
- Global workload model; **not India-trained or India-validated**.
- Predicts **8-GPU board power only**; excludes CPU, host memory, networking, storage, cooling, and facility overhead (not IT or facility energy).
- Experimental design is predominantly one-factor-at-a-time (OFAT); interaction effects across multi-factor shifts are sparsely sampled.
- Leave-one-hardware-out errors are substantially larger than LOSO-CV errors, demonstrating that predictions cannot safely extrapolate to unseen hardware SKUs or unsupported configurations.
- The 90th-percentile absolute out-of-fold error is an empirical historical error statistic, NOT a prediction interval, confidence interval, or accuracy guarantee.
