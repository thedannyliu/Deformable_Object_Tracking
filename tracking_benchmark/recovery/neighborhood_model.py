"""Portable inference for the learned endpoint neighborhood check."""
import json
from pathlib import Path

import numpy as np


FEATURES = ('anchor_distance_over_32', 'anchor_score', 'candidate_frame_score',
            'motion_error_over_16')
SCHEMA = 'endpoint-neighborhood-v1'
HIDDEN = 8


class NeighborhoodModel:
    def __init__(self, encoder_weight, encoder_bias, output_weight, output_bias, cutoff,
                 neighbor_count):
        self.encoder_weight = np.asarray(encoder_weight, dtype=np.float32)
        self.encoder_bias = np.asarray(encoder_bias, dtype=np.float32)
        self.output_weight = np.asarray(output_weight, dtype=np.float32)
        self.output_bias = float(output_bias)
        self.cutoff = float(cutoff)
        self.neighbor_count = neighbor_count
        shapes = (self.encoder_weight.shape, self.encoder_bias.shape, self.output_weight.shape)
        if (shapes != ((HIDDEN, len(FEATURES)), (HIDDEN,), (2 * HIDDEN + 1,))
                or any(not np.isfinite(v).all() for v in
                       (self.encoder_weight, self.encoder_bias, self.output_weight, output_bias, cutoff))
                or type(neighbor_count) is not int or neighbor_count < 1):
            raise ValueError('Invalid neighborhood model weights or neighbor count')

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text())
        if data.pop('schema') != SCHEMA or data.pop('features') != list(FEATURES):
            raise ValueError('Unsupported neighborhood model schema or feature order')
        return cls(**data)

    def logit(self, rows):
        if len(rows):
            encoded = np.maximum(rows @ self.encoder_weight.T + self.encoder_bias, 0)
            pooled = np.concatenate((encoded.mean(axis=0), encoded.max(axis=0),
                                     [len(rows) / self.neighbor_count])).astype(np.float32)
        else:
            pooled = np.zeros_like(self.output_weight)
        return float(pooled @ self.output_weight + self.output_bias)
