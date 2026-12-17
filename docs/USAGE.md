# Run the tracking benchmark

Inference requires Python 3.10 and a CUDA GPU. Data validation and scoring run on CPU. From the repository root, install the benchmark environment and fetch the default CoTracker3 checkpoint:

```sh
bash scripts/setup_tracking.sh
source .venv/bin/activate
python scripts/tracking.py setup-model
```

## Run a prepared clip

A prepared clip contains `rgb.npy`, `metadata.json`, `queries.json` and `gt.npz`. The [data contract](CODEBASE.md#data-contract) specifies array shapes and query coordinates.

```sh
python scripts/tracking.py run --clip data/prepared/YOUR_CLIP --output results/my_run --overlays
```

Use a fresh output directory. Read `results/my_run/evaluation/metrics.json` for scores and `results/my_run/evaluation/overlays/` for videos. Add `--dry-run` to check inputs without loading a model. For several clips or models, use `--plan` with a [benchmark plan](../configs/benchmark.example.json) and assign splits by source garment.

## Data

| Input | Usage |
| --- | --- |
| VR-Folding | Follow the [frozen cohort protocol](experiments/2026-10-28-vr-fair100/PROTOCOL.md) for the reported 96-garment benchmark. The CLI's `--dataset vr` example uses a separate raster-visibility protocol. |
| RoboTAP | Run `python scripts/tracking.py download` to fetch the official split-0 file. Supply `--dataset robotap --source data/robotap/robotap_split0.pkl --names CLIP` in place of `--clip`. This adapter selects up to eight initially visible points. |
| DOT | Supply `--dataset dot --source data/dot/source.zip --scene C01` using the [released archive](https://dataverse.orc.gmu.edu/dataset.xhtml?persistentId=doi:10.13021/orc2020/XXLVXM). Visibility is estimated from reconstructed geometry. |

## Score saved predictions

```sh
python scripts/tracking.py eval --campaign results/my_run/inference/campaign.json --output results/rescored
```

PCK measures position on visible labeled points in a normalized 256×256 grid. AJ scores location and visibility jointly. Query frames are excluded. See the [benchmark implementation](../tracking_benchmark/) and [pinned upstream models](../configs/trackers.json). Run `python -m pytest -q tests` for the CPU test suite.
