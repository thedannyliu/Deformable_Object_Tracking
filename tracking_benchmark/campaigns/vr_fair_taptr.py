"""Reuse audited TAPTRv3 inference on arbitrary frozen RGB/query manifests."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time
import numpy as np
import torch
from tracking_benchmark.adapters.run_memory_tracker import taptr
from tracking_benchmark.core.event_diagnostics import ROOT, sha


def run(a):
    if a.output.exists():
        raise ValueError('Preserve earlier attempts')
    a.output.mkdir(parents=True)
    meta = json.loads((a.clip / 'metadata.json').read_text())
    queries = json.loads(a.queries.read_text())
    for q in queries:
        assert q['clip_id'] == meta['clip_id'] and q['source_sha256'] == meta['source_sha256']
    query = np.array([[q['frame_id'], q['x'], q['y']] for q in queries], np.float32)
    assert np.all(query[:, 0] == 0)
    rgb = np.load(a.clip / 'rgb.npy', mmap_mode='r')
    frames = np.arange(len(rgb))
    torch.set_num_threads(4); torch.manual_seed(0); np.random.seed(0)
    torch.cuda.reset_peak_memory_stats(); start = time.monotonic()
    xy, visible, score, details = taptr(rgb, frames, query)
    torch.cuda.synchronize()
    assert xy.shape == (len(rgb), len(query), 2) and np.isfinite(xy).all()
    np.savez_compressed(a.output / 'predictions.npz', tracks=xy, visible=visible,
                        visibility_score=score, queries=query,
                        point_ids=np.array([q['point_id'] for q in queries]))
    record = dict(model='taptrv3', source_sha256=meta['source_sha256'],
                  query_sha256=sha(a.queries), metadata_sha256=sha(a.clip / 'metadata.json'),
                  adapter_sha256=sha(__file__), backend_adapter_sha256=sha(ROOT / 'tracking_benchmark/adapters/run_memory_tracker.py'),
                  seed=0, frames_run=len(rgb), query_start=0, wall_seconds=time.monotonic()-start,
                  gpu=torch.cuda.get_device_name(), torch=torch.__version__, job_id=os.environ.get('SLURM_JOB_ID'),
                  peak_gpu_gib=torch.cuda.max_memory_allocated()/2**30,
                  repo_commit=subprocess.check_output(['git','-C',str(ROOT/'external/TAPTR'),'rev-parse','HEAD'],text=True).strip(),
                  scope='Released streaming_forward; no future GT; global matching TODO in upstream', **details)
    (a.output / 'run.json').write_text(json.dumps(record, indent=2) + '\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model', choices=['taptrv3'], required=True)
    for x in ['clip','queries','output']: p.add_argument('--'+x,type=Path,required=True)
    run(p.parse_args())
