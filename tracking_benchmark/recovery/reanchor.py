"""Splice one recovered point without changing point order or earlier frames."""
import numpy as np


def reanchor(prediction, backend, video, point, frame, xy):
    query = np.array([[0, *xy]], np.float32)
    tracks, visible, score, details = backend.track(video[frame:], query)
    if tracks.shape != (len(video)-frame, 1, 2) or visible.shape != score.shape or score.shape != tracks.shape[:2]:
        raise ValueError('Re-anchored segment has incorrect shape')
    prediction.tracks[frame:, point] = tracks[:, 0]
    prediction.visible[frame:, point] = visible[:, 0]
    prediction.score[frame:, point] = score[:, 0]
    return details
