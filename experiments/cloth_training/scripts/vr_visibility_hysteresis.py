"""Fit separate disappearance and reappearance cutoffs on reserved development garments."""
import csv
from hashlib import sha256
from itertools import combinations_with_replacement
import json
from pathlib import Path
import sys

import numpy as np

AUDIT = Path(__file__).resolve().parents[2] / 'mu_zero_tracking_audit'
sys.path.insert(0, str(AUDIT/'scripts'))
from vr_official_metrics import score

ROOT = Path('/storage/ice-shared/cs8803dml/Deformable-Tracking')
FINAL = ROOT/'results/wan_domain_comparison/score_25600'
CALIBRATION = FINAL/'final_report/calibration'
OUT = ROOT/'results/vr_adaptation_496/wan_hysteresis'


def visibility(probabilities, low, high):
    low, high = probabilities.dtype.type(low), probabilities.dtype.type(high)
    visible = np.empty(probabilities.shape, dtype=bool)
    previous = np.ones(probabilities.shape[1], dtype=bool)  # Queries are visible at frame zero.
    for t, probabilities_t in enumerate(probabilities):
        visible[t] = probabilities_t >= np.where(previous, low, high)
        previous = visible[t]
    return visible


def clip_scores(item, folder, settings, provenance, checkpoint=None):
    gt_path = AUDIT/item['path']/'gt.npz'
    assert sha256(gt_path.read_bytes()).hexdigest() == item['gt_sha256']
    with np.load(folder/(item['clip']+'.npz')) as pred, np.load(gt_path) as gt:
        assert str(pred['checkpoint_sha256']) == (checkpoint or provenance['checkpoints']['vr'])
        if provenance.get('adapter_sha256'):
            assert str(pred['adapter_sha256']) == provenance['adapter_sha256']
        assert all(str(pred[k]) == item[k] for k in ('rgb_sha256','query_sha256'))
        np.testing.assert_array_equal(pred['point_ids'],gt['point_ids'])
        coords, q, prob = pred['tracks'], pred['queries'], pred['visibility_score']
        result = {}
        for low, high in settings:
            mask = visibility(prob, low, high)
            if low == high: np.testing.assert_array_equal(mask, prob>=low)
            m = score(gt,dict(tracks=coords,visible=mask),q,(256,256))
            result[low,high] = {k:100*m[v] for k,v in [('AJ','average_jaccard'),('delta_avg','average_pts_within_thresh'),('OA','occlusion_accuracy')]}
        return result


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    provenance = json.loads((FINAL/'comparison.json').read_text())
    items = [json.loads(f.read_text()) for f in sorted((AUDIT/'results/vr_fair100_20261028/queue/alltracker').glob('*.json'))]
    dev = [j for j in items if j['split']=='development']
    test = [j for j in items if j['split']=='evaluation']
    dev_ids,test_ids = ({j['source_group'] for j in subset} for subset in (dev,test))
    train_ids = {n.split('_',1)[1] for n in json.loads((ROOT/'data/VR_Folding_train/manifest/train.json').read_text())['clips']}
    assert len(dev)==8 and len(dev_ids)==4 and len(test)==192 and len(test_ids)==96
    assert dev_ids.isdisjoint(test_ids) and train_ids.isdisjoint(dev_ids | test_ids)
    grid = list(combinations_with_replacement((.60,.70,.80,.85,.90,.95),2))
    development = [clip_scores(j,CALIBRATION/'vr',grid,provenance) for j in dev]
    means = {pair:float(np.mean([r[pair]['AJ'] for r in development])) for pair in grid}
    low,high = max(grid,key=lambda p:(means[p],p[0]-p[1],-abs(p[0]-.85)))
    baseline = json.loads((CALIBRATION/'development_selection.json').read_text())['threshold']
    selection = dict(low=low,high=high,static_cutoff=baseline,development_clips=[j['clip'] for j in dev],
                     development_AJ=[dict(low=a,high=b,AJ=m) for (a,b),m in means.items()])
    selection['leave_one_garment_out'] = []
    for garment in sorted(dev_ids):
        scores = {p:np.mean([r[p]['AJ'] for j,r in zip(dev,development) if j['source_group']!=garment]) for p in grid}
        chosen = max(grid,key=lambda p:(scores[p],p[0]-p[1],-abs(p[0]-.85)))
        held = [r for j,r in zip(dev,development) if j['source_group']==garment]
        selection['leave_one_garment_out'].append(dict(garment=garment,low=chosen[0],high=chosen[1],
            held_pair_AJ=float(np.mean([r[chosen]['AJ'] for r in held]))))
    (OUT/'development_selection.json').write_text(json.dumps(selection,indent=2))
    with (CALIBRATION/'test_scores.csv').open() as f:
        controls = {r['clip']:r for r in csv.DictReader(f)}
    rows = []
    for j in test:
        measured = clip_scores(j,FINAL/'vr',{(low,high),(baseline,baseline)},provenance)
        fitted, static = measured[low,high], measured[baseline,baseline]
        assert all(abs(static[k]-float(controls[j['clip']][k]))<1e-7 for k in static)
        row = {k:j[k] for k in ('clip','source_group','category','condition')}
        rows.append(dict(**row,**fitted,**{'diff_'+k:fitted[k]-static[k] for k in fitted}))
    with (OUT/'paired.tmp').open('w') as f:
        writer = csv.DictWriter(f,fieldnames=rows[0]); writer.writeheader(); writer.writerows(rows)
    (OUT/'paired.tmp').replace(OUT/'paired.csv')
    for c in ('uniform','texture'):
        values = [r for r in rows if r['condition']==c]
        print(c,low,high,{k:round(float(np.mean([r[k] for r in values])),4) for k in ('AJ','diff_AJ','OA','diff_OA')},flush=True)
    trial = ROOT/'results/wan_vr_occlusion_trial'
    parent = sha256((trial/'weighted/step_26096.pt').read_bytes()).hexdigest()
    with (trial/'score_26096/paired_scores.csv').open() as f:
        refs = {r['clip']:float(r['weighted_AJ']) for r in csv.DictReader(f)}
    transferred = []
    for j in test:
        scores = clip_scores(j,trial/'score_26096/weighted',{(.6,.6),(baseline,baseline),(low,high)},provenance,parent)
        fixed = scores[.6,.6]
        assert abs(refs[j['clip']]-fixed['AJ'])<1e-7
        adapted = scores[low,high]
        meta = {k:j[k] for k in ('clip','source_group','category','condition')}
        transferred.append(dict(**meta,**adapted,**{'diff_'+k:adapted[k]-fixed[k] for k in fixed},
                                **{'vs_calibrated_'+k:adapted[k]-scores[baseline,baseline][k] for k in fixed}))
    with (OUT/'transfer.tmp').open('w') as f:
        writer = csv.DictWriter(f,fieldnames=transferred[0]); writer.writeheader(); writer.writerows(transferred)
    (OUT/'transfer.tmp').replace(OUT/'transfer_26096.csv')
    for arm in ('wan_hard4','wan_five_radii'):
        folder = OUT.parent/arm/'after'
        if not (folder/'summary.json').exists():continue
        rows = []
        for j in test:
            checked = json.loads((folder/(j['clip']+'.metrics')).read_text())
            scores = clip_scores(j,folder,{(.6,.6),(low,high)},{},checked['sha256'])
            fixed, adapted = scores[.6,.6],scores[low,high]
            assert all(abs(fixed[k]-checked[k])<1e-7 for k in fixed)
            meta = {k:j[k] for k in ('clip','source_group','category','condition')}
            rows.append(dict(**meta,**adapted,**{'diff_'+k:adapted[k]-fixed[k] for k in fixed}))
        with (OUT/(arm+'.tmp')).open('w') as f:
            writer = csv.DictWriter(f,fieldnames=rows[0]); writer.writeheader(); writer.writerows(rows)
        (OUT/(arm+'.tmp')).replace(OUT/(arm+'.csv'))


if __name__=='__main__':
    main()
