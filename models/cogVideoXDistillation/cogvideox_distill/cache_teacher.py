"""Runs the teacher once over a set of clips and saves its Q/K (and VAE latents) per 13-frame chunk (see data.py).

Students then train from these files, so the teacher never has to share the GPU with a student. Resumable (existing
files are skipped) and shardable (--shard i --num_shards n). Run from the repo root, e.g.

    python models/cogVideoXDistillation/cogvideox_distill/cache_teacher.py --source kubric --out data/cogvideox_distill/kubric
    python models/cogVideoXDistillation/cogvideox_distill/cache_teacher.py --source videos --videos <folder> \
        --out data/cogvideox_distill/real
"""
import argparse
import random
from pathlib import Path

import numpy as np
import torch

from cogvideox_distill.common import MemoryMeter, cap_memory, chunks
from cogvideox_distill.data import decode_jpeg, encode_jpeg, find_videos, read_video, resize_crop
from cogvideox_distill.teacher import Teacher


def kubric_clips(args):
    """(name, frames uint8 T,H,W,3, trajs T,N,2, visibs T,N) from AllTracker's 24-frame Kubric clips."""
    from datasets.kubric_movif_dataset import KubricMovifDataset
    dataset = KubricMovifDataset(f"{args.data_dir}/kubric_au", crop_size=args.size, seq_len=args.frames,
                                 traj_per_sample=256, use_augs=False, shuffle=False, only_first=True)
    for i in range(args.shard, len(dataset), args.num_shards):
        if args.max_clips and i >= args.max_clips:
            break
        sample, ok = dataset[i]
        if ok:
            frames = sample.video.permute(0, 2, 3, 1).clamp(0, 255).byte().numpy()
            yield f"kubric{i:06d}", frames, sample.trajs, sample.visibs


def video_clips(args):
    """Unlabelled real videos: one clip of up to --frames frames from each video or image folder."""
    videos = find_videos(args.videos)
    print(f"found {len(videos)} videos under {args.videos}", flush=True)
    for i in range(args.shard, len(videos), args.num_shards):
        if args.max_clips and i >= args.max_clips:
            break
        frames = read_video(videos[i], args.frames, args.frame_stride)
        if len(frames) >= 2:
            yield f"video{i:06d}", np.stack(resize_crop(frames, args.size, random.Random(i))), None, None


@torch.no_grad()
def main(args):
    cap_memory()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    teacher = Teacher(lora=args.lora, heads=args.heads).cuda()
    clips = kubric_clips(args) if args.source == "kubric" else video_clips(args)
    for n, (name, frames, trajs, visibs) in enumerate(clips):
        idxs = chunks(len(frames))
        paths = [out / f"{name}_{c}.pt" for c in range(len(idxs))]
        if all(p.exists() for p in paths):
            continue
        jpegs = [encode_jpeg(f) for f in frames]
        images = torch.from_numpy(np.stack([decode_jpeg(j) for j in jpegs])).permute(0, 3, 1, 2)
        images = images.cuda()[None].float() / 255
        with MemoryMeter() as meter:
            for idx, path in zip(idxs, paths):
                latents = teacher.latents(images[:, idx])
                q, k = teacher.qk_from_latents(latents)
                item = {"frames": [jpegs[i] for i in idx], "q": q[0].half().cpu(), "k": k[0].half().cpu(),
                        "latents": latents[0].half().cpu(), "frame_ids": idx, "lora": str(args.lora)}
                if trajs is not None:
                    item["trajs"], item["visibs"] = trajs[idx].clone(), visibs[idx].clone()
                torch.save(item, path)
        if n % 20 == 0:
            print(f"{name}: {len(frames)} frames, {len(idxs)} chunks; {meter}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", choices=["kubric", "videos"], required=True)
    parser.add_argument("--out", required=True, help="output folder, e.g. data/cogvideox_distill/kubric")
    parser.add_argument("--videos", help="--source videos: folder searched for video files and image folders")
    parser.add_argument("--data_dir", default="data/alltracker")
    parser.add_argument("--lora", default="released",
                        help="released, a .safetensors file, or a DiTallTracker checkpoint or run folder")
    parser.add_argument("--heads", type=int, nargs="+", default=[2])
    parser.add_argument("--size", type=int, nargs=2, default=[384, 512], help="H W")
    parser.add_argument("--frames", type=int, default=24)
    parser.add_argument("--frame_stride", type=int, default=2, help="--source videos: keep every n-th frame")
    parser.add_argument("--max_clips", type=int, default=0, help="0: all")
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--num_shards", type=int, default=1)
    main(parser.parse_args())
