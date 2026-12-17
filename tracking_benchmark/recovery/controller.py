"""Prediction-only recovery with explicit confirmation and restart limits."""
from dataclasses import asdict
import numpy as np
from tracking_benchmark.recovery.reanchor import reanchor
from tracking_benchmark.recovery.temporal_model import MAX_FRAMES, temporal_features
from tracking_benchmark.recovery.verification import reliable, verify_candidate


def recover(video, queries, baseline, features, backend, config, point_ids, point_indices=None, *,
            neighborhood_model=None, temporal_model=None, observe_prefix=None):
    """Observe candidates on the frozen track when collecting training data."""
    if observe_prefix is None and (temporal_model is None or neighborhood_model is None):
        raise ValueError('Endpoint recovery requires both learned models')
    baseline.validate()
    result = baseline.copy()
    log = []
    wh = [video.shape[2], video.shape[1]]
    for point, query in enumerate(queries):
        if point_indices is not None and point not in point_indices:
            continue
        low = 0
        uncertain = False
        pending = []
        count = 0
        anchor = int(query[0])
        for t in range(int(query[0])+1, len(video)):
            if not uncertain:
                is_reliable = reliable(result, t, point, config.trigger_threshold)
                low = 0 if is_reliable else low+1
                if is_reliable:
                    anchor = t
                if low < config.trigger_frames or count >= config.max_recoveries_per_point:
                    continue
                uncertain = True
                first_low = t-low+1
                log.append(dict(kind='trigger', point_id=str(point_ids[point]), frame=t,
                                first_uncertain_frame=first_low))
            previous = pending[-1][1] if pending else None
            candidate = features.match(t, point)
            if previous is not None and candidate is not None:
                step = (np.asarray(candidate.xy) - previous.xy) * (256 / np.asarray(wh))
                if np.linalg.norm(step) > config.max_motion256:
                    candidate = None
            if candidate is None:
                if pending:
                    log.append(dict(kind='candidate_rejected', point_id=str(point_ids[point]),
                                    frame=t, candidate_frame=pending[0][0]))
                pending = []
                continue
            pending.append((t, candidate))
            frame, first = pending[0]
            if observe_prefix is not None:
                observe_prefix(result, point, anchor, pending)
                if len(pending) == MAX_FRAMES:
                    pending = []
                continue

            score = float(temporal_model.logits(temporal_features(pending, wh, anchor)))
            temporal_details = dict(temporal_logit=score, temporal_cutoff=temporal_model.cutoff)
            if score < temporal_model.cutoff:
                if len(pending) == MAX_FRAMES:
                    log.append(dict(kind='temporal_rejected', point_id=str(point_ids[point]), frame=t,
                                    candidate_frame=frame, **temporal_details))
                    pending = []
                continue
            # Independent evidence is checked before committing a restart.
            verified, verification = verify_candidate(
                video, result, point, anchor, frame, first, backend, wh, config, neighborhood_model)
            verification.update(temporal_details)
            if not verified:
                log.append(dict(kind='verification_rejected', point_id=str(point_ids[point]),
                                frame=t, candidate_frame=frame, verification=verification))
                pending = []
                continue
            old_xy = result.tracks[frame, point].copy()
            details = reanchor(result, backend, video, point, frame, first.xy)
            log.append(dict(kind='accepted', point_id=str(point_ids[point]),
                            recovery_frame=frame, confirmation_frame=t,
                            confirmation_delay=t-frame,
                            old_position=[float(v) if np.isfinite(v) else None for v in old_xy],
                            candidate=asdict(first), restart_details=details,
                            verification=verification))
            uncertain, pending, low = False, [], 0
            count += 1
    return result, log
