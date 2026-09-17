# Reproduction

From the repository root, with the existing prepared DOT clips and pinned checkpoints:

```bash
sbatch --gres=gpu:l40s:1 --cpus-per-task=8 --mem=48G --time=01:30:00 \
  --exclude=atl1-1-03-004-21-0 scripts/run_3d_gpu.sbatch \
  env PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  .venv/bin/python scripts/run_l40s_comparison.py
# After the original batch, run the required SpatialTracker validity correction
# on the same L40S host (see PROTOCOL.md):
sbatch --gres=gpu:l40s:1 --cpus-per-task=8 --mem=48G --time=00:45:00 \
  --nodelist=atl1-1-03-004-23-0 scripts/run_3d_gpu.sbatch \
  env PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  .venv/bin/python scripts/run_l40s_spatial_corrected.py
# After all 72 valid runs exist (12 original Spatial attempts are excluded):
.venv-trackdeform/bin/python scripts/evaluate_l40s_comparison.py
.venv/bin/python scripts/prepare_l40s_media.py
.venv/bin/python scripts/build_phd_progress_english.py
```

The batch driver runs sequential isolated processes within one GPU allocation and uses `.venv-trackdeform` only for the CPU graph tracker. Complete outputs are cached by `run.json`; use a fresh output namespace if changing hardware or protocol. The evaluator requires all 72 runs and one host; the Spatial correction may use a second GPU allocation. Results live in `results/l40s_comparison_20260917/`; compact metrics and hardware provenance are committed here.

No training is performed. CoWTracker explicitly uses FP16 to preserve the original accuracy configuration on L40S; the optional precision argument defaults to the original behavior for other callers. Score new predictions with the same material GT and missing-output policy. The English deck uses this replay for its frequency plot and throughput table; the native-3D overview and SpatialTracker table also use this replay, while the six-real-clip and earlier intervention slides preserve their original frozen experiments.

The current adapter enables corrected attention by default. A fresh invocation therefore does not reproduce the historical silent-attention failure. The separate corrected directory remains the canonical source for SpatialTracker rows in the evaluator; original cached attempts are preserved and excluded. The RNG-replay archival script records the one-time migration of preliminary results and is not required for clean reproduction. The original run used job 5841037; the final corrected run used job 5841157.
