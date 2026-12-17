"""One bounded Slurm GPU worker per released tracker; immutable queued attempts.

Locally trained models (configs/ditalltracker_models.json, ids <name>_512 / <name>_256) run through
adapters/run_ditalltracker.py in their own interpreter. Before every run the clip's queries, metadata,
RGB and GT files are checked against the SHA256s the job was queued with, so a model only ever sees
the exact frames and queries that the published and team results were scored on.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from tracking_benchmark.core.extra_models import load_extra_models
from tracking_benchmark import repository_relative_path
from tracking_benchmark.dispatch import module_for_script

ROOT = Path(__file__).resolve().parents[2]
MODELS = ['cotracker3_online', 'alltracker', 'tapnextpp', 'trackonr', 'bootstapir', 'taptrv3']


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + f'.{os.getpid()}.tmp')
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')
    os.replace(temporary, path)


def command(model, clip, output):
    extra = load_extra_models()
    if model in extra:  # locally trained models run in their own env (configs/ditalltracker_models.json)
        return [extra[model]['python'] or sys.executable, '-m', module_for_script('run_ditalltracker.py'),
                '--model', model, '--clip', str(clip), '--queries', str(clip / 'queries.json'), '--output', str(output)]
    script = ('run_relocalization_baseline.py' if model == 'tapnextpp' else
              'run_trackonr_baseline.py' if model == 'trackonr' else
              'vr_fair_taptr.py' if model == 'taptrv3' else 'run_rgb_tracker.py')
    return [sys.executable, '-m', module_for_script(script), '--model', model,
            '--clip', str(clip), '--queries', str(clip / 'queries.json'), '--output', str(output)]


def run(root, model, budget, reuse_root=None, max_jobs=0, exit_if_idle=False, skip_if_locked=False):
    locks=root/'worker_locks';locks.mkdir(parents=True,exist_ok=True)
    with (locks/(model+'.lock')).open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX | (fcntl.LOCK_NB if skip_if_locked else 0))
        except BlockingIOError:return 75
        _run(root,model,budget,reuse_root,max_jobs,exit_if_idle)
    return 0


def _run(root, model, budget, reuse_root=None, max_jobs=0, exit_if_idle=False):
    root = root.resolve()
    state_path = root / 'workers' / f'{model}.json'
    state = dict(model=model, status='waiting_for_prepared_data', jobs=[],
                 slurm_job_id=os.environ.get('SLURM_JOB_ID'), host=os.uname().nodename,
                 started_unix=time.time(), adapter_sha256=sha(__file__))
    write(state_path, state)
    deadline = time.monotonic() + budget
    queue = root / 'queue' / model
    queue.mkdir(parents=True, exist_ok=True)
    reusable = {}
    if reuse_root:
        for previous in (reuse_root / 'job_results' / model).glob('*.json'):
            old = json.loads(previous.read_text())
            if old['status'] == 'completed':
                reusable[old['clip']] = (old, previous)
    while time.monotonic() < deadline:
        if max_jobs and len(state['jobs'])>=max_jobs:
            state['status']='batch_limit_reached';break
        if (root / 'STOP.json').exists():
            state['status'] = 'stopped_by_campaign'; break
        pending = [p for p in sorted(queue.glob('*.json'))
                   if not (root / 'job_results' / model / p.name).exists()]
        if not pending:
            if (root / 'queue_closed.json').exists():
                state['status'] = 'completed' if all(j['status'] == 'completed' for j in state['jobs']) else 'completed_with_failures'
                break
            if exit_if_idle:
                state['status']='idle';break
            time.sleep(3)
            continue
        path = pending[0]
        item = json.loads(path.read_text())
        clip = ROOT / item['path']
        assert sha(clip / 'queries.json') == item['query_sha256']
        assert sha(clip / 'metadata.json') == item['metadata_sha256']
        assert sha(clip / 'rgb.npy') == item['rgb_sha256'], f"{item['clip']}: rgb.npy differs from the queued input"
        assert sha(clip / 'gt.npz') == item['gt_sha256'], f"{item['clip']}: gt.npz differs from the queued input"
        if item['clip'] in reusable:
            old, previous = reusable[item['clip']]
            for key in ['model', 'split', 'source_group', 'query_sha256', 'gt_sha256', 'rgb_sha256', 'metadata_sha256']:
                assert old[key] == (model if key == 'model' else item[key]), f'Reuse mismatch: {key}'
            assert sha(ROOT / old['output'] / 'predictions.npz') == old['predictions_sha256']
            assert sha(ROOT / old['output'] / 'run.json') == old['run_sha256']
            record = dict(old, reused_from=str(previous), reused_by_job_id=os.environ.get('SLURM_JOB_ID'))
            write(root / 'job_results' / model / path.name, record)
            state['jobs'].append(record)
            write(state_path, state)
            continue
        base = root / 'runs' / model / item['clip']
        output = base
        attempt = 1
        while output.exists():
            output = base.with_name(base.name + f'_attempt{attempt}'); attempt += 1
        output.parent.mkdir(parents=True, exist_ok=True)
        cmd = command(model, clip, output)
        log = root / 'logs' / f'{model}_{output.name}.log'
        log.parent.mkdir(parents=True, exist_ok=True)
        record = dict(item, model=model, status='running', command=cmd,
                      output=str(repository_relative_path(output, ROOT)), log=str(repository_relative_path(log, ROOT)),
                      job_id=os.environ.get('SLURM_JOB_ID'), started_unix=time.time())
        state['status'] = 'running'; state['current'] = record
        write(state_path, state)
        start = time.monotonic()
        with log.open('w') as f:
            try:
                result = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT,
                                        timeout=min(1200, max(1, deadline - time.monotonic())))
                code = result.returncode
            except subprocess.TimeoutExpired:
                code = 124
        record.update(status='completed' if code == 0 else 'failed', exit_code=code,
                      process_seconds=time.monotonic() - start)
        if code == 0:
            try:
                import numpy as np
                p = np.load(output / 'predictions.npz')
                rgb = np.load(clip / 'rgb.npy', mmap_mode='r')
                q = json.loads((clip / 'queries.json').read_text())
                expected = np.array([[x['frame_id'], x['x'], x['y']] for x in q])
                assert p['tracks'].shape == (len(rgb), len(q), 2)
                assert p['visible'].shape == (len(rgb), len(q))
                assert np.isfinite(p['tracks']).all()
                assert list(map(str, p['point_ids'])) == [x['point_id'] for x in q]
                np.testing.assert_allclose(p['queries'], expected, atol=1e-4, rtol=0)
                error = np.linalg.norm(p['tracks'][0] - expected[:, 1:], axis=-1)
                record.update(initial_prediction_max_error256=float(error.max()),
                              predictions_sha256=sha(output / 'predictions.npz'),
                              run_sha256=sha(output / 'run.json'), shape_validation='passed')
                assert error.max() < 2, 'Gross initialization error; inspect before evaluation'
            except Exception as e:
                record.update(status='validation_failed', validation_error=repr(e))
        write(root / 'job_results' / model / path.name, record)
        state['jobs'].append(record); state.pop('current', None)
        write(state_path, state)
        print(json.dumps({k:record[k] for k in ['model','clip','status','process_seconds']}), flush=True)
    else:
        state['status'] = 'budget_expired'
    write(state_path, state)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--model', choices=MODELS + sorted(load_extra_models()), required=True)
    p.add_argument('--budget-seconds', type=int, default=12000)
    p.add_argument('--reuse-root', type=Path)
    p.add_argument('--max-jobs',type=int,default=0)
    p.add_argument('--exit-if-idle',action='store_true')
    p.add_argument('--skip-if-locked',action='store_true')
    p.add_argument('--wait-for-model-root', type=Path,
                   help='Wait for the previous worker on this same allocated GPU to finish')
    a = p.parse_args()
    if a.wait_for_model_root:
        previous_state = a.wait_for_model_root / 'workers' / f'{a.model}.json'
        wait_deadline = time.monotonic() + 3600
        while True:
            previous = json.loads(previous_state.read_text())
            if previous['status'] in ['completed', 'completed_with_failures', 'budget_expired', 'stopped_by_campaign']:
                break
            if time.monotonic() > wait_deadline:
                raise TimeoutError('Prior worker did not finish within one hour')
            time.sleep(5)
    sys.exit(run(a.root, a.model, a.budget_seconds, a.reuse_root,a.max_jobs,a.exit_if_idle,a.skip_if_locked))
