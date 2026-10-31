# Setup and usage

## Environment

Run `bash scripts/setup_tracking.sh` on a machine with Python 3.10. It creates
`.venv`, installs PyTorch 2.6.0 / torchvision 0.21.0 with CUDA 12.4 wheels, then
installs the harness dependencies. Activate with `source .venv/bin/activate`.
`requirements-lock.txt` is the original Linux research environment snapshot;
`requirements.txt` is the smaller team dependency list. The setup script has not
been executed on a clean machine as part of this cleanup.

Each upstream model can require additional packages. Install those according to
its pinned repository. Model inference requires a CUDA GPU; use your cluster's
GPU allocation commands before running `benchmark`. No Slurm account or partition
is selected by the portable entry point.

## Tracker sources and checkpoints

`configs/trackers.json` records the URLs and exact commits used in this workspace.
Clone only the model you need, then check out its recorded commit. Example:

```sh
python - <<'PY'
import json, subprocess
from pathlib import Path
spec = json.loads(Path('configs/trackers.json').read_text())['co-tracker']
subprocess.run(['git', 'clone', spec['url'], 'external/co-tracker'], check=True)
subprocess.run(['git', '-C', 'external/co-tracker', 'checkout', spec['commit']], check=True)
PY
```

Obtain released weights using the download instructions in that repository.
Place them at these exact paths (renaming a matching released file if necessary):

| Plan model | Source directory | Checkpoint | Temporal context |
|---|---|---|---|
| `cotracker3_online` | `external/co-tracker` | `checkpoints/scaled_online.pth` | Online overlapping windows, lookahead |
| `alltracker` | `external/alltracker` | `checkpoints/alltracker.pth` | Dense sliding windows, lookahead |
| `bootstapir` | `external/tapnet` | `checkpoints/bootstapir_checkpoint_v2.pt` | Offline full sequence |
| `tapnextpp` | `external/tapnet` | `checkpoints/tapnextpp_ckpt.pt` | Per-frame causal |
| `trackon2` | `external/track_on2` | `checkpoints/trackon2_dinov2_checkpoint.pt` | Per-frame causal |

These are system comparisons with different training, resolution and support
budgets. The adapters record those settings, checkpoint SHA256 and upstream Git
commit in `run.json`. No weights are distributed here. Start with CoTracker3;
TAPNext++ requires the packages specified by its upstream model. Track-On2 uses
the PyTorch reference deformable-attention backend in `relocalization_backends.py`.

Advanced VR campaign adapters also support TAPTRv3 and Track-On-R. Track-On-R
requires licensed DINOv3 weights and a local access manifest; these advanced
adapters retain historical setup requirements and are not options in the portable
`tracking.py benchmark` command.

## Data preparation

Downloads are explicit, separate from benchmark execution. This cleanup performs
no downloads. Keep the original archive and emitted quality/hash manifests.

### RoboTAP

