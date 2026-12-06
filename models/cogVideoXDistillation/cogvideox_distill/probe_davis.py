"""Zero-shot matching probe: tracks TAP-Vid-DAVIS points with an extractor's Q/K alone (no tracker head).

Each query's Q (at its first visible frame) is matched against every frame's K, as one CogVideoX attention head would;
the track is the argmax token, refined by a soft-argmax over its 3x3 neighbours. This is a cheap check of what a
student keeps of the teacher, on real video and under the 4 held-out corruptions. Only delta_avg is meaningful: the
probe predicts no occlusion. Also prints each extractor's speed and peak memory. Run from the repo root:

    python models/cogVideoXDistillation/cogvideox_distill/probe_davis.py teacher checkpoints/cogvideox_distill/<exp>/student-0020000.pt
"""
import argparse

import numpy as np
import torch
import torch.nn.functional as F

from cogvideox_distill.common import GIB, MemoryMeter, cap_memory, chunked_qk
from cogvideox_distill.extractors import load_extractor
from cogvideox_distill.metrics import compute_tapvid_metrics
from datasets.davisdataset import DavisDataset
from ditalltracker.corruptions import CORRUPTIONS

SIZE = (384, 512)


def track_by_matching(q, k, queries, stride=16, radius=1):
    """q, k: T,C,h,w. queries: N,3 as (t, x, y) in pixels. Returns tracks T,N,2 (x, y) in pixels."""
    T, C, h, w = k.shape
    t_q = queries[:, 0].long()
    x = (queries[:, 1] + 0.5) / (w * stride) * 2 - 1
    y = (queries[:, 2] + 0.5) / (h * stride) * 2 - 1
    qa = torch.stack([F.grid_sample(q[t][None], torch.stack([xx, yy]).view(1, 1, 1, 2), align_corners=False)[0, :, 0, 0]
                      for t, xx, yy in zip(t_q, x, y)])  # N,C
    logits = torch.einsum("nc,tcj->ntj", qa, k.flatten(2)) / C ** 0.5  # N,T,h*w
    best = logits.argmax(-1)
    by, bx = best // w, best % w
    gy, gx = torch.meshgrid(torch.arange(h, device=q.device), torch.arange(w, device=q.device), indexing="ij")
    window = ((gy.flatten() - by[..., None]).abs() <= radius) & ((gx.flatten() - bx[..., None]).abs() <= radius)
    p = logits.masked_fill(~window, float("-inf")).softmax(-1)
    centre_x, centre_y = (gx.flatten().float() + 0.5) * stride - 0.5, (gy.flatten().float() + 0.5) * stride - 0.5
    return torch.stack([(p * centre_x).sum(-1), (p * centre_y).sum(-1)], -1).transpose(0, 1)  # T,N,2


def probe(extractor, dataset, corruption, severity, max_videos):
    scores, seconds, frames, peak = [], 0.0, 0, 0
    for i in range(min(len(dataset), max_videos or len(dataset))):
        sample, _ = dataset[i]
        video = sample.video
        if corruption != "clean":
            np.random.seed(i)  # every extractor sees the same noise, as in eval_ditalltracker.py
            raw = video.permute(0, 2, 3, 1).numpy().astype(np.uint8)
            video = torch.from_numpy(np.stack([np.uint8(CORRUPTIONS[corruption](f, severity)) for f in raw]))
            video = video.permute(0, 3, 1, 2).float()
        with MemoryMeter() as meter:
            q, k = chunked_qk(extractor, video.cuda()[None] / 255)
        seconds, frames, peak = seconds + meter.seconds, frames + video.shape[0], max(peak, meter.device)
        trajs, visibs = sample.trajs, sample.visibs  # T,N,2 and T,N
        first = visibs.argmax(0)  # first visible frame of each track
        xy = trajs[first, torch.arange(trajs.shape[1])]
        queries = torch.cat([first[:, None].float(), xy], 1).cuda()
        tracks = track_by_matching(q[0], k[0], queries).cpu()
        m = compute_tapvid_metrics(
            query_points=torch.cat([first[:, None].float(), xy[:, [1, 0]]], 1)[None].numpy(),  # t, y, x
            gt_occluded=(visibs < 0.5).T[None].numpy(), gt_tracks=trajs.transpose(0, 1)[None].numpy(),
            pred_occluded=np.zeros((1, *visibs.T.shape), bool), pred_tracks=tracks.transpose(0, 1)[None].numpy(),
            query_mode="first", crop_size=SIZE)
        scores.append(m["average_pts_within_thresh"].item())
    return 100 * np.mean(scores), seconds / frames, peak


if __name__ == "__main__":
    torch.set_grad_enabled(False)
    parser = argparse.ArgumentParser()
    parser.add_argument("extractors", nargs="+", help="teacher, teacher:<lora>, or student checkpoint files")
    parser.add_argument("--conditions", nargs="+", default=["clean", *CORRUPTIONS])
    parser.add_argument("--severity", type=int, default=2)
    parser.add_argument("--max_videos", type=int, default=0, help="0: all 30")
    args = parser.parse_args()

    cap_memory()
    dataset = DavisDataset("data/tapvid_davis", crop_size=SIZE)
    for spec in args.extractors:
        extractor = load_extractor(spec).cuda()
        for condition in args.conditions:
            d_avg, s_per_frame, peak = probe(extractor, dataset, condition, args.severity, args.max_videos)
            print(f"{spec} {condition}: d_avg {d_avg:.1f}  ({1000 * s_per_frame:.0f} ms/frame, "
                  f"peak {peak / GIB:.2f} GiB on device)", flush=True)
        del extractor
        torch.cuda.empty_cache()
