"""Cached teacher chunks, and the video sources they are made from.

One cache file per 13-frame chunk ([frame 0, up to 12 more], as the teacher sees it):
    frames   13 JPEG-encoded RGB frames (the teacher ran on the decoded JPEGs, so student and teacher see the same pixels)
    q, k     teacher Q and K, fp16, 13 x 64*heads x H/16 x W/16
    latents  teacher's scaled VAE latents, fp16, 13 x 16 x H/8 x W/8 (target for TinyCog's stem)
    trajs, visibs (Kubric only) ground-truth tracks at the chunk's frames, 13 x N x 2 and 13 x N
"""
import random
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from torch.utils.data import Dataset

VIDEO_SUFFIXES = {".mp4", ".avi", ".mov", ".mkv", ".webm"}
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}


def encode_jpeg(frame, quality=95):
    """frame: H,W,3 uint8 RGB -> bytes."""
    return cv2.imencode(".jpg", frame[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, quality])[1].tobytes()


def decode_jpeg(data):
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)[..., ::-1]


def resize_crop(frames, size, rng):
    """Resizes so the frames cover `size` (H, W), then takes one random crop for the whole clip."""
    H, W = size
    h, w = frames[0].shape[:2]
    s = max(H / h, W / w)
    frames = [cv2.resize(f, (max(W, round(w * s)), max(H, round(h * s))), interpolation=cv2.INTER_AREA)
              for f in frames]
    y = rng.randint(0, frames[0].shape[0] - H)
    x = rng.randint(0, frames[0].shape[1] - W)
    return [f[y:y + H, x:x + W] for f in frames]


def read_video(path, max_frames, stride):
    """RGB uint8 frames of a video file or a folder of images, every `stride`-th frame."""
    path = Path(path)
    if path.is_dir():
        files = sorted(p for p in path.iterdir() if p.suffix.lower() in IMAGE_SUFFIXES)[::stride][:max_frames]
        return [cv2.imread(str(p))[..., ::-1] for p in files]
    cap, frames, i = cv2.VideoCapture(str(path)), [], 0
    while len(frames) < max_frames:
        ok, frame = cap.read()
        if not ok:
            break
        if i % stride == 0:
            frames.append(frame[..., ::-1])
        i += 1
    cap.release()
    return frames


def find_videos(root):
    """Video files, and folders that directly contain images, under root."""
    root = Path(root)
    videos = [p for p in root.rglob("*") if p.suffix.lower() in VIDEO_SUFFIXES]
    folders = {p.parent for p in root.rglob("*") if p.suffix.lower() in IMAGE_SUFFIXES}
    return sorted(videos) + sorted(folders)


# Augmentations for the student's input only: the student learns to give, from a degraded clip, the teacher's
# features of the clean clip. They are deliberately different from the four corruptions that eval_ditalltracker.py
# and probe_davis.py score (gaussian_noise, defocus_blur, brightness, jpeg_compression), so those stay held out.
def shot_noise(x, s):
    lam = 60.0 / s
    return torch.poisson(x * lam) / lam


def gaussian_blur(x, s):
    sigma = 0.5 + 0.5 * s
    r = int(3 * sigma)
    k = torch.exp(-torch.arange(-r, r + 1, dtype=x.dtype) ** 2 / (2 * sigma ** 2))
    k = (k / k.sum()).view(1, 1, 1, -1).repeat(3, 1, 1, 1)
    x = F.conv2d(F.pad(x, (r, r, 0, 0), mode="reflect"), k, groups=3)
    return F.conv2d(F.pad(x, (0, 0, r, r), mode="reflect"), k.transpose(2, 3), groups=3)


def contrast(x, s):
    mean = x.mean(dim=(1, 2, 3), keepdim=True)
    return (x - mean) * (1 - 0.15 * s) + mean


def pixelate(x, s):
    H, W = x.shape[-2:]
    f = 1 - 0.12 * s
    small = F.interpolate(x, (int(H * f), int(W * f)), mode="area")
    return F.interpolate(small, (H, W), mode="nearest")


def color_jitter(x, s):
    gain = 1 + (torch.rand(1, 3, 1, 1) - 0.5) * 0.2 * s
    gray = x.mean(1, keepdim=True)
    sat = 1 + (random.random() - 0.5) * 0.4 * s
    return (gray + (x * gain - gray) * sat)


STUDENT_AUGS = [shot_noise, gaussian_blur, contrast, pixelate, color_jitter]


def augment(frames, p):
    """frames: T,3,H,W in [0,1]. With probability p, one augmentation at a random severity (1-3) for the whole clip."""
    if random.random() < p:
        frames = random.choice(STUDENT_AUGS)(frames, random.randint(1, 3))
    return frames.clamp(0, 1)


def cache_files(roots):
    files = sorted(f for root in roots for f in Path(root).glob("*.pt"))
    assert files, f"no cached chunks in {roots}"
    return files


class CachedChunks(Dataset):
    def __init__(self, files, aug_prob=0.5, with_latents=False):
        self.files = files
        self.aug_prob, self.with_latents = aug_prob, with_latents

    def __len__(self):
        return len(self.files)

    def __getitem__(self, i):
        c = torch.load(self.files[i], map_location="cpu")
        clean = torch.from_numpy(np.stack([decode_jpeg(f) for f in c["frames"]])).permute(0, 3, 1, 2).float() / 255
        out = {"images": augment(clean, self.aug_prob), "q": c["q"], "k": c["k"]}
        if self.with_latents:
            out["latents"] = c["latents"]
        if "trajs" in c:
            out["trajs"], out["visibs"] = c["trajs"], c["visibs"]
        return out


def collate(batch):
    """Stacks everything; tracks are kept only if every clip in the batch has them, cut to the smallest N."""
    out = {k: torch.stack([b[k] for b in batch]) for k in batch[0] if k not in ("trajs", "visibs")}
    if all("trajs" in b for b in batch):
        n = min(b["trajs"].shape[1] for b in batch)
        out["trajs"] = torch.stack([b["trajs"][:, :n] for b in batch])
        out["visibs"] = torch.stack([b["visibs"][:, :n] for b in batch])
    return out
