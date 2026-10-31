# Running a tracking benchmark

Use `scripts/tracking.py run` for the complete workflow. You do not need to choose
among the internal dataset/model/evaluation modules.

## 1. Setup once

```sh
bash scripts/setup_tracking.sh
source .venv/bin/activate
python scripts/tracking.py setup-model
```

Requires Python 3.10. Setup installs PyTorch 2.6.0 / torchvision 0.21.0 with CUDA
12.4 wheels and the harness dependencies. `setup-model` fetches the CoTracker3
commit and checkpoint recorded in `configs/trackers.json`; SHA256 verification
rejects changed checkpoint bytes. Existing source at a different commit is
preserved and reported as an error. The script does not modify cluster settings.

Inference needs a CUDA GPU allocation. Data checks and evaluation work on CPU.
`requirements-lock.txt` is the original Linux environment snapshot;
`requirements.txt` is the smaller dependency list. A full clean-machine install
and GPU replay were not performed during this packaging change.

## 2. Choose your input

### Prepared clip

A clip folder contains `rgb.npy`, `metadata.json`, `queries.json` and `gt.npz`.
See [the exact data contract](CODEBASE.md). Run preparation, inference and scoring
with a fresh output directory:

```sh
python scripts/tracking.py run --clip data/prepared/YOUR_CLIP \
  --output results/my_run --overlays
```

If the clip is already prepared, the command directly runs inference and scoring.
`--dry-run` validates its format and plan without GPU/checkpoint access and writes
no results. A single clip is labeled development by default. For held-out studies,
use an explicit plan as described below.

### Raw RoboTAP release

Obtain the official split0 pickle with this separate, explicit download command:

```sh
python scripts/tracking.py download
```

