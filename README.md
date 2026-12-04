# Deformable Object Tracking

Benchmark material-point tracking through deformation, folding, occlusion and
reappearance. Dataset adapters, tracker inference and independent evaluation are
packaged behind one command.

## First-time setup

Python 3.10 and a CUDA GPU are required for inference. Run from the repository root:

```sh
bash scripts/setup_tracking.sh
source .venv/bin/activate
python scripts/tracking.py setup-model
```

This installs the environment, fetches the pinned CoTracker3 source and verifies
the released checkpoint against the benchmark SHA256. Other trackers are described
in [setup and usage](docs/USAGE.md).

## Run everything once

For a prepared clip containing RGB, frozen queries and independent GT:

```sh
python scripts/tracking.py run --clip data/prepared/YOUR_CLIP \
  --output results/my_run --overlays
```

Or start with a local released RoboTAP file; this command also prepares the data:

```sh
python scripts/tracking.py run --dataset robotap \
  --source data/robotap/robotap_split0.pkl --names YOUR_RELEASED_CLIP_NAME \
  --output results/my_run --overlays
```

The default model is CoTracker3 online. Add `--model alltracker` for another
installed model, or use `run --plan configs/my_benchmark.json` for multiple clips
and models with fixed development/heldout splits. Use a new output path per run.

Results: `results/my_run/evaluation/metrics.json`; videos:
`results/my_run/evaluation/overlays/`. Plans, per-model logs, predictions and
provenance are saved alongside them. No separate eval command is needed.

## Read next

- [Detailed setup, data sources and commands](docs/USAGE.md)
- [Key functions and package structure](docs/CODEBASE.md)
- [VR-Folding results: 96 held-out assets, six models, tables and video](docs/experiments/2026-10-28-vr-fair100/RESULTS.md)
- [IWS boundary](docs/IWS_SCOPE.md): separate work, outside this tracking release.

`scripts/` contains only setup, the public CLI and a clean-export helper. Model,
data and evaluation implementations live in `tracking_benchmark/`. Raw data,
weights, external repositories, local notes and agent files stay outside Git.
Third-party models and datasets retain their original licenses. Metrics on custom
query subsets are not official full-benchmark leaderboard results.

## DiTracker -> AllTracker Integration

Work in progress: reproducing [DiTracker](https://cvlab-kaist.github.io/DiTracker/)
([arXiv 2512.20606](https://arxiv.org/abs/2512.20606)), which feeds matching costs from a
frozen, LoRA-adapted video diffusion transformer (CogVideoX-2B, attention Q/K at layer 17,
head 2) into a tracking head, using the
[AllTracker](https://github.com/aharley/alltracker) head
([arXiv 2506.07310](https://arxiv.org/abs/2506.07310)) instead of CoTracker3.
The environment, download, training and evaluation steps are in
[models/DiTallTracker/README.md](models/DiTallTracker/README.md), and the design is in
[.claude/claude_plans/DiTallTracker_integration.md](.claude/claude_plans/DiTallTracker_integration.md).
The env and download scripts exist; the model and training code does not yet.

### Downloads

Both upstream repositories are pinned in `configs/trackers.json` and live in the
git-ignored `external/` directory. From the repository root:

```sh
git clone https://github.com/aharley/alltracker.git external/alltracker
git -C external/alltracker checkout e7553135e7b361590dbccd10e2b274b024f41cd6

git clone https://github.com/cvlab-kaist/DiTracker.git external/DiTracker
git -C external/DiTracker checkout 54fe2978e94300ad1c0f4ede7e4fad0f4d317327
```

If `external/alltracker` already exists from the benchmark setup, it is the same commit.
The DiTracker clone includes its released weights in `external/DiTracker/checkpoint/`
(`model.pth`, ~98 MB, and `pytorch_lora_weights.safetensors`, ~69 MB).

Weights, CogVideoX-2B, Kubric and TAP-Vid-DAVIS are fetched by a Slurm job; see
[Download weights and data](models/DiTallTracker/README.md#4-download-weights-and-data).

### Environment Setup

See [Environment Setup](models/DiTallTracker/README.md#environment-setup): one conda env,
`ditalltracker`, built by `models/DiTallTracker/scripts/build_env.sbatch`.

### Training

Not implemented yet (Phase 2); planned commands are in
[Training Scripts](models/DiTallTracker/README.md#training-scripts).

### Evaluation

Not implemented yet (Phase 2); see [Evaluation](models/DiTallTracker/README.md#evaluation).

### Visualization

Not started.
