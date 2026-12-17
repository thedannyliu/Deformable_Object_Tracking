"""Score the paired visibility-loss intervention on frozen VR-Folding queries."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np
import torch

from evaluate_domain_comparison import AUDIT, QUEUE, SlidingTracker, predict_cohort, score
from train_domain_comparison import FINAL, OCCLUSION, OUT, TRIAL_END, digest

BASELINE = OUT / f'score_{FINAL}'
PREDICTIONS = OCCLUSION / f'score_{TRIAL_END}'
ARMS = ('control', 'weighted')
METRICS = ('AJ', 'false_visible', 'missed_visible')


def run_inference(arm, items, baseline):
    checkpoint = OCCLUSION / arm / f'step_{TRIAL_END}.pt'
    state = torch.load(checkpoint, map_location='cpu', weights_only=True)
    assert state['step'] == TRIAL_END and state['mode'] == 'lora' and state['domain'] == 'vr'
    assert state['parent'] == baseline['checkpoints']['vr'] and state['trial'] == arm
    assert state['occluded_weight'] == (2.0 if arm == 'weighted' else 1.0)
    torch.manual_seed(12)
    model = SlidingTracker('lora', 16)
    params = {n for n, p in model.named_parameters() if p.requires_grad}
    assert params == set(state['params'])
    incompatible = model.load_state_dict(state['params'], strict=False)
    assert not incompatible.unexpected_keys and params.isdisjoint(incompatible.missing_keys)
    model.cuda().eval()
    predict_cohort(model, digest(checkpoint), arm, items, PREDICTIONS, 'evaluation', False)


def verify_training():
    def draws(arm):
        records = [json.loads(line) for line in (OCCLUSION / arm / 'train.jsonl').read_text().splitlines()]
        assert [r['step'] for r in records] == list(range(FINAL + 1, TRIAL_END + 1))
        assert all(r['batch'] == 4 for r in records)
        return [(r['clips'], r['queries'], r['draw_sha256'], r['job'], r['device']) for r in records]
    assert draws('control') == draws('weighted'), 'Training data or GPU sequence differs between arms'


def summarize(items, baseline, before_only):
    with (BASELINE / 'paired_scores.csv').open() as f:
        refs = {r['clip']: r for r in csv.DictReader(f)}
    paths = {'parent': BASELINE / 'vr'}
    hashes = {'parent': baseline['checkpoints']['vr']}
    if not before_only:
        verify_training()
        for arm in ARMS:
            paths[arm] = PREDICTIONS / arm
            hashes[arm] = digest(OCCLUSION / arm / f'step_{TRIAL_END}.pt')
    rows = []
    for j in items:
        if j['split'] != 'evaluation':
            continue
        name = j['clip']
        folder = AUDIT / j['path']
        ref = refs[name]
        for key in ('rgb_sha256','query_sha256','gt_sha256'):
            assert j[key] == ref[key]
        assert digest(folder / 'gt.npz') == ref['gt_sha256']
        queries = json.loads((folder / 'queries.json').read_text())
        q = np.array([[p['frame_id'], p['x'], p['y']] for p in queries], dtype=np.float32)
        row = {k:j[k] for k in ('clip', 'source_group', 'category', 'condition')}
        with np.load(folder / 'gt.npz') as gt:
            known = gt['visibility_labeled'][1:].astype(bool)
            visible = gt['visible'][1:].astype(bool)
            assert (q[:,0] == 0).all() and (known & visible).any() and (known & ~visible).any()
            for arm, path in paths.items():
                with np.load(path / (name + '.npz')) as pred:
                    assert str(pred['checkpoint_sha256']) == hashes[arm]
                    assert str(pred['adapter_sha256']) == baseline['adapter_sha256']
                    assert all(str(pred[k]) == ref[k] for k in ('rgb_sha256', 'query_sha256'))
                    np.testing.assert_array_equal(pred['queries'], q)
                    np.testing.assert_array_equal(pred['point_ids'], gt['point_ids'])
                    np.testing.assert_array_equal(pred['visible'], pred['visibility_and_confidence'].prod(-1) >= .6)
                    reported = pred['visible'][1:]
                    row[arm+'_AJ'] = 100 * score(gt, pred, q, (256, 256))['average_jaccard']
                    row[arm+'_false_visible'] = 100 * reported[known & ~visible].mean()
                    row[arm+'_missed_visible'] = 100 * (~reported[known & visible]).mean()
        assert abs(row['parent_AJ'] - 100 * float(ref['vr_AJ'])) < 1e-7
        rows.append(row)
    assert len(rows) == 192 and {r['clip'] for r in rows} == refs.keys()
    dest = OCCLUSION / 'before' if before_only else PREDICTIONS
    dest.mkdir(exist_ok=True, parents=True)
    with (dest / 'paired_scores.tmp').open('w') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    (dest / 'paired_scores.tmp').replace(dest / 'paired_scores.csv')
    report = []
    for condition in ('uniform', 'texture'):
        group = sorted((r for r in rows if r['condition'] == condition), key=lambda r:(r['category'], r['source_group']))
        assert len({r['source_group'] for r in group}) == 96
        assert sorted(Counter(r['category'] for r in group).values()) == [24] * 4
        samples = np.random.default_rng(0).integers(24, size=(2000, 4, 24))
        indices = (24 * np.arange(4)[None, :, None] + samples).reshape(2000, 96)
        for metric in METRICS:
            values = {arm:np.array([r[arm+'_'+metric] for r in group]) for arm in paths}
            summary = {arm:float(v.mean()) for arm,v in values.items()}
            if not before_only:
                diff = values['weighted'] - values['control']
                summary['weighted_minus_control_pp'] = float(diff.mean())
                summary['paired_95_interval_pp'] = np.quantile(diff[indices].mean(1), [.025, .975]).tolist()
            report.append(dict(condition=condition, metric=metric, **summary))
    tmp = dest / 'summary.tmp'
    tmp.write_text(json.dumps(report, indent=2) + '\n')
    tmp.replace(dest / 'summary.json')
    print(json.dumps(report, indent=2), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['before', *ARMS, 'compare'])
    args = parser.parse_args()
    torch.set_num_threads(2)
    cohort = [json.loads(p.read_text()) for p in sorted(QUEUE.glob('*.json'))]
    baseline = json.loads((BASELINE / 'comparison.json').read_text())
    assert digest(BASELINE / 'paired_scores.csv') == baseline['score_csv_sha256']
    assert digest(Path(__file__).with_name('vr_wan_alltracker.py')) == baseline['adapter_sha256']
    if args.stage in ARMS:
        run_inference(args.stage, cohort, baseline)
    else:
        summarize(cohort, baseline, before_only=args.stage == 'before')
