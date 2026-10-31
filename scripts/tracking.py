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
    subprocess.run([sys.executable, str(ROOT / 'scripts' / name), *map(str, args)],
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
    plan = json.loads(args.plan.read_text())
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
    output.relative_to(ROOT)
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
    from run_public_gt_campaign import campaign
    jobs = campaign(args.plan, output)
    if any(job['status'] not in ['completed', 'cached'] for job in jobs):
        raise RuntimeError(f'Benchmark has failures; inspect {output / "campaign.json"}')


def evaluate_campaign(args):
    from event_diagnostics import ROOT, read_json, write_json, sha
    from evaluate_public_gt import score, render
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
    d = sub.add_parser('data', help='Prepare released DOT/RoboTAP/VR data')
    d.add_argument('--dataset', choices=['dot', 'robotap', 'vr'], required=True)
    d.add_argument('--source', type=Path, required=True)
    d.add_argument('--output', type=Path, required=True)
    d.add_argument('--scene')
    d.add_argument('--names', nargs='+')
    d.add_argument('--group')
    d.add_argument('--max-frames', type=int)
    b = sub.add_parser('benchmark', help='Validate a plan and run models serially')
    b.add_argument('--plan', type=Path, required=True)
    b.add_argument('--output', type=Path, required=True)
    b.add_argument('--dry-run', action='store_true', help='Validate data/plan without loading models')
    e = sub.add_parser('eval', help='Score saved predictions without rerunning inference')
    e.add_argument('--campaign', type=Path, required=True)
    e.add_argument('--output', type=Path, required=True)
    e.add_argument('--overlays', action='store_true')
    e.add_argument('--ajrd', action='store_true', help='Also load upstream TAPNext++ AJ_RD metric')
    a = p.parse_args()
    if a.command == 'data':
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
