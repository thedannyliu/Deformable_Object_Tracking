# Learned endpoint recovery

AllTracker tracks one target and its support points. After five unreliable frames,
the temporal model evaluates up to three DiTracker endpoints. The neighborhood
model checks the proposed motion against nearby support tracks. AllTracker
then tracks backward to the last reliable anchor before restarting the target.
The support tracks stay fixed. Both trained models are in `configs/models/`.

## Setup

Use CUDA PyTorch and torchvision in `.venv`, then install
`.venv/bin/python -m pip install -r requirements-recovery.txt`. Set up these local
checkouts and weights from the upstream projects.

| Checkout | Revision | Files |
| --- | --- | --- |
| [AllTracker](https://github.com/aharley/alltracker) in `external/alltracker` | `e7553135e7b361590dbccd10e2b274b024f41cd6` | `checkpoints/alltracker.pth` |
| [DiTracker](https://github.com/cvlab-kaist/DiTracker) in `external/DiTracker` | `54fe2978e94300ad1c0f4ede7e4fad0f4d317327` | `model.pth` and `pytorch_lora_weights.safetensors` in `external/DiTracker/checkpoint/` |
| [TAPNet](https://github.com/google-deepmind/tapnet) in `external/tapnet` | `c2cbab81cc06092b5f05bfe2da7bfec54e2079c9` | Optional for the metric parity test |

DiTracker uses a separate environment with its own Diffusers build. Set
`DIT_MODEL_PATH` to a local snapshot of `THUDM/CogVideoX-2b`.

```sh
python3.11 -m venv .venv-dit
.venv-dit/bin/python -m pip install torch==2.6.0 torchvision==0.21.0 \
  transformers==4.49.0 peft==0.14.0 accelerate sentencepiece protobuf \
  safetensors einops numpy opencv-python-headless
.venv-dit/bin/python -m pip install -e external/DiTracker/diffusers
```

## Run one point

From the repo root, prepare one point and a fixed 4×4 support grid from a trusted
official TAP-Vid DAVIS archive. Use fresh cache and output directories.

```sh
clip=$(.venv/bin/python -m tracking_benchmark.data.tapvid_davis \
  data/tapvid_davis/raw/tapvid_davis.zip blackswan --index 0)
.venv-dit/bin/python scripts/extract_endpoints.py --clip "$clip" \
  --model-path "$DIT_MODEL_PATH" --output results/endpoints
.venv/bin/python -m tracking_benchmark recover --clip "$clip" \
  --endpoint-cache results/endpoints --output results/recovered
```

Other prepared clips need `rgb.npy` (uint8, T×H×W×3), `metadata.json` and
`queries.json`. Each query shares `clip_id`, `protocol_id` and `source_sha256`
with the metadata and supplies a unique `point_id`, a common `frame_id` and
pixel coordinates `x` and `y`. The first query is the target unless
`--target-point-id` selects another. Outputs include corrected and baseline
predictions, the recovery log and run metadata. Recovery uses future frames.

## Retrain on Kubric

Each numbered folder contains PNGs in `frames/`, plus
`<id>_trajs_2d.npy` and `<id>_visibility.npy`. Training uses the original
neighborhood acceptance rule to calibrate the learned cutoffs.

```sh
for gate in neighborhood temporal; do
  .venv/bin/python scripts/training/train.py --dataset "$KUBRIC" \
    --model-path "$DIT_MODEL_PATH" --heuristic "$gate" --session "results/$gate"
done
```

Pass the exported JSON files via `--neighborhood-model` and `--temporal-model`.
Run CPU tests with `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest`.
