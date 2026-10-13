"""Paired cue/update diagnostics on original physical observations, never duplicate GT."""
import argparse, shutil
from pathlib import Path
import numpy as np
from event_diagnostics import ROOT, read_json, write_json, sha
from evaluate_public_gt import score, render, make_html, bootstrap
from prepare_material_cue_controls import held_indices

MODELS = ['tapnextpp', 'trackonr']
CONDITIONS = ['uniform', 'texture', 'uniform_hold3', 'texture_hold3']


def project_predictions(pred, frames, repeats, last=True):
    """Discard repeated observations before any scoring; retain query identity."""
    assert len(pred['tracks']) == frames * repeats
    q = np.asarray(pred['queries'])
    assert np.all(q[:, 0] == 0), 'This initial-frame protocol does not support shifted queries'
    indices = held_indices(frames, repeats, last)
    result = {k: np.array(pred[k]) for k in pred.files}
    for k in ('tracks', 'visible', 'visibility_score'):
        if k in result:
            assert len(result[k]) == frames * repeats
            result[k] = result[k][indices]
    return result, indices


def union_measure(gt, predictions, queries, wh):
    """GT-privileged per-frame candidate availability, not a selector trajectory."""
    scale = np.array([256 / wh[0], 256 / wh[1]])
    valid = (np.arange(len(gt['tracks']))[:, None] > queries[:, 0]) & gt['visible'] & gt['visibility_labeled'] & gt['position_labeled']
    errors = []
    for p in predictions:
        e = np.linalg.norm((p['tracks'] - gt['tracks']) * scale, axis=-1)
        e[~np.isfinite(p['tracks']).all(-1)] = np.inf
        errors.append(e)
    good = np.minimum.reduce(errors) < 4
    init = gt['tracks'][queries[:, 0].astype(int), np.arange(len(queries))]
    moving = valid & (np.linalg.norm((gt['tracks'] - init) * scale, axis=-1) >= 16)
    step = np.zeros_like(valid)
    step[1:] = (np.linalg.norm(np.diff(gt['tracks'], axis=0) * scale, axis=-1) >= 4) & gt['position_labeled'][:-1] & np.isfinite(gt['tracks'][:-1]).all(-1)
    masks = dict(all_visible=valid, moving=moving, adjacent_step=valid & step)
    return {k: dict(count=int(mask.sum()), pck4=float(good[mask].mean()) if mask.any() else None) for k, mask in masks.items()}


def projected_run(clip, folder, output, last=True):
    meta = read_json(clip / 'metadata.json'); parent = Path(meta['cue_parent'])
    base = read_json(parent / 'metadata.json'); frames = base['frames']; repeats = meta['repeat_count']
    original_gt = np.load(parent / 'gt.npz'); condition_gt = np.load(clip / 'gt.npz')
    for key in original_gt.files:
        value = condition_gt[key]
        if value.ndim >= 2:
            value = value[held_indices(frames, repeats, last)]
        np.testing.assert_array_equal(value, original_gt[key])
    pred = np.load(folder / 'predictions.npz'); projected, indices = project_predictions(pred, frames, repeats, last)
    qs = read_json(parent / 'queries.json'); new_qs = read_json(clip / 'queries.json')
    np.testing.assert_allclose([[q['frame_id'], q['x'], q['y']] for q in qs], [[q['frame_id'], q['x'], q['y']] for q in new_qs], rtol=0, atol=0)
    assert list(map(str, projected['point_ids'])) == list(map(str, original_gt['point_ids']))
    output.mkdir(parents=True, exist_ok=True); data = output / 'data'; run = output / 'run'
    data.mkdir(exist_ok=True); run.mkdir(exist_ok=True)
    for name, target in [('gt.npz', parent / 'gt.npz'), ('queries.json', parent / 'queries.json')]:
        if not (data / name).exists(): (data / name).symlink_to(target.resolve())
    # Only original observations go to review videos, even for held-image updates.
    rgb = np.load(clip / 'rgb.npy', mmap_mode='r')
    if not (data / 'rgb.npy').exists(): np.save(data / 'rgb.npy', rgb[held_indices(frames, repeats, False)])
    write_json(data / 'metadata.json', dict(base, clip_id=clip.name, control_kind=meta['cue_condition'], source_sha256=meta['source_sha256']))
    np.savez_compressed(run / 'predictions.npz', **projected)
    write_json(run / 'projection.json', dict(raw_predictions=str(folder / 'predictions.npz'), raw_sha256=sha(folder / 'predictions.npz'), raw_run_sha256=sha(folder / 'run.json'), original_gt_sha256=sha(parent / 'gt.npz'), copy='last' if last else 'first', indices=indices.tolist(), query_observation_excluded_by_scorer=True))
    return data, run


