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

from tracking_benchmark.campaigns.vr_fair_report import score_arrays, stratified
from vr_visibility_hysteresis import visibility

RUNS = {
    'Released AllTracker (slide 5)': None,
    'Native AllTracker / Kubric 25600': 'native_alltracker_matched/score_kubric_25600/kubric',
    'Native AllTracker / VR 25600': 'native_alltracker_matched/score_25600/vr',
    'WAN + AllTracker / Kubric 25600': 'wan_domain_comparison/score_25600/kubric',
    'WAN + AllTracker / VR 25600': 'wan_domain_comparison/score_25600/vr',
    'Native AllTracker / VR 992': 'native_alltracker_matched/score_992/vr',
    'WAN + AllTracker / VR 992': 'wan_domain_comparison/score_992/vr',
    'WAN / separate cost 992': 'vr_wan_separate_cost_496/after',
    'WAN / hard target 26592': 'vr_adaptation_496/wan_hard4/after',
    'WAN / five radii 26592': 'vr_adaptation_496/wan_five_radii/after',
    'WAN / standard loss 26096': 'wan_vr_occlusion_trial/score_26096/control',
    'WAN / weighted loss 26096': 'wan_vr_occlusion_trial/score_26096/weighted',
    'WAN / frozen warmup 496': 'vr_wan_alltracker_epoch_16f/frozen',
    'WAN / LoRA warmup 496': 'vr_wan_alltracker_epoch_16f/lora',
    'CogVideoX + CoTracker3 / fresh 496': 'vr_adaptation_496/dit_fresh/after',
    'CogVideoX + CoTracker3 / released 496': 'vr_adaptation_496/dit_open/after',
    'CogVideoX + AllTracker / hard 496': 'vr_adaptation_496/cog_alltracker/after',
    'CogVideoX + AllTracker / five radii 496': 'vr_adaptation_496/cog_alltracker_five/after',
    'CogVideoX + AllTracker / hard 496 seed43': 'vr_adaptation_496/cog_alltracker_seed43/after',
    'CogVideoX + AllTracker / five radii 496 seed43': 'vr_adaptation_496/cog_alltracker_five_seed43/after',
    'Released DiTracker / zero-shot': 'vr_ditracker_open',
    'Released DiTracker / VR 3968': 'dit_vr_eight_pass/dit_open/test_3968',
    'Fresh CogVideoX + CoTracker3 / VR 3968': 'dit_vr_eight_pass/dit_fresh/test_3968',
    'Fresh CogVideoX + AllTracker / VR 3968': 'dit_vr_eight_pass/cog_alltracker/test_3968',
    'Fresh CogVideoX + CoTracker3 / VR 7936 selected 7936': 'dit_vr_sixteen_pass/dit_fresh/test_7936',
    'Fresh CogVideoX + AllTracker / VR 7936 selected 5952': 'dit_vr_sixteen_pass/cog_alltracker/test_5952',
    'WAN VR / static 0.85': 'wan_domain_comparison/score_25600/vr',
    'WAN VR / temporal 0.60-0.95': 'wan_domain_comparison/score_25600/vr',
}
METRICS = ('average_jaccard', 'moving_pck4', 'reappearance_pck4', 'reappearance_correct_visible4')
CONTRASTS = [
    ('WAN + AllTracker / Kubric 25600', 'WAN + AllTracker / VR 25600'),
    ('Native AllTracker / Kubric 25600', 'Native AllTracker / VR 25600'),
    ('Released DiTracker / zero-shot', 'Released DiTracker / VR 3968'),
    ('Fresh CogVideoX + CoTracker3 / VR 3968', 'Released DiTracker / VR 3968'),
    ('Fresh CogVideoX + AllTracker / VR 3968', 'Fresh CogVideoX + CoTracker3 / VR 3968'),
    ('WAN VR / static 0.85', 'WAN VR / temporal 0.60-0.95'),
]
CUTOFFS = {'WAN VR / static 0.85': (.85,.85), 'WAN VR / temporal 0.60-0.95': (.6,.95)}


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
    with (HERE/'evidence/temporal_25600.csv').open() as f:
        temporal_ref = {r['clip']:r for r in csv.DictReader(f)}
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
            path = RESULTS/run/(item['clip']+'.npz') if run else AUDIT/item['output']/'predictions.npz'
            with np.load(path) as p:
                np.testing.assert_array_equal(p['point_ids'].astype(str),gt['point_ids'].astype(str))
                np.testing.assert_allclose(p['queries'],queries,rtol=0,atol=1e-4)
                for key in ('rgb_sha256','query_sha256'):
                    if key in p:
                        assert str(p[key]) == item[key]
                mask = visibility(p['visibility_score'],*CUTOFFS[label]) if label in CUTOFFS else p['visible']
                metrics = score_arrays(gt,{'tracks':p['tracks'],'visible':mask},queries,wh)
            if label in CUTOFFS:
                reference = temporal_ref[item['clip']]
                expected = float(reference['AJ'])
                if label == 'WAN VR / static 0.85':
                    expected -= float(reference['diff_AJ'])
                np.testing.assert_allclose(100*metrics['average_jaccard'],expected,atol=1e-7,rtol=0)
            if run is None:
                for key in METRICS[1:]:
                    if ref[key]:
                        np.testing.assert_allclose(metrics[key],float(ref[key]),rtol=0,atol=1e-12)
                    else:
                        assert metrics[key] is None
            rows.append(dict(model=label,asset=item['source_group'],category=item['category'],condition=item['condition'],
                             **{k:metrics[k] for k in (*METRICS,'moving_count','reappearance_count','reappearance_events')}))
    by_key = {(r['model'],r['asset'],r['condition']):r for r in rows}
    assert len(heldout)==96 and len(by_key)==len(rows)==96*2*len(RUNS)
    groups=list(RUNS)
    summary=[]
    def summarize(label, condition, selected):
        row = dict(model_or_contrast=label,condition=condition)
        for metric in METRICS:
            stats=stratified([(g['category'],g[metric]) for g in selected])
            row[metric]=100*stats['mean']
            row[metric+'_low'],row[metric+'_high']=np.asarray(stats['ci95'])*100
            row[metric+'_assets']=stats['assets']
        return row
    for condition in ('uniform','texture'):
        for label in groups:
            summary.append(summarize(label,condition,[by_key[label,a,condition] for a in sorted(heldout)]))
        for before,after_label in CONTRASTS:
            differences=[]
            for a in sorted(heldout):
                base=by_key[before,a,condition];after=by_key[after_label,a,condition]
                diff={'category':base['category']}
                for k in METRICS:
                    assert (base[k] is None)==(after[k] is None)
                    diff[k]=None if base[k] is None else after[k]-base[k]
                differences.append(diff)
            summary.append(summarize(after_label+' minus '+before,condition,differences))
    write_csv('cloth-event-per-asset.csv',rows)
    write_csv('cloth-event-summary.csv',summary)


if __name__=='__main__':
    main()
