"""Evaluate AllTracker or DiTAllTracker checkpoints on TAP-Vid-DAVIS, clean and corrupted, or on the CoTracker3
Kubric videos held out from train_kubric_frac.py (--data kubric_val; one fixed 24-frame clip per video).

Reuses AllTracker's evaluation (test_dense_on_sparse.py) and its TAP-Vid metrics (utils/misc.py). Run from the repo root.
"""
import argparse
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

from datasets.cotracker_kubric_dataset import kubric_val_dataset
from datasets.davisdataset import DavisDataset
from ditalltracker.corruptions import CORRUPTIONS
from ditalltracker.net import DiTAllTracker
from nets.alltracker import Net
from test_dense_on_sparse import forward_batch


def load_model(path):
    path = Path(path)
    if path.is_dir():
        path = max(path.glob("model-*.pth"))  # zero-padded step numbers
    print("checkpoint", path)
    state = torch.load(path, map_location="cpu")["model"]
    if any("convc1_dit" in k for k in state):
        model = DiTAllTracker("checkpoints/cogvideox-2b")
        model.load_weights(state)
    else:
        model = Net(16)
        model.load_state_dict(state)
    return model.cuda().eval()


def evaluate(model, dataset, corruption, severity):
    args = SimpleNamespace(image_size=dataset.crop_size, inference_iters=4)
    scores = []
    for i in range(len(dataset)):
        np.random.seed(i)  # fixed clips and points, for datasets that sample them
        torch.manual_seed(i)
        sample, _ = dataset[i]
        if corruption != "clean":
            np.random.seed(i)  # every model sees the same noise
            frames = sample.video.permute(0, 2, 3, 1).numpy().astype(np.uint8)
            frames = np.stack([np.uint8(CORRUPTIONS[corruption](f, severity)) for f in frames])
            sample.video = torch.from_numpy(frames).permute(0, 3, 1, 2).float()
        for name in ("video", "trajs", "visibs", "valids"):
            setattr(sample, name, getattr(sample, name)[None])
        sample.video = sample.video.cuda()
        metrics = forward_batch(sample, model, args, SimpleNamespace(save_this=False))
        scores.append([metrics[k].item() for k in ("aj", "d_avg", "oa")])
    return 100 * np.mean(scores, axis=0)


if __name__ == "__main__":
    torch.set_grad_enabled(False)
    parser = argparse.ArgumentParser()
    parser.add_argument("checkpoints", nargs="+", help="checkpoint files, or training run folders (latest step)")
    parser.add_argument("--data", choices=["davis", "kubric_val"], default="davis")
    parser.add_argument("--conditions", nargs="+", help="default: clean and every corruption on davis, clean on kubric_val")
    parser.add_argument("--severity", type=int, default=2)
    args = parser.parse_args()

    if args.data == "davis":
        dataset = DavisDataset("data/tapvid_davis", crop_size=(384, 512))
    else:
        dataset = kubric_val_dataset()
    conditions = args.conditions or (["clean", *CORRUPTIONS] if args.data == "davis" else ["clean"])
    for path in args.checkpoints:
        model = load_model(path)
        for condition in conditions:
            aj, d_avg, oa = evaluate(model, dataset, condition, args.severity)
            print(f"{path} {condition}: AJ {aj:.1f}  d_avg {d_avg:.1f}  OA {oa:.1f}", flush=True)
