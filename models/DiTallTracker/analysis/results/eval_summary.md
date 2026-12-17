# DiTallTracker evaluation results

Collected from 4 logs in `models/DiTallTracker/logs` by `analysis/collect_eval.py`. All numbers are percentages; higher is better. **Bold** marks the best score in each column.

Values in brackets are the difference from `alltracker`.

## AJ

| model | clean | gaussian_noise | defocus_blur | brightness | jpeg_compression | corrupted mean |
|---|---:|---:|---:|---:|---:|---:|
| alltracker | 63.3 | **46.2** | **60.9** | **62.8** | 59.2 | 57.3 |
| quick_control @ 2000 | 63.3 (+0.0) | 45.5 (-0.7) | 60.8 (-0.1) | 62.6 (-0.2) | 59.4 (+0.2) | 57.1 (-0.2) |
| quick_dit @ 2000 | 63.3 (+0.0) | **46.2 (+0.0)** | **60.9 (+0.0)** | 62.7 (-0.1) | **59.6 (+0.4)** | **57.4 (+0.1)** |
| lora_8h @ 5925 | **63.4 (+0.1)** | 45.4 (-0.8) | 60.5 (-0.4) | 62.7 (-0.1) | **59.6 (+0.4)** | 57.1 (-0.2) |

## d_avg

| model | clean | gaussian_noise | defocus_blur | brightness | jpeg_compression | corrupted mean |
|---|---:|---:|---:|---:|---:|---:|
| alltracker | 76.3 | 61.8 | 74.3 | 75.9 | 73.0 | 71.2 |
| quick_control @ 2000 | 76.4 (+0.1) | 60.7 (-1.1) | 74.5 (+0.2) | 76.0 (+0.1) | 73.1 (+0.1) | 71.1 (-0.2) |
| quick_dit @ 2000 | **76.6 (+0.3)** | **62.1 (+0.3)** | **74.7 (+0.4)** | **76.2 (+0.3)** | **73.5 (+0.5)** | **71.6 (+0.4)** |
| lora_8h @ 5925 | 76.4 (+0.1) | 60.3 (-1.5) | 74.4 (+0.1) | 76.1 (+0.2) | 73.4 (+0.4) | 71.0 (-0.2) |

## OA

| model | clean | gaussian_noise | defocus_blur | brightness | jpeg_compression | corrupted mean |
|---|---:|---:|---:|---:|---:|---:|
| alltracker | **90.1** | **77.9** | **88.0** | **89.6** | **86.7** | **85.5** |
| quick_control @ 2000 | 89.6 (-0.5) | 77.2 (-0.7) | 87.5 (-0.5) | 89.1 (-0.5) | 86.6 (-0.1) | 85.1 (-0.5) |
| quick_dit @ 2000 | 89.6 (-0.5) | 77.2 (-0.7) | 87.7 (-0.3) | 89.0 (-0.6) | 86.6 (-0.1) | 85.1 (-0.4) |
| lora_8h @ 5925 | 89.7 (-0.4) | 77.2 (-0.7) | 87.2 (-0.8) | 89.2 (-0.4) | 86.2 (-0.5) | 85.0 (-0.6) |

## Sources

| model | checkpoint | job | job start | log |
|---|---|---|---|---|
| alltracker | `checkpoints/alltracker.pth` | 7568462 | Dec-05-2026 08:15:33 | `ditall_quick_7568462.out` |
| quick_control @ 2000 | `checkpoints/ditalltracker/quick_control/model-000002000.pth` | 7568462 | Dec-05-2026 08:15:33 | `ditall_quick_7568462.out` |
| quick_dit @ 2000 | `checkpoints/ditalltracker/quick_dit/model-000002000.pth` | 7568462 | Dec-05-2026 08:15:33 | `ditall_quick_7568462.out` |
| lora_8h @ 5925 | `checkpoints/ditalltracker/lora_8h/model-000005925.pth` | 7592347 | Dec-06-2026 12:19:53 | `ditall_eval_7592347.out` |
