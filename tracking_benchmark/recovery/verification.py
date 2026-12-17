"""Learned neighborhood check followed by backward tracking to the anchor."""
import numpy as np


def reliable(prediction, frame, point, threshold):
    return (bool(prediction.visible[frame, point])
            and np.isfinite(prediction.tracks[frame, point]).all()
            and np.isfinite(prediction.score[frame, point])
            and prediction.score[frame, point] >= threshold)


def nearby_support(reference, point, anchor, frame, scale, config, score_threshold):
    neighbors = [j for j in range(reference.tracks.shape[1]) if j != point
                 and reliable(reference, anchor, j, config.trigger_threshold)
                 and reliable(reference, frame, j, score_threshold)]
    distances = np.linalg.norm(
        (reference.tracks[anchor, neighbors] - reference.tracks[anchor, point]) * scale, axis=1)
    nearest = np.argsort(distances, kind='stable')[:config.neighbor_count]
    return np.asarray(neighbors, dtype=int)[nearest], distances[nearest]


def neighborhood_features(reference, point, anchor, frame, xy, wh, config):
    scale = 256 / np.asarray(wh)
    neighbors, distances = nearby_support(reference, point, anchor, frame, scale, config,
                                          config.trigger_threshold)
    motion = reference.tracks[frame, neighbors] - reference.tracks[anchor, neighbors]
    proposed = np.asarray(xy) - reference.tracks[anchor, point]
    residual = np.linalg.norm((motion - proposed) * scale, axis=1)
    return np.column_stack((distances / 32, reference.score[anchor, neighbors],
                            reference.score[frame, neighbors], residual / 16)).astype(np.float32)


def verify_candidate(video, reference, point, anchor, frame, candidate, backend, wh, config,
                     neighborhood_model):
    rows = neighborhood_features(reference, point, anchor, frame, candidate.xy, wh, config)
    logit = neighborhood_model.logit(rows)
    details = dict(neighbor_count=len(rows), neighborhood_logit=logit,
                   neighborhood_cutoff=neighborhood_model.cutoff)
    if logit < neighborhood_model.cutoff:
        return False, dict(details, rejection='learned_neighborhood')

    scale = 256 / np.asarray(wh)
    if frame-anchor+1 > config.backward_max_frames:
        return False, dict(details, rejection='backward_window_exceeded')
    reverse = np.ascontiguousarray(video[anchor:frame+1][::-1])
    tracks, visible, score, _ = backend.track(
        reverse, np.array([[0, *candidate.xy]], np.float32))
    expected_shape = (len(reverse), 1)
    if tracks.shape != (*expected_shape, 2) or visible.shape != expected_shape or score.shape != expected_shape:
        raise ValueError('Backward verifier prediction shape mismatch')
    endpoint = float(np.linalg.norm((tracks[-1, 0]-reference.tracks[anchor, point])*scale))
    limit = config.backward_error256
    checkpoint_score = float(score[-1, 0])
    details.update(backward_error256=endpoint,
                   backward_checkpoint_score=checkpoint_score,
                   backward_error_limit256=limit)
    if (not np.isfinite(tracks).all() or not np.isfinite(score).all()
            or not visible[-1, 0] or checkpoint_score < config.backward_score_threshold
            or not np.isfinite(endpoint)
            or endpoint > limit):
        return False, dict(details, rejection='backward_consistency')
    return True, details
