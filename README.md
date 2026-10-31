# Deformable Object Tracking

A research harness for benchmarking material-point tracking through motion,
folding, occlusion and reappearance. Includes RGB tracker adapters, DOT / RoboTAP /
VR-Folding preparation, independent position and visibility scoring, and overlays.

## Quick start

Python 3.10; CUDA GPU for model inference. CPU suffices for data checks and scoring.

```sh
bash scripts/setup_tracking.sh
source .venv/bin/activate
python scripts/tracking.py --help
```

Fetch the tracker source and checkpoint following [setup and usage](docs/USAGE.md),
prepare your data, and edit a copy of `configs/benchmark.example.json`:

```sh
python scripts/tracking.py data --dataset robotap \
  --source data/robotap/robotap_split0.pkl --names YOUR_RELEASED_CLIP_NAME \
  --output data/prepared
python scripts/tracking.py benchmark --plan configs/my_benchmark.json \
  --output results/my_run --dry-run
python scripts/tracking.py benchmark --plan configs/my_benchmark.json \
  --output results/my_run
python scripts/tracking.py eval --campaign results/my_run/campaign.json \
  --output results/my_eval --overlays
```

Set the plan's path and source group from the generated `metadata.json`.
Results are custom query evaluations; dataset-specific GT and visibility assumptions
are documented. These commands do not claim an official full benchmark ranking.

- [Setup, data sources, commands and output files](docs/USAGE.md)
- [Key functions, data contracts and adding a tracker](docs/CODEBASE.md)
- [IWS boundary](docs/IWS_SCOPE.md): independent world-memory work, outside this release.

Raw data, model weights, external repositories, local research notes, agent files,
presentations and IWS code are excluded from the tracked release. Third-party
models and datasets retain their original licenses. Historical files remain in the
research workspace; a fresh clone contains the team tracking workflow.
