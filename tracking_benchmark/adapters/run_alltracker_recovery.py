"""Frozen AllTracker plus learned temporal and neighborhood checks on DiTracker endpoints; inference never reads GT."""
import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import subprocess
import time

import numpy as np
from tracking_benchmark.core.io import ROOT, sha, write_json
from tracking_benchmark.core.query_timeline import restore_timeline
from tracking_benchmark.recovery.controller import recover
from tracking_benchmark.recovery.dit_matching import EndpointCache
from tracking_benchmark.recovery.neighborhood_model import NeighborhoodModel
from tracking_benchmark.recovery.temporal_model import TemporalModel
from tracking_benchmark.recovery.types import Predictions, RecoveryConfig


def add_arguments(p):
    models = ROOT / 'configs/models'
    p.add_argument('--clip', type=Path, required=True)
    p.add_argument('--endpoint-cache', type=Path, required=True)
    p.add_argument('--neighborhood-model', type=Path, default=models / 'neighborhood_model.json')
    p.add_argument('--temporal-model', type=Path, default=models / 'temporal_model.json')
    p.add_argument('--target-point-id', help='Target ID, defaulting to the first query. Other points supply support.')
    p.add_argument('--output', type=Path, required=True)


def run(args, p):
    if args.output.exists():
        p.error('Use a fresh recovery output directory')
    query_path = args.clip / 'queries.json'
    config = RecoveryConfig()
    learned = NeighborhoodModel.load(args.neighborhood_model)
    temporal = TemporalModel.load(args.temporal_model)
    if learned.neighbor_count != config.neighbor_count:
        p.error('Neighborhood model and recovery configuration use different support counts')
    features = EndpointCache(args.endpoint_cache, args.clip, query_path)
    rgb, qs, start = features.rgb, features.queries, features.start
    metadata = json.loads((args.clip/'metadata.json').read_text())
    for q in qs:
        if any(q[k] != metadata[k] for k in ('clip_id','protocol_id','source_sha256')):
            raise ValueError('Query provenance mismatch')
    queries = np.array([[q['frame_id'],q['x'],q['y']] for q in qs], np.float32)
    point_ids = features.meta['point_ids']
    if len(set(point_ids)) != len(point_ids):
        raise ValueError('Duplicate query point IDs')
    target = args.target_point_id if args.target_point_id is not None else point_ids[0]
    if target not in point_ids:
        p.error('Target point ID absent from supplied queries')
    selected = [point_ids.index(target)]
    checkpoint = ROOT/'checkpoints/alltracker.pth'
    checkpoint_hash = sha(checkpoint)
    repo_commit = subprocess.check_output(['git','-C',str(ROOT/'external/alltracker'),'rev-parse','HEAD'], text=True).strip()
    import torch
    from tracking_benchmark.adapters.alltracker_backend import AllTrackerBackend
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA required for AllTracker inference and re-anchoring')
    torch.manual_seed(0)
    np.random.seed(0)
    torch.set_num_threads(int(os.environ.get('SLURM_CPUS_PER_TASK', 4)))
    torch.cuda.reset_peak_memory_stats()
    torch.cuda.synchronize()
    begun = time.perf_counter()
    backend = AllTrackerBackend(checkpoint)
    local_queries = queries.copy()
    local_queries[:,0] -= start
    tracks, visible, score, details = backend.track(rgb[start:], local_queries)
    baseline = Predictions(restore_timeline(tracks,start,len(rgb)),
                           restore_timeline(visible,start,len(rgb),False),
                           restore_timeline(score,start,len(rgb)))
    if baseline.tracks.shape != (len(rgb),len(qs),2):
        raise ValueError('Baseline shape mismatch')
    if not np.isfinite(baseline.score[start:]).all() or not ((baseline.score[start:] >= 0)&(baseline.score[start:] <= 1)).all():
        raise ValueError('Invalid baseline scores')
    corrected, log = recover(rgb, queries, baseline, features, backend, config, point_ids, selected,
                            neighborhood_model=learned, temporal_model=temporal)
    torch.cuda.synchronize()
    elapsed = time.perf_counter()-begun
    args.output.mkdir(parents=True)
    for name, pred in [('predictions.npz',corrected),('baseline_predictions.npz',baseline)]:
        np.savez_compressed(args.output/name, tracks=pred.tracks.astype(np.float32),
                            visible=pred.visible, visibility_score=pred.score,
                            queries=queries, point_ids=point_ids)
    write_json(args.output/'queries.json', qs)
    write_json(args.output/'recovery_log.json', dict(schema='alltracker-recovery-v1', events=log))
    write_json(args.output/'run.json', dict(model='AllTracker + frozen DiTracker recovery',
               input_metadata=metadata, frames_run=len(rgb), query_start_frame=start,
               query_sha256=features.meta['query_sha256'], rgb_sha256=features.meta['rgb_sha256'],
               checkpoint_sha256=checkpoint_hash, repo_commit=repo_commit,
               baseline_details=details, recovery_config=asdict(config),
               target_point_id=target, proposal_source='endpoint',
               cache_manifest_sha256=sha(features.manifest_path), feature_provenance=features.meta,
               baseline_predictions_sha256=sha(args.output/'baseline_predictions.npz'),
               recovery_log_sha256=sha(args.output/'recovery_log.json'),
               temporal_protocol='offline DiTracker and AllTracker segment lookahead; confirmation backfilled; not causal',
               visibility_rule='active tracker visibility preserved until an accepted restart',
               score_semantics='AllTracker visibility times confidence',
               neighborhood_model_sha256=sha(args.neighborhood_model),
               temporal_model_sha256=sha(args.temporal_model),
               inference_inputs='RGB, frozen initial queries, model weights and proposal cache only; no GT read',
               wall_seconds=elapsed, timing_scope='model load + baseline + recovery/restarts; excludes offline DiT extraction/cache validation',
               peak_gpu_allocated_gib=torch.cuda.max_memory_allocated()/2**30,
               gpu=torch.cuda.get_device_name(), torch=torch.__version__, seed=0,
               accepted_recoveries=sum(e['kind']=='accepted' for e in log)))
    print(f'Finished recovery: {args.output}', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_arguments(parser)
    run(parser.parse_args(), parser)


if __name__ == '__main__':
    main()
