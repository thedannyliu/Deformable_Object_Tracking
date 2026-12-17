"""Reusable released AllTracker inference, with unchanged resize/sampling rules."""
from pathlib import Path
import sys
import time
import cv2
import numpy as np
import torch
import torch.nn.functional as F
from tracking_benchmark.core.geometry_bridge import resize_matrix, transform_uv

ROOT = Path(__file__).resolve().parents[2]


class AllTrackerBackend:
    def __init__(self, checkpoint):
        sys.path.insert(0, str(ROOT / 'external/alltracker'))
        from nets.alltracker import Net
        # The full checkpoint replaces all weights: avoid a redundant ImageNet download.
        self.model = Net(16, init_weights=False)
        state = torch.load(checkpoint, map_location='cpu', weights_only=False)
        self.model.load_state_dict(state['model'], strict=True)
        self.model = self.model.cuda().eval()

    def track(self, rgb, q):
        q = np.asarray(q, np.float32)
        if not len(rgb) or q.ndim != 2 or q.shape[1] != 3 or not len(q):
            raise ValueError('Expected nonempty video and [N,3] queries')
        if not np.isfinite(q).all() or not np.all(q[:, 0] == 0):
            raise ValueError('Backend queries must anchor segment frame zero')
        h, w = rgb.shape[1:3]
        if not ((q[:, 1:] >= 0).all() and (q[:, 1:] < [w, h]).all()):
            raise ValueError('Query outside segment image')
        if len(rgb) == 1:
            xy = q[None, :, 1:].copy()
            score = np.ones(xy.shape[:2], np.float32)
            return xy, score.astype(bool), score, {'single_frame': True}

        frames, height, width, _ = rgb.shape
        w = 512
        h = round(height * w / width / 8) * 8
        resize = resize_matrix([width, height], [w, h])
        uv = transform_uv(q[:, 1:], resize).astype(np.float32)
        video = np.stack([cv2.resize(np.asarray(f), (w, h), interpolation=cv2.INTER_LINEAR) for f in rgb])
        tensor = torch.from_numpy(video).permute(0, 3, 1, 2)[None].float().cuda()
        torch.cuda.synchronize()
        started = time.perf_counter()
        with torch.inference_mode():
            flows, visconf, _, _ = self.model.forward_sliding(tensor, iters=4, sw=None, is_training=False)
        torch.cuda.synchronize()
        elapsed = time.perf_counter() - started

        # The two-frame path returns only the correspondence to frame one.
        if frames == 2 and flows.shape == (1, 2, h, w) and visconf.shape == flows.shape:
            flows = torch.stack([torch.zeros_like(flows), flows], dim=1)
            visconf = torch.stack([torch.ones_like(visconf), visconf], dim=1)
        if flows.shape != (1, frames, 2, h, w) or visconf.shape != flows.shape:
            raise ValueError('Unexpected AllTracker flow or confidence shape')

        grid = torch.from_numpy(uv / [w-1, h-1] * 2 - 1).float()[None, :, None, :]

        def sample(field):
            points = grid.expand(len(field), -1, -1, -1)
            values = F.grid_sample(field.cpu(), points, align_corners=True)
            return values.squeeze(-1).permute(0, 2, 1).numpy()

        tracks, scores = [], []
        inverse = np.linalg.inv(resize)
        for start in range(0, frames, 16):
            flow = sample(flows[0, start:start+16])
            conf = sample(visconf[0, start:start+16])
            tracks.append(transform_uv(flow + uv, inverse))
            scores.append(conf[..., 0] * conf[..., 1])
        score = np.concatenate(scores)
        details = dict(internal_hw=[h, w], visibility_threshold=0.6, core_forward_seconds=elapsed,
                       tracking_mode='dense_sliding_window16_step8', dense_query_sampling='bilinear')
        return np.concatenate(tracks), score >= 0.6, score, details