It downloads only the official ZIP member, validates CRC/size, and writes
`data/robotap/robotap_split0.pkl` and a hash manifest. It can still be large.
[Official dataset instructions](https://github.com/google-deepmind/tapnet/blob/main/tapnet/tapvid/README.md).
Only load trusted released pickle files. To inspect the clip names:

```sh
python - <<'PY'
import pickle
with open('data/robotap/robotap_split0.pkl', 'rb') as f:
    print('\n'.join(pickle.load(f).keys()))
PY
```

Then one command handles preparation, inference and evaluation:

```sh
python scripts/tracking.py run --dataset robotap \
  --source data/robotap/robotap_split0.pkl --names YOUR_RELEASED_CLIP_NAME \
  --output results/my_run --overlays
```

Pass several released names after `--names` to run multiple clips. The adapter
selects the first eight valid IDs visible at frame zero; this is a custom query
subset, not the full official RoboTAP benchmark.

### Raw DOT release

Get the official archive from [DOT Dataverse](https://dataverse.orc.gmu.edu/dataset.xhtml?persistentId=doi:10.13021/orc2020/XXLVXM).
Keep its native `scene/images/normal_view/`, `template/`, `coordinates/2d/` and
`cam_info/` layout:

```sh
python scripts/tracking.py run --dataset dot --source data/dot/source.zip \
  --scene C01 --output results/dot_C01 --overlays
```

Positions project released reconstructed mesh vertices. Visibility is a geometric
self-occlusion proxy; external occlusion is not certified. Inspect `quality.json`.

### VR-Folding

The basic adapter accepts a previously acquired example package containing
`VR_Folding/vr_simulation_folding_dataset_example.zarr/Tshirt` and a `source.json`
with the release revision:

```sh
python scripts/tracking.py run --dataset vr --source data/vr_example \
  --output results/vr_example --overlays
```

[VR-Folding source release](https://huggingface.co/datasets/robotflow/vr-folding).
This creates a deterministic cloth-only RGB render with a frame-zero fixed camera;
visibility uses a raster/depth proxy. It does not reproduce source RGB/hands or the
later exact-ray 100-asset result package. To reproduce that specific study, use its
[published protocol and frozen cohort](experiments/2026-10-28-vr-fair100/PROTOCOL.md),
with the original source/reference artifacts and all six model dependencies.
The example command is an entry-level tracking experiment, not that exact replay.

## 3. Read the output

```text
results/my_run/
  data/                 prepared clips, only when --source was used
  plan.json             single-model input plan, when generated automatically
  inference/
    plan.json           frozen plan snapshot consumed by the campaign
    campaign.json       job statuses, exit codes, prediction/run hashes
    <clip>/<model>/     predictions.npz and run.json
    *.log               per-run process logs
  evaluation/
    metrics.json        per-clip position, visibility and failure information
    overlays/           videos, when --overlays was requested
```

The pipeline returns nonzero if a model fails. Preserve the output/logs and use a
new output directory for the next attempt. It never silently overwrites prior
predictions. Prepared data must remain unchanged through scoring; plans and query
hashes are checked. Outputs must be inside the repository because provenance uses
repository-relative paths. Download and setup are explicit first-time steps;
`run` never downloads model/data dependencies implicitly.

PCK uses thresholds 1/2/4/8/16 on a normalized 256×256 grid and excludes query
frames. Visible labeled GT determines position denominators even when a model
predicts hidden. Missing coordinates fail PCK. Visibility, false-visible rate,
missing rate and joint Jaccard are reported separately. Unknown labels are excluded.
Intervals require source-level grouping; frames, cameras and repeated appearances
are not independent samples. Sparse labels cannot determine exact recovery latency.

## Multiple models and held-out sources

Copy `configs/benchmark.example.json`, setting each clip's path, dataset,
source_group and split from `metadata.json`. All cameras/exports of a source must
share a split. Freeze settings on development sources before testing heldout data.

```sh
python scripts/tracking.py run --plan configs/my_benchmark.json \
  --output results/multi_model --overlays
```

Or select another already installed model for one clip with `--model alltracker`.

| Model | Pinned source directory | Required checkpoint | Temporal access |
|---|---|---|---|
| `cotracker3_online` | `external/co-tracker` | `checkpoints/scaled_online.pth` | Window lookahead |
| `alltracker` | `external/alltracker` | `checkpoints/alltracker.pth` | Window lookahead |
| `bootstapir` | `external/tapnet` | `checkpoints/bootstapir_checkpoint_v2.pt` | Offline full sequence |
| `tapnextpp` | `external/tapnet` | `checkpoints/tapnextpp_ckpt.pt` | Causal |
| `trackon2` | `external/track_on2` | `checkpoints/trackon2_dinov2_checkpoint.pt` | Causal |

Only the starter CoTracker3 has a bundled `setup-model` command. For other models,
clone the URL and check out the commit in `configs/trackers.json`, install that
upstream model's extra requirements, and place its released checkpoint at the path
above. Native resolution/support/precision and source/checkpoint hashes are logged.
TAPNext++ requires its upstream packages; Track-On2 uses counted PyTorch reference
deformable attention. These are comparisons of released systems with differing
training and temporal access, not controlled architecture or speed experiments.

Advanced TAPTRv3 / Track-On-R VR campaign modules are isolated in
`tracking_benchmark/campaigns/`; they retain additional source inventories,
licensed backbone and historical artifact requirements. They are outside the
portable starter model choices.

## Separate stages, when needed

```sh
python scripts/tracking.py data --dataset robotap \
  --source data/robotap/robotap_split0.pkl --names YOUR_RELEASED_CLIP_NAME \
  --output data/prepared
python scripts/tracking.py benchmark --plan configs/my_benchmark.json \
  --output results/inference_only
python scripts/tracking.py eval --campaign results/inference_only/campaign.json \
  --output results/eval_only --overlays
```

Add `--ajrd` to `run` or `eval` for upstream TAPNext++ AJ_RD; it requires the pinned
`external/tapnet` metric source. Default scoring requires no external model source.

## Checks and clean export

```sh
python -m pytest -q tests
python scripts/export_tracking.py --output /tmp/deformable-tracking-share
```

The export copies only `configs/publication-files.txt`, including small result
visualizations, without Git history, local artifacts, agent files or IWS. Update
that manifest and `.gitignore` together when adding maintained files. Historical
files remain in the local research workspace but are absent from fresh clones.
Some metric tests need upstream TAPNet and skip when it is absent. Test discovery
never includes `external/`. See [key functions](CODEBASE.md) for extension points.