def evaluate_campaign(campaign_path, output, overlays=False):
    output.mkdir(parents=True, exist_ok=True); camp = read_json(campaign_path); plan = read_json(camp['plan'])
    specs = {Path(s['path']).name: s for s in plan['clips']}; rows = []; unions = {}
    for job in camp['jobs']:
        if job['status'] not in ('completed', 'cached'): raise RuntimeError('Incomplete paired conditions cannot be evaluated')
        spec = specs[job['clip']]; clip = ROOT / spec['path']; meta = read_json(clip / 'metadata.json'); folder = ROOT / job['output']
        for copy in (['last', 'first'] if meta['repeat_count'] > 1 else ['last']):
            data, run = projected_run(clip, folder, output / 'projected' / clip.name / job['model'] / copy, last=copy == 'last')
            m, events = score(data, run)
            row = dict(clip=clip.name, source_group=spec['source_group'], dataset=spec['dataset'], split=spec['split'], model=job['model'], condition=meta['cue_condition'], copy=copy, control=meta['cue_condition'] + ':' + copy, metrics=m, events=events, run=str(folder.relative_to(ROOT)), predictions_sha256=sha(folder / 'predictions.npz'), provenance=read_json(run / 'projection.json'))
            if overlays: row['overlay'] = str(render(data, run, output / 'overlays' / clip.name / job['model'] / copy).relative_to(output))
            rows.append(row)
            key = (spec['source_group'], meta['cue_condition'], copy)
            entry = unions.setdefault(key, dict(gt=np.load(data / 'gt.npz'), wh=meta['working_wh'], predictions=[], models=[]))
            entry['predictions'].append(np.load(run / 'predictions.npz')); entry['models'].append(job['model'])
    union_rows = []
    for (group, condition, copy), entry in unions.items():
        assert sorted(entry['models']) == sorted(MODELS)
        q = entry['predictions'][0]['queries']
        np.testing.assert_array_equal(q, entry['predictions'][1]['queries'])
        union_rows.append(dict(source_group=group, condition=condition, copy=copy, metrics=union_measure(entry['gt'], entry['predictions'], q, entry['wh'])))
    by = {(r['source_group'], r['condition'], r['copy']): r for r in union_rows}
    groups = sorted({r['source_group'] for r in union_rows}); contrasts = []
    for outcome in ['moving', 'all_visible', 'adjacent_step']:
        for label, terms in [('texture effect', [('texture', 'last', 1), ('uniform', 'last', -1)]), ('repeat effect', [('uniform_hold3', 'last', 1), ('uniform', 'last', -1)]), ('interaction', [('texture_hold3', 'last', 1), ('texture', 'last', -1), ('uniform_hold3', 'last', -1), ('uniform', 'last', 1)]), ('within-image repeat update', [('uniform_hold3', 'last', 1), ('uniform_hold3', 'first', -1)])]:
            eligible = [g for g in groups if all(by[g,c,k]['metrics'][outcome]['pck4'] is not None for c,k,_ in terms)]
            values = [sum(weight * by[g,c,k]['metrics'][outcome]['pck4'] for c,k,weight in terms) for g in eligible]
            primary = outcome == 'moving' and label in ('texture effect', 'repeat effect')
            contrasts.append(dict(outcome=outcome, comparison=label, primary=primary, source_groups=eligible, effect=bootstrap(values, n=10000, family=2 if primary else None)))
    result = dict(scope='two-candidate GT-privileged union diagnostic; independent asset-motion; all copies of query observation excluded; positions scored even when prediction hidden; missing predictions fail', rows=rows, union=union_rows, contrasts=contrasts, campaign_sha256=sha(campaign_path), plan_sha256=sha(Path(camp['plan'])), scorer_sha256=sha(__file__))
    write_json(output / 'report.json', result); make_html(output, rows, [], [])
    return result


if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('--campaign',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--overlays',action='store_true');a=p.parse_args();evaluate_campaign(a.campaign,a.output,a.overlays)
