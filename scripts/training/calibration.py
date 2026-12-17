"""Shared Kubric training data and reference cutoff calibration."""
import numpy as np

from tracking_benchmark.recovery.verification import nearby_support


def reference_accepts(reference, point, anchor, frame, xy, wh, config):
    scale = 256 / np.asarray(wh)
    neighbors, _ = nearby_support(reference, point, anchor, frame, scale, config,
                                  0.8)
    if len(neighbors) < 2:
        return False
    motions = reference.tracks[frame, neighbors] - reference.tracks[anchor, neighbors]
    expected = reference.tracks[anchor, point] + np.median(motions, axis=0)
    error = float(np.linalg.norm((np.asarray(xy) - expected) * scale))
    return bool(np.isfinite(error) and error <= 12.0)


def load_shards(paths, validity):
    parts = []
    for path in paths:
        with np.load(path, allow_pickle=False) as shard:
            parts.append([shard[key] for key in ('rows', validity, 'labels', 'original')])
    return tuple(np.concatenate(group) for group in zip(*parts))
