from tracking_benchmark import repository_relative_path
from tracking_benchmark.dispatch import module_for_script
"""Portable team entry point: data preparation, benchmark execution and evaluation."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MODELS = ['cotracker3_online', 'alltracker', 'bootstapir', 'tapnextpp', 'trackon2']
ASSETS = {
    'cotracker3_online': ('co-tracker', 'scaled_online.pth'),
    'alltracker': ('alltracker', 'alltracker.pth'),
    'bootstapir': ('tapnet', 'bootstapir_checkpoint_v2.pt'),
    'tapnextpp': ('tapnet', 'tapnextpp_ckpt.pt'),
    'trackon2': ('track_on2', 'trackon2_dinov2_checkpoint.pt'),
}


def run_script(name, *args):
    subprocess.run([sys.executable, '-m', module_for_script(name), *map(str, args)],
                   cwd=ROOT, check=True)


def validate_clip(clip, require_gt=False):
    import numpy as np
    meta = json.loads((clip / 'metadata.json').read_text())
    queries = json.loads((clip / 'queries.json').read_text())
    rgb = np.load(clip / 'rgb.npy', mmap_mode='r')
    if rgb.ndim != 4 or rgb.shape[-1] != 3 or rgb.dtype != np.uint8:
        raise ValueError(f'{clip}: RGB must be uint8 [T,H,W,3]')
    if not queries or len({str(q['point_id']) for q in queries}) != len(queries):
        raise ValueError(f'{clip}: queries must have unique point IDs')
    if list(meta['working_wh']) != [rgb.shape[2], rgb.shape[1]]:
        raise ValueError(f'{clip}: working_wh disagrees with RGB')
    if len(meta['source_frame_ids']) != len(rgb):
        raise ValueError(f'{clip}: source frame mapping length differs')
    for q in queries:
        for key in ['clip_id', 'protocol_id', 'source_sha256']:
            if q[key] != meta[key]:
                raise ValueError(f'{clip}: query provenance mismatch: {key}')
        if not (0 <= q['frame_id'] < len(rgb) and int(q['frame_id']) == q['frame_id']
                and 0 <= q['x'] < rgb.shape[2] and 0 <= q['y'] < rgb.shape[1]):
            raise ValueError(f'{clip}: invalid query coordinates/time')
    if len({q['frame_id'] for q in queries}) != 1:
        raise ValueError('Adapters require a common query frame')
    if require_gt:
        with np.load(clip / 'gt.npz') as gt:
            if gt['tracks'].shape != (len(rgb), len(queries), 2):
                raise ValueError(f'{clip}: GT shape differs from query order')
            if list(map(str, gt['point_ids'])) != [str(q['point_id']) for q in queries]:
                raise ValueError(f'{clip}: GT identity/order mismatch')
            for key in ['visible', 'position_labeled', 'visibility_labeled']:
                if gt[key].shape != (len(rgb), len(queries)):
                    raise ValueError(f'{clip}: invalid {key} shape')
    return meta


def benchmark(args):
    if args.plan:
        plan = json.loads(args.plan.read_text())
    else:
        clip = args.clip.resolve()
        meta = validate_clip(clip)
        plan = dict(models=[args.model], clips=[dict(path=str(clip),
                    dataset=meta['dataset'], source_group=meta['source_group'], split='dev')])
    models = plan.get('models', [])
    if not models or set(models) - set(MODELS):
        raise ValueError(f'models must be a nonempty subset of {MODELS}')
    if not plan.get('clips'):
        raise ValueError('plan.clips must be nonempty')
    groups, ids = {}, set()
    for spec in plan['clips']:
        clip = (ROOT / spec['path']).resolve()
        meta = validate_clip(clip)
        if clip.name in ids:
            raise ValueError('clip directory basenames must be unique')
        ids.add(clip.name)
        for key in ['dataset', 'source_group']:
            if spec[key] != meta[key]:
                raise ValueError(f'{clip}: plan {key} disagrees with metadata')
        if spec['split'] not in ['dev', 'heldout']:
            raise ValueError('split must be dev or heldout')
        group = (spec['dataset'], spec['source_group'])
        if group in groups and groups[group] != spec['split']:
            raise ValueError('A source group cannot cross dev/heldout splits')
        groups[group] = spec['split']
        if 'queries' in spec:
            raise ValueError('Team workflow uses clip/queries.json; prepare a separate control clip')
    output = args.output.resolve()
    repository_relative_path(output, ROOT)
    if output.exists():
        raise ValueError('Use a fresh output directory to preserve prior attempts')
    if args.dry_run:
        print(json.dumps(dict(clips=len(ids), models=models, output=str(output)), indent=2))
        return
    for model in models:
        repo, checkpoint = ASSETS[model]
        for asset in [ROOT / 'external' / repo / '.git', ROOT / 'checkpoints' / checkpoint]:
            if not asset.exists():
                raise FileNotFoundError(f'Missing {asset}; see docs/USAGE.md')
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA GPU required for benchmark inference')
    # Preserve the historical campaign implementation and its output schema.
    from tracking_benchmark.campaigns.run_public_gt_campaign import campaign
    output.mkdir(parents=True)
    snapshot = output / 'plan.json'
    snapshot.write_text(json.dumps(plan, indent=2) + '\n')
    jobs = campaign(snapshot, output)
    if any(job['status'] not in ['completed', 'cached'] for job in jobs):
        raise RuntimeError(f'Benchmark has failures; inspect {output / "campaign.json"}')


def run_pipeline(args):
    """Prepare local data if requested, then infer and score in a fresh run folder."""
    from argparse import Namespace
    output = args.output.resolve()
    repository_relative_path(output, ROOT)
    if output.exists():
        raise ValueError('Use a fresh output directory to preserve prior runs')
    if args.plan:
        plan = json.loads(args.plan.read_text())
        for spec in plan.get('clips', []):
            validate_clip(ROOT / spec['path'], require_gt=True)
        benchmark(Namespace(plan=args.plan, output=output / 'inference', dry_run=args.dry_run))
        if not args.dry_run:
            evaluate_campaign(Namespace(campaign=output / 'inference/campaign.json',
                output=output / 'evaluation', ajrd=args.ajrd, overlays=args.overlays))
            print(f'Finished: {output / "evaluation/metrics.json"}')
        return
    if args.clip:
        validate_clip(args.clip.resolve(), require_gt=True)
        if args.dry_run:
            benchmark(Namespace(plan=None, clip=args.clip, model=args.model,
                                output=output / 'inference', dry_run=True))
            return
        clips = [args.clip.resolve()]
    else:
        if args.dry_run:
            raise ValueError('--dry-run requires an already prepared --clip')
        if not args.dataset:
            raise ValueError('--source requires --dataset')
        if args.dataset == 'robotap' and not args.names:
            raise ValueError('RoboTAP requires --names')
        if args.dataset == 'dot' and not args.scene:
            raise ValueError('DOT requires --scene')
        cmd = ['--dataset', args.dataset, '--source', args.source.resolve(),
               '--output', output / 'data']
        if args.names:
            cmd.extend(['--names', *args.names])
        if args.scene:
            cmd.extend(['--scene', args.scene])
        if args.group:
            cmd.extend(['--group', args.group])
        run_script('public_gt_data.py', *cmd)
        clips = sorted(p.parent for p in (output / 'data').rglob('metadata.json'))
        if not clips:
            raise ValueError('Data preparation produced no clips')
    specs = []
    for clip in clips:
        meta = validate_clip(clip, require_gt=True)
        specs.append(dict(path=str(clip), dataset=meta['dataset'],
                          source_group=meta['source_group'], split='dev'))
    output.mkdir(parents=True, exist_ok=True)
    plan = output / 'plan.json'
    plan.write_text(json.dumps(dict(models=[args.model], clips=specs), indent=2) + '\n')
    benchmark(Namespace(plan=plan, output=output / 'inference', dry_run=False))
    evaluate_campaign(Namespace(campaign=output / 'inference/campaign.json',
                                output=output / 'evaluation', ajrd=args.ajrd,
                                overlays=args.overlays))
    print(f'Finished: {output / "evaluation/metrics.json"}')


def evaluate_campaign(args):
    from tracking_benchmark.core.event_diagnostics import ROOT, read_json, write_json, sha
    from tracking_benchmark.evaluation.evaluate_public_gt import score, render
    campaign = read_json(args.campaign)
    if campaign.get('plan_sha256') and sha(Path(campaign['plan'])) != campaign['plan_sha256']:
        raise ValueError('Benchmark plan changed after inference')
    args.output.mkdir(parents=True, exist_ok=True)
    rows, failed = [], []
    for job in campaign['jobs']:
        if job['status'] not in ['completed', 'cached']:
            failed.append(job)
            continue
        folder = ROOT / job['output']
        # Resolve data from the plan instead of a historical results directory.
        plan = read_json(Path(campaign['plan']))
        spec = next(s for s in plan['clips'] if Path(s['path']).name == job['clip'])
        clip = ROOT / spec['path']
        validate_clip(clip, require_gt=True)
        provenance = read_json(folder / 'run.json')
        if provenance.get('query_sha256') and provenance['query_sha256'] != sha(clip / 'queries.json'):
            raise ValueError('Queries changed after inference')
        for filename, key in [('predictions.npz', 'predictions_sha256'), ('run.json', 'run_sha256')]:
            if job.get(key) and sha(folder / filename) != job[key]:
                raise ValueError(f'Run artifact changed: {folder / filename}')
        metrics, events = score(clip, folder, include_ajrd=args.ajrd)
        row = dict(clip=job['clip'], dataset=job['dataset'], model=job['model'],
                   split=job['split'], source_group=job['source_group'], metrics=metrics,
                   events=events, predictions_sha256=sha(folder / 'predictions.npz'),
                   gt_sha256=sha(clip / 'gt.npz'), run_provenance=read_json(folder / 'run.json'))
        if args.overlays:
            render(clip, folder, args.output / 'overlays' / job['clip'] / job['model'])
        rows.append(row)
    write_json(args.output / 'metrics.json', dict(rows=rows, failed_jobs=failed,
               scope='per-clip custom-query scores; no pooled source confidence interval',
               campaign_sha256=sha(args.campaign)))
    print(f'Scored {len(rows)} runs; {len(failed)} failed/missing runs; {args.output / "metrics.json"}')
    if failed or not rows:
        raise RuntimeError('Incomplete campaign; failures are recorded in metrics.json')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    r = sub.add_parser('run', help='One command: prepare optional local data, benchmark, evaluate')
    source = r.add_mutually_exclusive_group(required=True)
    source.add_argument('--clip', type=Path, help='Prepared clip directory with independent GT')
    source.add_argument('--source', type=Path, help='Local released dataset archive/package')
    source.add_argument('--plan', type=Path, help='Multi-clip/model plan with fixed source splits')
    r.add_argument('--dataset', choices=['dot', 'robotap', 'vr'])
    r.add_argument('--names', nargs='+')
    r.add_argument('--scene')
    r.add_argument('--group')
    r.add_argument('--model', choices=MODELS, default='cotracker3_online')
    r.add_argument('--output', type=Path, required=True)
    r.add_argument('--overlays', action='store_true')
    r.add_argument('--ajrd', action='store_true')
    r.add_argument('--dry-run', action='store_true')
    sub.add_parser('setup-model', help='Fetch pinned CoTracker3 source and verify benchmark weight SHA256')
    sub.add_parser('download', help='Download and verify the official RoboTAP split0 member')
    d = sub.add_parser('data', help='Prepare released DOT/RoboTAP/VR data')
    d.add_argument('--dataset', choices=['dot', 'robotap', 'vr'], required=True)
    d.add_argument('--source', type=Path, required=True)
    d.add_argument('--output', type=Path, required=True)
    d.add_argument('--scene')
    d.add_argument('--names', nargs='+')
    d.add_argument('--group')
    d.add_argument('--max-frames', type=int)
    b = sub.add_parser('benchmark', help='Validate a plan and run models serially')
    source = b.add_mutually_exclusive_group(required=True)
    source.add_argument('--plan', type=Path)
    source.add_argument('--clip', type=Path)
    b.add_argument('--model', choices=MODELS, default='cotracker3_online')
    b.add_argument('--output', type=Path, required=True)
    b.add_argument('--dry-run', action='store_true', help='Validate data/plan without loading models')
    e = sub.add_parser('eval', help='Score saved predictions without rerunning inference')
    e.add_argument('--campaign', type=Path, required=True)
    e.add_argument('--output', type=Path, required=True)
    e.add_argument('--overlays', action='store_true')
    e.add_argument('--ajrd', action='store_true', help='Also load upstream TAPNext++ AJ_RD metric')
    from tracking_benchmark.adapters.run_alltracker_recovery import add_arguments, run as recover
    recovery = sub.add_parser('recover', help='Recover a target from cached DiTracker endpoints')
    add_arguments(recovery)
    a = p.parse_args()
    if a.command == 'recover':
        return recover(a, recovery)
    if a.command == 'run':
        run_pipeline(a)
    elif a.command == 'setup-model':
        from tracking_benchmark.core.setup import setup_model
        setup_model()
    elif a.command == 'download':
        run_script('download_robotap_shard.py')
    elif a.command == 'data':
        if a.output.exists() and any(a.output.iterdir()):
            p.error('Use an empty output directory; preparation preserves existing clips')
        if a.dataset == 'dot' and not a.scene:
            p.error('DOT requires --scene')
        if a.dataset == 'robotap' and not a.names:
            p.error('RoboTAP requires --names')
        cmd = ['--dataset', a.dataset, '--source', a.source.resolve(), '--output', a.output.resolve()]
        for key in ['scene', 'group', 'max_frames']:
            if getattr(a, key) is not None:
                cmd.extend(['--' + key.replace('_', '-'), getattr(a, key)])
        if a.names:
            cmd.extend(['--names', *a.names])
        run_script('public_gt_data.py', *cmd)
    elif a.command == 'benchmark':
        benchmark(a)
    else:
        evaluate_campaign(a)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, FileNotFoundError, RuntimeError) as error:
        sys.exit(str(error))
