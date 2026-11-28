# Phase 3 Exploratory Data Analysis Summary

## Data Limits (Critical Context)
- **Small sample size:** Only **32** unique 8-GPU Node sessions exist.
- **Two hardware types only:** NVIDIA `H100` (16 sessions) and `B200` (16 sessions).
- **One-factor-at-a-time (OFAT) experimental design:** Factors are varied one at a time around a default configuration per task (`ModelSize=128, ImageSize=32, BatchSize=128` for diffusion; `8B, SeqLength=2048, z3, BatchSize=16` for LLM), so multi-factor interactions are almost completely unobserved.
- **Fixed 15-minute observation windows:** Every session spans ~899.98 s (~15 min).

## Observations vs Hypotheses
- **OBSERVATION (Hardware & Task Shifts):** Mean 8-GPU power varies strongly by `(hardware, task)`: B200/image_generation: n=7, mean=3164.5 W (range 2489.2-5033.4 W); B200/llm_text_generation: n=9, mean=4714.0 W (range 2997.1-5884.3 W); H100/image_generation: n=7, mean=1996.2 W (range 1396.0-3236.1 W); H100/llm_text_generation: n=9, mean=3718.8 W (range 2137.4-4423.0 W).
- **OBSERVATION (Sampling & Gaps):** Median sampling interval is 0.020 s across all 32 sessions; only 1 session (`NODE_010`) has a gap > 1.0 s (`2.7709 s`).
- **OBSERVATION (Within-Session Variability):** Within-session power CV ranges from 15.0% to 83.0%, and third-of-session drift ranges from 0.13% to 21.79%.
- **HYPOTHESIS (Factor Scaling):** Larger batch size, model size, and image size generally increase mean GPU power within each hardware/task slice, though non-monotonic cases (e.g., `H100` diffusion BatchSize 256 vs 128, or ZeRO stage z1/z2/z3) appear and cannot be robustly separated from session noise without repeated runs.
- **HYPOTHESIS (Generalisation Risk):** Because the training matrix lacks full factorial coverage, predictions at untested factor combinations or outside the two hardware/task types carry high extrapolation risk.

## Generated Figures
- `reports/eda/counts_and_target_by_group.png`
- `reports/eda/ofat_image_generation.png`
- `reports/eda/ofat_llm_text_generation.png`
- `reports/eda/stability_and_gaps.png`
