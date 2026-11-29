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
So far only the upstream sources are fetched; no integration code exists yet.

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

Not yet downloaded: the CogVideoX-2B backbone, AllTracker training data (Kubric from
[huggingface.co/datasets/aharley/alltracker_data](https://huggingface.co/datasets/aharley/alltracker_data))
and the evaluation sets (TAP-Vid-DAVIS, ITTO-MOSE). Commands will be added here once
they are run and checked.

### Environment Setup

Not built yet. Each upstream uses its own environment (AllTracker: Python 3.12;
DiTracker: Python 3.11 plus the modified `diffusers` fork bundled in
`external/DiTracker/diffusers/`), separate from the benchmark `.venv`. On the cluster
they will be built through a Slurm batch script rather than on the login node.

Code locations relevant to the integration:

- `external/alltracker/nets/alltracker.py`: `get_fmaps` builds the stride-8 features;
  `forward_window` builds the `CorrBlock` cost that feeds the update block.
- `external/DiTracker/cotracker/models/core/cotracker/feature_extractor.py`:
  `VDMEncoder` extracts per-frame DiT query/key maps.

### Training

Not started.

### Evaluation

Not started.

### Visualization

Not started.
