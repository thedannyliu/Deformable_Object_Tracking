"""Features and portable inference for endpoint confirmation with a bounded wait."""
import json
from pathlib import Path

import numpy as np


SCHEMA = 'endpoint-temporal-v1'
MAX_FRAMES = 3
FEATURES = ('prefix_fraction', 'first_score', 'minimum_score', 'score_change',
            'maximum_step_over_32', 'motion_change_over_32', 'anchor_gap_over_64')


def temporal_features(pending, wh, anchor):
    scores = [candidate.visibility_score for _, candidate in pending]
    xy = np.asarray([candidate.xy for _, candidate in pending]) * (256 / np.asarray(wh))
    steps = np.diff(xy, axis=0)
    max_step = np.linalg.norm(steps, axis=1).max(initial=0)
    motion_change = np.linalg.norm(steps[-1] - steps[0]) if len(steps) == 2 else 0
    return np.array((len(pending) / MAX_FRAMES, scores[0], min(scores), scores[-1] - scores[0],
                     max_step / 32, motion_change / 32, (pending[0][0] - anchor) / 64), dtype=np.float64)


class TemporalModel:
    def __init__(self, weights, center, scale, bias, cutoff):
        self.weights = np.asarray(weights, dtype=np.float64)
        self.center = np.asarray(center, dtype=np.float64)
        self.scale = np.asarray(scale, dtype=np.float64)
        self.bias, self.cutoff = float(bias), float(cutoff)
        if (any(v.shape != (len(FEATURES),) or not np.isfinite(v).all()
                for v in (self.weights, self.center, self.scale))
                or not np.isfinite([self.bias, self.cutoff]).all() or (self.scale <= 0).any()):
            raise ValueError('Invalid temporal confirmation model')

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text())
        if (data.pop('schema') != SCHEMA or data.pop('features') != list(FEATURES)
                or data.pop('max_frames') != MAX_FRAMES):
            raise ValueError('Unsupported temporal confirmation model schema or feature order')
        return cls(**data)

    def logits(self, rows):
        return ((rows - self.center) / self.scale) @ self.weights + self.bias
