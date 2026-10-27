# Codebase map

Read [project reference](../reference/PROJECT_REFERENCE.md) for the research story.
The code is an inference/evaluation harness around external tracking repositories.
Stable script paths remain intact because jobs, reports and archived commands call
them directly. Organize new experiments by manifest and dated evidence package;
do not make another unindexed presentation version the research entry point.

| Layer | Maintained entry points | Responsibility |
|---|---|---|
| Data and annotation | `prepare_reference_pilot.py`, `prepare_youtube_annotation.py`, `prepare_rigid_annotation.py`, `validate_annotation_exports.py` | Source frames, fixed queries, independent sparse reference |
| RGB inference | `run_rgb_tracker.py`, `run_rgb_tracker.sbatch` | CoTracker3 online, BootsTAPIR, AllTracker; no future GT |
| Geometry and 3D | `run_vggt_geometry.py`, `run_tapip3d_geometry.py`, `geometry_bridge.py`, `lift_cached_tracks.py` | Camera/depth conventions, native vs lifted geometry |
| Model review adapters | `run_review_tracker.py`, `run_review_batch.py` | Additional models and audited SpatialTracker attention |
| Shared scoring | `metrics.py`, `compare_reference.py`, `compare_models.py`, `query_timeline.py` | Fixed masks, missing-output rules, source-frame restoration |
| Material/3D diagnostics | `evaluate_dot_phase2.py`, `depth_interventions.py`, `analyze_progress_review.py` | Material identity, depth controls, representation diagnostics |
| Validation | `validate_six_clip_results.py`, `validate_review_diagnostics.py`, `tests/` | Provenance, predictions, overlays and metric invariants |
| Reporting | `build_six_clip_summary.py`, `plot_tracking_diagnostics.py`, `build_results_index.py` | Regenerable results and GT overlays |
| Historical campaigns | `run_l40s_*.py`, `build_*presentation*.py`, `build_phd_progress_*.py` | Exact archived workflows; consult dated runbooks before use |

Script names above are under `scripts/`. `scripts/README.md` is a complete inventory.

The [world-memory package](../scripts/world_memory/README.md) owns IWS acquisition,
audited replay, frozen E1/E2 campaigns, physics GT generation and simulation
training in an isolated environment. Its [execution ledger](experiments/2026-10-27-world-memory/EXECUTION.md)
links completed results and pending E3–E6 work. All commands use
`python -m scripts.world_memory`; conditions live in `configs/world_memory/`.

## Data flow

```text
source video → prepared frames + metadata → frozen human queries
                                           ↓
                              tracker / geometry adapter
                                           ↓
                       predictions.npz + run.json provenance
                                           ↓
independent reference CSV → scorer → metrics + GT/prediction overlays
                                           ↓
                          registered comparison → report
```

Inference consumes RGB/initial queries and declared geometry, not later reference
positions. `results/tracker_comparison_jobs.json` is the existing six-clip run
registry; a portable metadata snapshot is in `reference/six_clip_registry.json`.

## Setup and checks

The existing Python 3.10 environment is `.venv/`. Original reconstruction commands:

```sh
uv venv .venv --python 3.10
uv pip install --python .venv/bin/python torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cu124
uv pip install --python .venv/bin/python -r requirements-lock.txt --extra-index-url https://download.pytorch.org/whl/cu124 --index-strategy unsafe-best-match
python scripts/init_runbook.py
.venv/bin/python -m pytest -q tests
```

The requirements snapshot is not a complete deployment lock: external source
repos, checkpoints and data are also required. Record their versions from the
dated [execution plans](PACE_ICE_Execution_Plan_zh.md) and experiment provenance.
Some tests import local `external/tapnet`; a fresh clone without artifacts cannot
run that integration test. No claim of clean-machine installation is made.

Run GPU inference inside a Slurm allocation. Cluster account/partition defaults
in `.sbatch` are specific to PACE and should be checked before submission.
Create `results/` before `sbatch` so scheduler logs have a destination.

```sh
mkdir -p results
sbatch scripts/run_rgb_tracker.sbatch cotracker3_online rigid_yellow_block
```

This launches compute; record the returned job ID in a stream. Do not rerun the
historical campaign just to regenerate documentation.

## Repository boundaries

Git contains code, configs, protocols, text evidence, skills and source manifests.
Large/raw artifacts (`data/`, `results/`, `annotations/`, `external/`,
`checkpoints/`) stay local or in their original storage. Historical README links
into those folders work only when the corresponding artifacts are present.
Drive text snapshots are source extracts, not complete binary backups.
