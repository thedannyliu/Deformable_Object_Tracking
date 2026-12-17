# Experiment 3 · Training on folding cloth

From the repository root, reproduce the eight rows and four metrics in final-report Table 3 with Python 3:

```sh
python experiments/cloth_training/reproduce_team_table.py
```

The command reads [per-garment scores](evidence/cloth-event-per-asset.csv) without downloading data or loading models. Each appearance has 96 held-out garments in four categories. Of those, 93 have an eligible reappearance. Within each appearance, the table weights categories equally, then averages the two appearances. The bootstrap intervals reflect variation across garments at the evaluated weights. The long runs use one training trajectory per recipe. The two CogVideoX heads use different inference resolutions and refinement counts.

| Comparison | Implementation | Training budget |
| --- | --- | --- |
| Native AllTracker or WAN-1.3B + AllTracker on Kubric or cloth | [Model and loss](scripts/train_wan_alltracker.py), [domain continuation](scripts/train_domain_comparison.py) | 496 Kubric warm-up updates, then continue to 25,600 total with effective batch 4 during the long continuation |
| Released or fresh CogVideoX-2B + CoTracker3, fresh CogVideoX-2B + AllTracker | [Initialization](scripts/vr_adaptation.py), [dense head](scripts/cog_alltracker.py), [continuation](scripts/dit_vr_continuation.py) | Up to 3,968 cloth updates, batch 1. Checkpoint selection uses development garments |
| Event scoring | [Prediction replay](course_project/score_cloth_events.py), [shared benchmark scorer](../../tracking_benchmark/campaigns/vr_fair_report.py) | 16 first-frame queries per render, paired uniform/textured appearances, fixed 256-pixel coordinate grid |

## Running with full assets

Use the root benchmark environment for preparation and the DiTracker/CUDA environment for training. The full-data workflow needs the fixed evaluation queue, RGB renders, queries, GT, and checkpoints. In the PACE workspace the archived benchmark tree includes `results/vr_fair100_20261028` and `data/vr_fair_20261028`. Set these variables when the assets are in a separate checkout:

| Variable | Value |
| --- | --- |
| `CLOTH_BENCHMARK_ROOT` | Benchmark tree containing the queue and data. Defaults to this repository. |
| `CLOTH_STORAGE` | Project data, checkpoints and experiment outputs. Defaults to `/storage/ice-shared/cs8803dml/Deformable-Tracking`. Select a separate output/data tree for a fresh run and retain provenance for reused assets. |
| `CLOTH_EXTERNAL` | Directory containing the pinned DiTracker, AllTracker and CoTracker checkouts. Defaults to the repository's `external/`. |
| `CLOTH_PYTHON`, `CLOTH_CPU_PYTHON` | Absolute Python executables for GPU training and CPU preparation. Slurm wrappers default to the active `python3`. |

The training environment used PyTorch 2.7.1+cu128, torchvision 0.22.1+cu128, PEFT 0.15.2, Transformers 4.51.3, Accelerate 1.6.0 and NumPy 1.26.4. The scripts use the Diffusers source shipped with DiTracker. DiTracker revision is `54fe2978e94300ad1c0f4ede7e4fad0f4d317327`. AllTracker revision is `e7553135e7b361590dbccd10e2b274b024f41cd6`. The exact scoring implementation checks the vendored TAP-Vid source hash.

From the repository root, submit GPU jobs from the experiment directory so Slurm can resolve log and script paths. For example, given the original open/fresh 496-update checkpoints and prepared training clips:

```sh
cd experiments/cloth_training
mkdir -p logs
sbatch scripts/dit_vr_continuation.sbatch dit_open
sbatch scripts/dit_vr_continuation.sbatch dit_fresh
```

[Training records](TRAINING.md) and the [ablation protocol](REPRODUCE.md) describe the historical schedules, checkpoint dependencies and calibration choices. Provenance checks on archived predictions can require original source hashes. The training/scoring scripts originally used for the submission are versioned at commit `cdb814b`; the integrated entry points resolve paths against this repository.
