"""Prepare/run privileged requery probes only after dense human identity review.

Default: prepare commands, without GPU inference. --execute requires a Slurm GPU
allocation. Outputs remain separate from historical baselines and rankings.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

from event_diagnostics import ROOT, read_json, sha, validate_review, write_json, position_metrics

MODELS = ('alltracker', 'cotracker3_online')


def eligible_events(pack, review):
    confirmed = validate_review(pack, review)
    events = [e for e in confirmed if e['kind'] == 'reappearance_candidate'
              and e['adjudication']['identity_definition'] in ('surface_side', 'through_thickness')]
    if not events:
        raise ValueError('No human-confirmed material reappearance event; inference is blocked')
    return events


def validate_inputs(pack, events):
    manifest_path = ROOT / pack['manifest']
    if sha(manifest_path) != pack['manifest_sha256']:
        raise ValueError('Baseline manifest changed since review-pack creation')
    manifest = read_json(manifest_path)
    for e in events:
        spec = manifest['clips'][e['clip']]
        prepared = ROOT / spec['prepared']
        pairs = [(ROOT / spec['reference'], e['reference_sha256']),
                 (ROOT / spec['queries'], e['query_sha256']),
                 (prepared / 'metadata.json', e['metadata_sha256']),
                 (prepared / 'frame_mapping.csv', e['frame_mapping_sha256'])]
        metadata = read_json(prepared / 'metadata.json')
        pairs.append((ROOT / metadata['source_path'], e['source_sha256']))
        for path, expected in pairs:
            if sha(path) != expected:
                raise ValueError(f'Changed input: {path}')
    return manifest


def prepare(pack_path, review_path, output, horizon="reviewed"):
    if horizon not in ("reviewed", "clip_end"):
        raise ValueError("Unknown inference horizon")
    pack, review = read_json(pack_path), read_json(review_path)
    events = eligible_events(pack, review)
    manifest = validate_inputs(pack, events)
    if output.exists():
        raise ValueError('Output already exists; choose a new campaign directory')
    output.mkdir(parents=True)
    jobs = []
    for e in events:
        labels = e['adjudication']['labels']
        anchor = labels[0]
        for model in MODELS:
            folder = output / e['event_id'] / model
            folder.mkdir(parents=True)
            query = dict(e['query'], frame_id=anchor['frame_id'], x=anchor['x'], y=anchor['y'])
            query_path = folder / 'oracle_queries.json'
            write_json(query_path, [query])
            baseline = next(m for m in manifest['methods'] if m['id'] == model)['runs'][e['clip']]['path']
            command = [sys.executable, str(ROOT / 'scripts/run_rgb_tracker.py'), '--model', model,
                       '--clip', str(ROOT / e['prepared']), '--queries', str(query_path.resolve()),
                       '--output', str((folder / 'run').resolve()), '--max-frames', str(e['total_frames'] if horizon == 'clip_end' else labels[-1]['frame_id'] + 1)]
            jobs.append(dict(event_id=e['event_id'], model=model, point_id=e['point_id'],
                             anchor=anchor['frame_id'], labels=labels[1:], baseline=baseline,
                             baseline_prediction_sha256=sha(ROOT / baseline / 'predictions.npz'),
                             baseline_run_sha256=sha(ROOT / baseline / 'run.json'),
                             query_sha256=sha(query_path), working_wh=e['working_wh'],
                             output=str((folder / 'run').resolve()), command=command, status='prepared'))
    campaign = dict(schema='oracle-event-campaign-v1', oracle=True, horizon=horizon, pack_id=pack['pack_id'],
                    pack_path=str(pack_path.resolve()), pack_sha256=sha(pack_path),
                    review_path=str(review_path.resolve()), review_sha256=sha(review_path),
                    adapter_sha256=sha(ROOT / 'scripts/run_rgb_tracker.py'),
                    repo_commit=subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip(),
                    scope='GT-requery diagnostic, not a deployable method or fair new-method ranking.',
                    confounders=['Later GT position is supplied', 'History/temporal context changes',
                                 'Single reviewed query replaces original joint human query set',
                                 ('Follow-up truncated at 16 frames; original baselines retain original context'
                                  if horizon == 'reviewed' else 'Both conditions end at clip end, but start/history and query count differ')], jobs=jobs)
    write_json(output / 'campaign.json', campaign)
    return campaign


def execute(campaign_path):
    campaign = read_json(campaign_path)
    if not os.environ.get('SLURM_JOB_ID'):
        raise RuntimeError('Execute inside a Slurm GPU allocation')
    for field in ('pack', 'review'):
        if sha(campaign[f'{field}_path']) != campaign[f'{field}_sha256']:
            raise ValueError(f'{field} changed after preparation')
    pack, review = read_json(campaign['pack_path']), read_json(campaign['review_path'])
    validate_inputs(pack, eligible_events(pack, review))
    if sha(ROOT / 'scripts/run_rgb_tracker.py') != campaign['adapter_sha256']:
        raise ValueError('RGB adapter changed after campaign preparation')
    for job in campaign['jobs']:
        if job['status'] != 'prepared':
            raise ValueError('Campaign is not pristine; preserve attempts and prepare a new output')
        if sha(Path(job['output']).parent / 'oracle_queries.json') != job['query_sha256']:
            raise ValueError('Oracle queries changed after preparation')
    for job in campaign['jobs']:
        folder = Path(job['output']).parent
        job['status'] = 'running'
        job['slurm_job_id'] = os.environ['SLURM_JOB_ID']
        write_json(campaign_path, campaign)
        with (folder / 'inference.log').open('x') as log:
            result = subprocess.run(job['command'], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
        job['exit_code'] = result.returncode
        job['status'] = 'completed' if result.returncode == 0 else 'failed'
        if result.returncode == 0:
            run_path = Path(job['output']) / 'run.json'
            meta = read_json(run_path)
            meta.update(oracle=True, query_mode='Privileged GT requery at human-confirmed reappearance',
                        scope=campaign['scope'], review_sha256=campaign['review_sha256'],
                        pack_id=campaign['pack_id'], event_id=job['event_id'])
            write_json(run_path, meta)
        write_json(campaign_path, campaign)
        if result.returncode:
            raise RuntimeError(f"Inference failed: {job['event_id']} {job['model']}; see {folder / 'inference.log'}")


def score(campaign_path):
    campaign = read_json(campaign_path)
    for field in ('pack', 'review'):
        if sha(campaign[f'{field}_path']) != campaign[f'{field}_sha256']:
            raise ValueError(f'{field} changed after preparation')
    pack, review = read_json(campaign['pack_path']), read_json(campaign['review_path'])
    accepted = {e['event_id']: e for e in eligible_events(pack, review)}
    validate_inputs(pack, list(accepted.values()))
    rows = []
    for job in campaign['jobs']:
        e = accepted[job['event_id']]
        if job['labels'] != e['adjudication']['labels'][1:] or job['anchor'] != e['adjudication']['anchor']:
            raise ValueError('Scoring labels changed')
        if job['status'] != 'completed':
            raise ValueError('Cannot score incomplete/failed jobs')
        bm = ROOT / job['baseline']
        if sha(bm / 'predictions.npz') != job['baseline_prediction_sha256'] or sha(bm / 'run.json') != job['baseline_run_sha256']:
            raise ValueError('Baseline changed')
        out = Path(job['output'])
        om, baseline_meta = read_json(out / 'run.json'), read_json(bm / 'run.json')
        if om.get('oracle') is not True or om['review_sha256'] != campaign['review_sha256']:
            raise ValueError('Unverified oracle provenance')
        if om['checkpoint_sha256'] != baseline_meta['checkpoint_sha256']:
            raise ValueError('Checkpoint differs from baseline')
        for key in ('repo_commit', 'precision', 'internal_hw', 'visibility_threshold', 'seed'):
            if om.get(key) != baseline_meta.get(key):
                raise ValueError(f'Baseline/oracle setting mismatch: {key}')
        values = {}
        for name, folder in [('baseline', bm), ('oracle_requery', out)]:
            with np.load(folder / 'predictions.npz') as p:
                j = list(map(str, p['point_ids'])).index(job['point_id'])
                if name == 'oracle_requery':
                    anchor = e['adjudication']['labels'][0]
                    if not np.allclose(p['queries'][j], [anchor['frame_id'], anchor['x'], anchor['y']], atol=1e-4, rtol=0):
                        raise ValueError('Oracle query mismatch')
                    if not np.isnan(p['tracks'][:job['anchor']]).all() or p['visible'][:job['anchor']].any():
                        raise ValueError('Oracle prequery timeline not masked')
                values[name] = position_metrics(p['tracks'][:, j], p['visible'][:, j], job['labels'], job['working_wh'])
        rows.append(dict(event_id=job['event_id'], model=job['model'], anchor_excluded=True,
                         oracle_predictions_sha256=sha(out / 'predictions.npz'), **values))
    report = dict(scope=campaign['scope'], confounders=campaign['confounders'], results=rows,
                  identity_switch_status='Requires separate post-blind human inspection; PCK does not prove material identity')
    write_json(campaign_path.parent / 'comparison.json', report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pack', type=Path)
    parser.add_argument('--review', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--campaign', type=Path)
    parser.add_argument('--horizon', choices=['reviewed', 'clip_end'], default='reviewed')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--score', action='store_true')
    args = parser.parse_args()
    if args.campaign:
        if any((args.pack, args.review, args.output)):
            parser.error('--campaign cannot be combined with preparation inputs')
        path = args.campaign
    else:
        if not all((args.pack, args.review, args.output)):
            parser.error('Provide --pack --review --output, or --campaign')
        prepare(args.pack, args.review, args.output, horizon=args.horizon)
        path = args.output / 'campaign.json'
    if args.execute:
        execute(path)
    if args.score:
        score(path)
    print(path)


if __name__ == '__main__':
    main()
