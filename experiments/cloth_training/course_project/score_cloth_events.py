"""Score saved predictions on the held-out VR-Folding material-point queries."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cloth_paths import CLOTH_BENCHMARK, CLOTH_STORAGE
import csv
import hashlib
import json

import numpy as np

HERE = Path(__file__).resolve().parents[1]
AUDIT = CLOTH_BENCHMARK
BENCH = AUDIT / 'results/vr_fair100_20261028'
RESULTS = CLOTH_STORAGE / 'results'

from tracking_benchmark.campaigns.vr_fair_report import score_arrays

RUNS = {
    'Native AllTracker / Kubric 25600': 'native_alltracker_matched/score_kubric_25600/kubric',
    'Native AllTracker / VR 25600': 'native_alltracker_matched/score_25600/vr',
    'WAN + AllTracker / Kubric 25600': 'wan_domain_comparison/score_25600/kubric',
    'WAN + AllTracker / VR 25600': 'wan_domain_comparison/score_25600/vr',
    'Released DiTracker / zero-shot': 'vr_ditracker_open',
    'Released DiTracker / VR 3968': 'dit_vr_eight_pass/dit_open/test_3968',
    'Fresh CogVideoX + CoTracker3 / VR 3968': 'dit_vr_eight_pass/dit_fresh/test_3968',
    'Fresh CogVideoX + AllTracker / VR 3968': 'dit_vr_eight_pass/cog_alltracker/test_3968',
}
METRICS = ('average_jaccard', 'moving_pck4', 'reappearance_pck4', 'reappearance_correct_visible4')


def write_csv(name, rows):
    output = HERE / 'evidence' / name
    temp = output.with_suffix('.tmp')
    with temp.open('w') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(output)


def main():
    plan = json.loads((BENCH/'frozen_evaluation_plan.json').read_text())
    heldout = {a['group'] for a in plan['assets'] if a['split'] == 'evaluation'}
    with (AUDIT/'docs/experiments/2026-10-28-vr-fair100/per_asset_metrics.csv').open() as f:
        archive = {(x['group'],x['condition']):x for x in csv.DictReader(f) if x['model']=='alltracker'}
    rows = []
    for job in sorted((BENCH/'job_results/alltracker').glob('*.json')):
        item = json.loads(job.read_text())
        if item['split'] != 'evaluation':
            continue
        folder = AUDIT / item['path']
        ref = archive[item['source_group'], item['condition']]
        for filename, key in [('gt.npz','gt_sha256'),('queries.json','query_sha256')]:
            assert hashlib.sha256((folder/filename).read_bytes()).hexdigest() == item[key] == ref[key]
        with np.load(folder/'gt.npz') as f:
            gt = dict(f)
        queries = np.array([[q['frame_id'],q['x'],q['y']] for q in json.loads((folder/'queries.json').read_text())])
        wh = json.loads((folder/'metadata.json').read_text())['working_wh']
        for label, run in RUNS.items():
            path = RESULTS / run / (item['clip'] + '.npz')
            with np.load(path) as p:
                np.testing.assert_array_equal(p['point_ids'].astype(str),gt['point_ids'].astype(str))
                np.testing.assert_allclose(p['queries'],queries,rtol=0,atol=1e-4)
                for key in ('rgb_sha256','query_sha256'):
                    if key in p:
                        assert str(p[key]) == item[key]
                metrics = score_arrays(gt, {'tracks': p['tracks'], 'visible': p['visible']}, queries, wh)
            rows.append(dict(model=label,asset=item['source_group'],category=item['category'],condition=item['condition'],
                             **{k:metrics[k] for k in (*METRICS,'moving_count','reappearance_count','reappearance_events')}))
    expected = {(model, garment, condition) for model in RUNS for garment in heldout
                for condition in ('uniform', 'texture')}
    observed = {(row['model'], row['asset'], row['condition']) for row in rows}
    if len(heldout) != 96 or len(rows) != len(expected) or observed != expected:
        raise ValueError('Incomplete or duplicate held-out predictions')
    write_csv('cloth-event-per-asset.csv', rows)


if __name__=='__main__':
    main()
