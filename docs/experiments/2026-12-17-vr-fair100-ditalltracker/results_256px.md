# VR-Folding results at 256 px (2026-12-17)

Three DiTallTracker-project checkpoints and the released AllTracker, scored on the 96 held-out
garments (192 clips, uniform and textured) at the clips' native 256×256 size. This is the setting
of Danny's WAN + AllTracker and native AllTracker team runs. The protocol and the comparability
checks are in [README.md](README.md); the full report, with every team run and published system on
the same assets, is
[`results/vr_fair100_rebuild/extra_report/RESULTS.md`](../../../results/vr_fair100_rebuild/extra_report/RESULTS.md).

## Run

| | |
|---|---|
| Machine | PACE ICE, one Quadro RTX 6000 (24 GB) |
| Code | commit `0570ed9` (`run_ditalltracker`, `vr_fair_worker`, `vr_fair_score_extra`) |
| Setting | `256`: no resize, 4 refinement iterations, visible where visibility × confidence ≥ 0.6 ([`EVAL_SETTINGS`](../../../tracking_benchmark/core/extra_models.py#L21)) |
| Clips | 192 of 192 per model, 0 failed; every clip's RGB, GT and query hashes checked against [`input_hashes.csv`](input_hashes.csv) |
| Outputs | `results/vr_fair100_rebuild/runs/<model>_256/` (predictions and `run.json` per clip) |

| Model id | Checkpoint | SHA256 (first 16) | Training |
|---|---|---|---|
| `alltracker_released_256` | `checkpoints/alltracker.pth` | `ffd9ebcfb6d206d5` | Released AllTracker |
| `quick_control_256` | `checkpoints/ditalltracker/quick_control/model-000002000.pth` | `4236045dade41098` | AllTracker fine-tuned 2,000 steps without Q/K features (`--dit none`, [train_quick.sh](../../../models/DiTallTracker/training/training_scripts/train_quick.sh)) |
| `quick_dit_256` | `checkpoints/ditalltracker/quick_dit/model-000002000.pth` | `15be548afd79bfdd` | Same recipe with the released DiTracker LoRA's Q/K features (`--dit released`, [train_quick.sh](../../../models/DiTallTracker/training/training_scripts/train_quick.sh)) |
| `lora_8h_256` | `checkpoints/ditalltracker/lora_8h/model-000005925.pth` | `396b56e81e45f239` | New LoRA trained with the head, 24-frame clips, two GPUs, 7.75 h, 5,925 steps (`--dit lora`, [train_lora_8h.sh](../../../models/DiTallTracker/training/training_scripts/train_lora_8h.sh)) |

## Results

Team-table format: each column is the mean of the uniform and textured equal-category means.

| Model | Setting | Mean AJ | Large motion PCK@4 | Reappearance PCK@4 | Reappearance correct + visible@4 |
|---|---|---:|---:|---:|---:|
| AllTracker released | 256 px, 4 iters | 46.97 | 6.95 | 18.97 | 11.87 |
| `quick_control` | 256 px, 4 iters | 48.95 | 6.85 | 20.03 | 12.47 |
| `quick_dit` | 256 px, 4 iters | 48.81 | 7.39 | 20.11 | 13.05 |
| **`lora_8h`** | 256 px, 4 iters | **49.76** | 7.14 | 19.15 | 11.68 |
| *Team: WAN + AllTracker, five radii (best team run)* | 256 px, 3 iters | 38.26 | 13.57 | 28.12 | 22.24 |
| *Published: AllTracker* | 512 px, 4 iters | 50.06 | 8.30 | 21.53 | 11.25 |
| *Published: BootsTAPIR* | released | 53.82 | 10.69 | 25.56 | 12.66 |

| Model | Uniform AJ | Uniform δ avg | Uniform OA | Textured AJ | Textured δ avg | Textured OA |
|---|---:|---:|---:|---:|---:|---:|
| AllTracker released | 44.70 | 60.96 | 71.66 | 49.25 | 65.61 | 73.98 |
| `quick_control` | 47.03 | 62.03 | 72.86 | 50.87 | 66.51 | 75.09 |
| `quick_dit` | 46.74 | 62.35 | 72.79 | 50.88 | 66.71 | 75.12 |
| `lora_8h` | 47.80 | 62.03 | 73.56 | 51.72 | 66.52 | 75.76 |

## Paired mean-AJ differences

Row minus column model on the same 96 garments, with the report's own
[`paired_aj_difference`](../../../tracking_benchmark/campaigns/vr_fair_score_extra.py#L72)
(95% category-stratified asset bootstrap), in AJ points:

| | Difference [95% CI] |
|---|---:|
| `quick_control` − AllTracker released | +1.98 [+1.64, +2.31] |
| `quick_dit` − AllTracker released | +1.84 [+1.48, +2.20] |
| `lora_8h` − AllTracker released | +2.79 [+2.35, +3.24] |
| `quick_dit` − `quick_control` | −0.14 [−0.32, +0.05] |
| `lora_8h` − `quick_control` | +0.81 [+0.55, +1.08] |
| `lora_8h` − `quick_dit` | +0.95 [+0.70, +1.19] |
| `lora_8h` − published AllTracker (512 px) | −0.30 [−0.88, +0.31] |
| `lora_8h` − Track-On-R | +1.08 [−0.03, +2.23] |
| `lora_8h` − CoTracker3 online | +2.10 [+1.07, +3.10] |
| `lora_8h` − BootsTAPIR | −4.06 [−4.79, −3.32] |
| `lora_8h` − WAN + AllTracker, five radii | +11.51 [+10.18, +12.78] |

## Reading

- **Adapter check.** The released AllTracker reaches 44.70 / 49.25 uniform / textured AJ, against
  45.08 / 49.32 in Danny's own 256 px run of the same checkpoint (3 iterations instead of 4). Its
  published 512 px row is about 3 AJ higher, so 256 px rows sit below the published rows partly
  because of input size.
- **Q/K features at matched training.** With the same 2,000-step recipe, adding the released
  DiTracker features does not change mean AJ (−0.14 [−0.32, +0.05]). The +1.8–2.0 AJ over the
  released AllTracker comes from fine-tuning, which the control gets as well. On large motion,
  `quick_dit` is 0.54 points above `quick_control` (point difference of the table values).
- **`lora_8h`.** It has the best mean AJ of the four (+0.81 over `quick_control`), but it differs
  from the control in training steps, clip length and GPU count as well as in its features, so the
  gain cannot yet be credited to the features. An AllTracker control trained with the `lora_8h`
  schedule would separate these. Its reappearance columns are lower than `quick_dit`'s.
- **Against the team and published rows.** All three fine-tuned checkpoints are about 10.5–11.5 AJ
  above the best WAN + AllTracker team run, but the WAN runs remain about 6–11 points higher on all three
  hard-motion columns. `lora_8h` at 256 px is statistically tied with the published AllTracker at
  512 px and below BootsTAPIR.

## Still to run

The 512 px setting (bilinear 2× upsampling, the size DiTallTracker trained near) for the three
fine-tuned checkpoints. It needs an A40 or newer GPU:
`sbatch models/DiTallTracker/scripts/eval_vr_folding_512.sbatch <key>` with `VR_ROOT` left at
`results/vr_fair100_rebuild`, so both settings appear in the same report block.
