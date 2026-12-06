# CogVideoX Distillation

Distils DiTracker's CogVideoX-2B attention features (layer 17, head 2 Q/K, as used by DiTallTracker) into students that
run, and train, within 15.5 GB of GPU memory. The design, measurements and phases are in
[.claude/claude_plans/cogVideoX_distillation_plan.md](../../.claude/claude_plans/cogVideoX_distillation_plan.md).

It uses the `ditalltracker` conda env and imports DiTallTracker's code, so set both paths. Run everything from the
repository root:

```sh
module load anaconda3 && conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker:$PWD/models/cogVideoXDistillation
mkdir -p models/cogVideoXDistillation/logs
```

| Code in `cogvideox_distill/` | What it does                                                                     |
| ---------------------------- | -------------------------------------------------------------------------------- |
| `teacher.py`                 | Inference-only CogVideoX-2B Q/K: blocks 0-17, LoRA merged, fp16, no VAE decoder |
| `students.py`                | `TinyCog` (6 pruned CogVideoX blocks + CNN stem), `FastQK` (ConvNeXt + 4 blocks) |
| `cache_teacher.py`           | Saves the teacher's Q/K and VAE latents per 13-frame chunk                       |
| `distill.py`                 | Trains a student from the cache, capped to the 15.5 GB budget                    |
| `losses.py`, `metrics.py`    | Feature + match-distribution losses; all metrics (TAP-Vid ones re-exported)      |
| `probe_davis.py`             | Zero-shot DAVIS tracking from Q/K alone, clean and corrupted, with speed/memory  |
| `eval_tracker.py`            | DiTallTracker with a student in place of CogVideoX, reusing a trained head       |
| `profile_memory.py`          | Peak memory and time of extraction, tracking and a training step                 |
| `extractors.py`, `data.py`, `common.py` | Loading extractors by name; cached-chunk dataset and augmentations; budget helpers |

## Order of jobs

```sh
T=models/cogVideoXDistillation/training/training_scripts
sbatch $T/cache_kubric.sh            # teacher cache, 4 shards
sbatch $T/distill_tinycog_stem.sh    # stage A: stem -> VAE latents
sbatch $T/distill_tinycog.sh         # stage B: TinyCog Q/K (after stage A)
sbatch $T/distill_fastqk.sh          # FastQK Q/K (only needs the cache)
sbatch models/cogVideoXDistillation/scripts/eval.sbatch teacher checkpoints/cogvideox_distill/tinycog6/student-0020000.pt
sbatch models/cogVideoXDistillation/scripts/profile.sbatch checkpoints/cogvideox_distill/tinycog6/student-0020000.pt
```

Distillation checkpoints go to `checkpoints/cogvideox_distill/<exp>/`, and the cache to `data/cogvideox_distill/`.
