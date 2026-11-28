# Phase 2 Preprocessing Report

## Target Definition & Double-Counting Verification
- **Target (`mean_gpu_power_w`)**: Time-weighted mean of the summed eight `gpu0_power_W` .. `gpu7_power_W` columns per unique Node session.
- **Hold-forward weighting**: Row `i < n-1` is weighted by `dt = t[i+1] - t[i]`; duplicate timestamps get weight `0`; the final row uses the session median positive `dt`.
- **Double-counting check**: Each `gpuN_power_W` measures one physical GPU board (0..7). All 8 are summed once per row; `cpu_power_W` is entirely empty and never added.
- **Missing values**: Never replaced with zero; `missing_gpu_intervals = 0` across all 32 unique Node sessions.

## Dataset Summary
- Unique Node sessions processed: **32**
- Target range (`mean_gpu_power_w`): **1396.00 W** to **5884.32 W**
- Observed duration range: 899.980 s to 899.980 s
- Total gaps > 1.0 s across all sessions: 1 (max gap: 2.7709 s in `NODE_010`)
- Total duplicate timestamps across all sessions: 0
- Energy cross-check (`|integrated_energy_kwh - mean_power * observed_duration / 3.6e6|`): max diff = **0.00003269 kWh** (due solely to the single final-sample `median_dt_s` ~0.02s hold-forward interval).

## `(hardware, task)` Pairs Present

| hardware | task | sessions | min_power_w | mean_power_w | max_power_w |
|---|---|---|---|---|---|
| B200 | image_generation | 7 | 2489.21 | 3164.47 | 5033.44 |
| B200 | llm_text_generation | 9 | 2997.11 | 4714.01 | 5884.32 |
| H100 | image_generation | 7 | 1396.00 | 1996.19 | 3236.14 |
| H100 | llm_text_generation | 9 | 2137.41 | 3718.82 | 4423.05 |