Upstream source: [TAPNet dataset instructions](https://github.com/google-deepmind/tapnet/blob/main/tapnet/tapvid/README.md).

`python scripts/download_robotap_shard.py` downloads only the official split0
member, checks ZIP CRC and size, and writes `data/robotap/robotap_split0.pkl` plus
`download_manifest.json`. The member can still be large. Load only trusted released
pickle files. List released clip names locally:

```sh
python - <<'PY'
import pickle
with open('data/robotap/robotap_split0.pkl', 'rb') as f:
    print('\n'.join(pickle.load(f).keys()))
PY
python scripts/tracking.py data --dataset robotap \
  --source data/robotap/robotap_split0.pkl --names YOUR_RELEASED_CLIP_NAME \
  --output data/prepared
```

Each selected clip becomes `data/prepared/robotap_<released_name>/`. This adapter
uses the first eight valid annotation IDs visible at frame zero. It is a custom
subset, rather than the complete official RoboTAP query protocol.

### DOT

Obtain the official DOT archive from [the DOT dataset release](https://dataverse.orc.gmu.edu/dataset.xhtml?persistentId=doi:10.13021/orc2020/XXLVXM). Preserve its native
`scene/images/normal_view/`, `scene/template/`, `scene/coordinates/2d/` and
`scene/cam_info/` layout. Then run:

```sh
python scripts/tracking.py data --dataset dot --source data/dot/source.zip \
  --scene C01 --output data/prepared/dot_C01
```

`--max-frames` is an optional development limit. DOT reference positions are
projected released mesh vertices. Visibility is a geometric self-occlusion proxy;
external occlusion is not certified. Check `quality.json` before interpreting scores.

### VR-Folding

Source: [VR-Folding release](https://huggingface.co/datasets/robotflow/vr-folding).

The basic adapter accepts a previously acquired example package containing
`VR_Folding/vr_simulation_folding_dataset_example.zarr/Tshirt` and `source.json`
with its release `revision`:

```sh
python scripts/tracking.py data --dataset vr --source data/vr_example \
  --output data/prepared/vr_example
```

This makes a deterministic cloth-only render, using a fixed camera derived from
frame zero. It does not reproduce source RGB or robot/hands. The basic adapter's
visibility is a raster/depth proxy. For the later exact material-ray reference,
see `public_gt_ray_visibility.py` and the advanced `vr_fair_*` scripts. Those
campaigns additionally need pinned archive inventories and prior source selections;
they are retained for reproduction, not a fresh-machine quick start.

### Your own prepared data

Create the files described in [the data contract](CODEBASE.md). Inference needs
RGB, metadata and frozen queries. Evaluation additionally needs independent GT.
There is no automatic pseudo-GT generation for unlabeled video.

## Plans and execution

Copy `configs/benchmark.example.json` to a new config. Replace the example path,
`dataset` and `source_group` with values from each prepared `metadata.json`.
Use `split: dev` while selecting settings; reserve unseen source groups as
`heldout`. All cameras/exports of the same source must share one split.

```sh
python scripts/tracking.py benchmark --plan configs/my_benchmark.json \
  --output results/my_run --dry-run
python scripts/tracking.py benchmark --plan configs/my_benchmark.json \
  --output results/my_run
```

The dry run validates prepared inputs, IDs, frame mapping and split consistency;
it does not require checkpoints or CUDA. Actual execution validates assets and
runs clip/model pairs serially on the allocated GPU. Use a fresh results directory
for every attempt. The original plan and prepared data must remain available and
unchanged through evaluation. All outputs must live inside the repository because
historical adapters record repository-relative paths.

Each run writes `predictions.npz` and `run.json`. `campaign.json` records every
job and process exit status; per-run logs sit beside it. A failed subprocess makes
the portable command fail after the campaign has recorded its results.

## Evaluation

```sh
python scripts/tracking.py eval --campaign results/my_run/campaign.json \
  --output results/my_eval --overlays
```

`metrics.json` contains per-clip scores, events, provenance and failed jobs.
`overlays/<clip>/<model>/overlay.mp4` shows GT and predictions. Add `--ajrd` to
load the upstream TAPNext++ redetection metric from the pinned `external/tapnet`.
Default evaluation requires no external model repository and launches no inference.

PCK thresholds 1/2/4/8/16 use a 256×256 normalized coordinate grid. Query frames
are excluded. Visible labeled GT determines the position denominator; predicted
hidden points are still position-scored, and nonfinite predictions fail PCK.
Visibility accuracy, false-visible rate, coverage/missing rate and joint Jaccard
are separate. Unknown labels are excluded. Recovery windows are in exported frame
units; sparse labels cannot establish precise physical recovery latency.

The portable report deliberately provides per-clip measurements. Aggregate per
independent scene/trial/garment before computing source-level intervals; related
cameras and repeated renders are not independent samples. Do not pool different
datasets or compare custom-query scores with official leaderboard numbers.

## Checks

```sh
python -m pytest -q tests
```

The published suite retains metric, geometry, material-ray, query-timeline and
workflow contracts. IWS and browser/presentation checks are local research tools.
Some advanced metric checks need `external/tapnet`; run the full suite after
acquiring that pinned source. No test discovery is performed in `external/`.

## Publishing a clean snapshot

`configs/publication-files.txt` is the explicit publication allowlist. Update it
and `.gitignore` together when adding a maintained file. Local research files
remain available but are not in the release index. Export only the published tree:

```sh
python scripts/export_tracking.py --output /tmp/deformable-tracking-share
```

The destination must be new. The export contains neither `.git` history nor
local artifacts. Removing files from the current Git tree does not erase earlier
commits; use this export to initialize a separate repository if a history-free
team handoff is desired. No remote repository is changed by the export command.
