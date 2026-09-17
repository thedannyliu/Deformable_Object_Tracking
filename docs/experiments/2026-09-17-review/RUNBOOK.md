# Reproducing the progress-review extension

Run from the repository root. Previous phase-one/phase-two data preparation and baseline predictions are prerequisites; follow their runbooks. This review does not overwrite those frozen metrics.

## Artifacts and provenance

- `PROTOCOL.md`: planned diagnostics and timestamped adaptive/resource changes.
- `EXECUTION_LOG.md`: setup failures, corrections, jobs and interpretation boundaries.
- `model_downloads.json`: pinned checkpoint revisions, sizes and SHA256.
- `METHOD_COMPARISON.md`: six-method conceptual comparison and primary sources.
- `extended_dot_results.json`: common visible/matched-time metrics, native-2D lifting control, timing.
- `surface_identity_diagnostic.json`: tangent/normal energy, nearest-surface distance and permutation control.
- `cowtracker_six_clip.json`: sparse-reference scores, complete-group macro means only.
- `annotation_events.json`: sparse hidden-to-visible transition counts, not recovery latency.
- `depth_strata.json`: reaggregation of existing fixed depth-boundary masks.
- `lifting_coverage.json`: frozen-2D strict/nearest/bounded depth sampling controls.
- `completion.json`: validation and SHA256 for all 32 new successful inference outputs.
- `RESULTS.md`: completed numerical results and interpretation.
- `spline_diagnostic.json`: official-basis representation diagnostic, without training.

## Additional inference

Checkpoints are downloaded with `scripts/download_review_models.py`. Official repositories live in ignored `external/`; their commits are recorded in run JSONs and `environment.json`.

```bash
# GPU jobs: CoWTracker uses official window schedule 16/16 + 10 memory frames,
# 560-wide input with height a multiple of 112, FP16 on V100.
sbatch --gres=gpu:v100:1 --mem=48G scripts/run_3d_gpu.sbatch \
  env PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  .venv/bin/python scripts/run_review_batch.py --model cowtracker --suite dot
sbatch --gres=gpu:v100:1 --mem=48G scripts/run_3d_gpu.sbatch \
  env PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  .venv/bin/python scripts/run_review_batch.py --model cowtracker --suite six

# SpatialTrackerV2: supplied reference geometry, fixed camera, official stream
# window 60/overlap 4, stage 1, FP32. Effective support frame is each window's last.
sbatch --gres=gpu:v100:1 --mem=48G scripts/run_3d_gpu.sbatch \
  env PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  .venv/bin/python scripts/run_review_batch.py --model spatracker_v2 --suite dot

# Adaptive depth-validity no-op control, preserved separately.
sbatch --gres=gpu:v100:1 --mem=48G scripts/run_3d_gpu.sbatch \
  env PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  .venv/bin/python scripts/run_review_batch.py --model spatracker_v2_validdepth --suite dot

sbatch scripts/run_3d_cpu.sbatch \
  .venv-trackdeform/bin/python scripts/run_review_edge_ablation.py
```

Batch runners skip completed `run.json` outputs. To reproduce into fresh outputs, use `run_review_tracker.py --model ... --clip ... --queries ... --output ...`. Do not delete prior runs to conceal setup changes. The CoW memory adapter keeps all official tokens and windows, matches accumulator precision and tensor layout, and verifies a four-frame official-output parity test before each adapted run. The first three DOT runs use the official wrapper directly; subsequent adapted runs have the same mathematical computation with earlier memory release. Timings have different storage/extraction scopes and are labeled accordingly.

## Analysis and presentation

```bash
.venv/bin/python scripts/analyze_progress_review.py
.venv/bin/python scripts/validate_review_diagnostics.py
.venv-trackdeform/bin/python scripts/summarize_depth_strata.py
.venv-trackdeform/bin/python scripts/analyze_review_extensions.py
.venv-trackdeform/bin/python scripts/analyze_annotation_events.py
.venv-trackdeform/bin/python scripts/analyze_lifting_coverage.py
.venv/bin/python scripts/finalize_progress_review.py
.venv/bin/python scripts/prepare_review_media.py
.venv/bin/python scripts/prepare_review_media.py --six
.venv/bin/python scripts/build_phd_progress_review.py
```

The editable PowerPoint and same-layout PDF preview are written to `results/phd_progress_20260917/`. The PDF is rendered from the shared layout with PIL, **not** exported by PowerPoint/LibreOffice. Font availability can change native Office text layout. Numeric provenance hashes and structural validation are saved next to the tracked notes; inspect the preview contact sheet and the dense comparison/metric slides before delivery.

## Evaluation cautions

- Six clips are unpaired development data with sparse, single-annotator 2D reference. DOT has only two geometry-gated scenes and almost no occlusion. No causal deformation-only effect or universal ranking follows.
- DOT uses reference-derived geometry and masks, with unverified PLY metric units. Report PCK relative to the initial graph diagonal and retain coverage. Native 2D and projected 3D coordinates are distinct for SpatialTrackerV2.
- Shape edge error and nearest-surface distance do not identify a material point. Tangent-plane decomposition is local, not a geodesic metric.
- No model training, world-model intervention, forecasting or action-expert evaluation is performed. Label-quality effects on world-model capability remain hypotheses.
