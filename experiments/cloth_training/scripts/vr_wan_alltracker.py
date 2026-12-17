"""Evaluate the two one-epoch Kubric checkpoints on frozen VR-Folding RGB."""
from cloth_paths import CLOTH_BENCHMARK
import argparse
import fcntl
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F

from train_wan_alltracker import ROOT, SHARED, WanAllTracker

AUDIT = CLOTH_BENCHMARK
QUEUE = AUDIT / "results/vr_fair100_20261028/queue/alltracker"
OUT = SHARED / "results/vr_wan_alltracker_epoch_16f"
TRAIN = SHARED / "results/wan_alltracker_epoch_16f"

from tracking_benchmark.evaluation.vr_official_metrics import score


class SlidingTracker(WanAllTracker):
    """Supply global-anchor WAN features to the released AllTracker sliding head."""

    def get_fmaps(self, images_, B, T, sw, is_training):
        assert B == 1 and not is_training
        if T == 1:  # forward_sliding starts every new clip with frame zero
            self.first_image = images_.clone()
        if T == 8:  # native stride; seven cached RGB frames supply temporal context
            window = torch.cat((self.first_image, self.previous_seven, images_), dim=0)
            keys = super().get_fmaps(window, B, 16, sw, False)[-8:]
            self.anchor = self.first_window_query
        else:
            assert T in (1, 16)
            keys = super().get_fmaps(images_, B, T, sw, False)
            if T == 16:
                self.first_window_query = self.anchor
        self.previous_seven = images_[-7:].clone()
        return keys


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_model(mode):
    path = TRAIN / mode / "latest.pt"
    expected = json.loads((TRAIN / "comparison.json").read_text())["modes"][mode]["checkpoint_sha256"]
    assert digest(path) == expected
    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    assert checkpoint["mode"] == mode and checkpoint["step"] == 496
    torch.manual_seed(12)
    model = SlidingTracker(mode, 16)
    params = {n for n, p in model.named_parameters() if p.requires_grad}
    assert params == set(checkpoint["params"])
    incompatible = model.load_state_dict(checkpoint["params"], strict=False)
    assert not incompatible.unexpected_keys and params.isdisjoint(incompatible.missing_keys)
    return model.cuda().eval(), expected


def inputs(item):
    folder = AUDIT / item["path"]
    for name, key in (("rgb.npy", "rgb"), ("queries.json", "query"), ("metadata.json", "metadata")):
        assert digest(folder / name) == item[key + "_sha256"]
    rgb = np.load(folder / "rgb.npy")
    points = json.loads((folder / "queries.json").read_text())
    queries = np.array([[p["frame_id"], p["x"], p["y"]] for p in points], np.float32)
    ids = np.array([p["point_id"] for p in points])
    assert rgb.shape == (item["frames"], 256, 256, 3) and rgb.dtype == np.uint8
    assert queries.shape == (16, 3) and (queries[:, 0] == 0).all() and len(set(ids)) == 16
    return torch.from_numpy(rgb).permute(0, 3, 1, 2)[None].cuda().float(), queries, ids


@torch.inference_mode()
def predict(model, video, queries, check=False):
    flows, vc, _, _ = model.forward_sliding(video, iters=3)
    if check:
        # Direct single-window output must match the first 16 outputs of a long clip.
        direct_flow, direct_vc, _, _ = model(video[:, :16], iters=3)
        torch.testing.assert_close(flows[:, :16], direct_flow.cpu(), atol=2e-4, rtol=1e-4)
        torch.testing.assert_close(vc[:, :16], direct_vc.cpu(), atol=2e-5, rtol=1e-4)
    xy = torch.from_numpy(queries[:, 1:])
    grid = (xy / 255 * 2 - 1)[None, :, None].expand(video.shape[1], -1, -1, -1)
    def sample(maps):
        return F.grid_sample(maps[0], grid, align_corners=True).squeeze(-1).permute(0, 2, 1)
    tracks = (xy[None] + sample(flows)).numpy()
    visconf = sample(vc).numpy()
    assert tracks.shape == (video.shape[1], 16, 2) and tracks.shape == visconf.shape
    assert np.isfinite(tracks).all() and np.isfinite(visconf).all()
    assert (visconf >= 0).all() and (visconf <= 1).all()
    prob = visconf.prod(-1)
    return dict(tracks=tracks, visibility_and_confidence=visconf, visibility_score=prob, visible=prob >= .6)


def process(mode, items, runtime):
    out = OUT / mode
    out.mkdir(parents=True, exist_ok=True)
    model, sha = load_model(mode)
    dev = next(i for i in items if i["split"] == "development")
    video, q, _ = inputs(dev)
    predict(model, video, q, check=True)
    print(mode, "first window parity passed", dev["clip"], flush=True)
    for item in items:
        if item["split"] != "evaluation":
            continue
        path = out / (item["clip"] + ".npz")
        with path.with_suffix(".lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                continue
            if path.exists():
                with np.load(path) as old:
                    assert str(old["checkpoint_sha256"]) == sha and str(old["adapter_sha256"]) == runtime["adapter_sha256"]
                continue
            video, q, ids = inputs(item)
            pred = predict(model, video, q)
            temp = path.with_suffix(".tmp")
            with temp.open("wb") as stream:
                np.savez_compressed(stream, **pred, queries=q, point_ids=ids, checkpoint_sha256=sha,
                                    **runtime, rgb_sha256=item["rgb_sha256"], query_sha256=item["query_sha256"])
            temp.replace(path)
            print(mode, item["clip"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--first", choices=["frozen", "lora"], default="frozen")
    args = parser.parse_args()
    torch.set_num_threads(2)
    items = [json.loads(p.read_text()) for p in sorted(QUEUE.glob("*.json"))]
    assert sum(i["split"] == "evaluation" for i in items) == 192
    runtime = dict(gpu=torch.cuda.get_device_name(), job=os.environ["SLURM_JOB_ID"],
                   torch_version=str(torch.__version__), adapter_sha256=digest(Path(__file__)))
    for mode in (args.first, "lora" if args.first == "frozen" else "frozen"):
        process(mode, items, runtime)
