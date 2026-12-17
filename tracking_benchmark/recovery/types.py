"""Prediction and candidate contracts independent of GPU model packages."""
from dataclasses import dataclass
import numpy as np


@dataclass
class Predictions:
    tracks: np.ndarray
    visible: np.ndarray
    score: np.ndarray

    def copy(self):
        return Predictions(self.tracks.copy(), self.visible.copy(), self.score.copy())

    def validate(self):
        if (self.tracks.ndim != 3 or self.tracks.shape[-1] != 2
                or self.visible.shape != self.tracks.shape[:2]
                or self.score.shape != self.visible.shape):
            raise ValueError('Prediction shape mismatch')


@dataclass(frozen=True)
class RecoveryConfig:
    """Settings from the joint neighborhood and temporal run."""
    trigger_threshold: float = 0.6
    trigger_frames: int = 5
    max_motion256: float = 32.0
    max_recoveries_per_point: int = 3
    backward_max_frames: int = 64
    backward_error256: float = 4.0
    backward_score_threshold: float = 0.8
    neighbor_count: int = 3
