"""Select a reporting threshold on four development garments for one-pass DiTracker."""
import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

PROJECT = Path(__file__).resolve().parents[1]
AUDIT = PROJECT.parent/'mu_zero_tracking_audit'
sys.path.insert(0, str(AUDIT/'scripts'))
from vr_official_metrics import score

ROOT = Path('/storage/ice-shared/cs8803dml/Deformable-Tracking/results')
CUTS = (.4, .5, .6, .7, .8, .9)


def measure(item, predictions, cuts, inclusive=False):
    path = AUDIT/item['path']/'gt.npz'
    assert hashlib.sha256(path.read_bytes()).hexdigest()==item['gt_sha256']
    clip = item['clip']
    with np.load(path) as gt, np.load(predictions/(clip+'.npz')) as pred:
        np.testing.assert_array_equal(gt['point_ids'], pred['point_ids'])
        xy,prob,q = pred['tracks'],pred['visibility_score'],pred['queries']
        compare=np.greater_equal if inclusive else np.greater
        return {c:100*score(gt,dict(tracks=xy,visible=compare(prob,c)),q,(256,256))['average_jaccard']
                for c in set(cuts)}


def calibrate(arm, selected_step=496, fold=None):
    one_pass=ROOT/'vr_adaptation_496'/arm
    if fold is None:
        fold=one_pass if arm.startswith('cog_alltracker_') else ROOT/'dit_vr_eight_pass'/arm
    inclusive=arm.startswith('cog_alltracker')
    parent=one_pass/'after' if selected_step==496 else fold/f'test_{selected_step}'
    dev_dir=fold/f'dev_{selected_step}'
    assert (dev_dir/'summary.json').exists()
    sha=json.loads((dev_dir/'checkpoint.json').read_text())
    items=[json.loads(p.read_text()) for p in sorted((AUDIT/'results/vr_fair100_20261028/queue/alltracker').glob('*.json'))]
    dev,test=([i for i in items if i['split']==s] for s in ('development','evaluation'))
    d,t=({i['source_group'] for i in group} for group in (dev,test))
    assert len(dev)==8 and len(d)==4 and len(test)==192 and len(t)==96 and d.isdisjoint(t)
    dev_rows=[measure(i,dev_dir,CUTS,inclusive) for i in dev]
    values={c:float(np.mean([r[c] for r in dev_rows])) for c in CUTS}
    best=max(CUTS,key=lambda c:(values[c],-abs(.6-c)))
    out=fold/('one_pass_cutoff' if selected_step==496 else f'selected_{selected_step}_cutoff')
    out.mkdir(exist_ok=True)
    (out/'selection.json').write_text(json.dumps(dict(cutoff=best,development_AJ=values,checkpoint_sha256=sha),indent=2))
    rows=[]
    for i in test:
        if selected_step==496:
            metrics=json.loads((parent/(i['clip']+'.metrics')).read_text())
            assert metrics['sha256']==sha
            original=metrics['AJ']
        else:
            assert json.loads((parent/'checkpoint.json').read_text())==sha
            original=100*json.loads((parent/(i['clip']+'.json')).read_text())['metrics']['average_jaccard']
        scores=measure(i,parent,[.6,best],inclusive)
        np.testing.assert_allclose(scores[.6],original,atol=1e-8)
        rows.append({**{k:i[k] for k in ('clip','source_group','category','condition')},
                     'after':scores[best],'before':scores[.6]})
    with (out/'paired.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    ordered=sorted((i['category'],i['source_group']) for i in test if i['condition']=='uniform')
    by_id={c:{r['source_group']:r for r in rows if r['condition']==c} for c in ('uniform','texture')}
    assert all(len(g)==96 for g in by_id.values()) and all(ordered[j][0]==ordered[j+23][0] for j in range(0,96,24))
    means={k:np.array([np.mean([g[i][k] for g in by_id.values()]) for _,i in ordered]) for k in ('after','before')}
    ds=means['after']-means['before']
    ids=(24*np.arange(4)[None,:,None]+np.random.default_rng(0).integers(24,size=(2000,4,24))).reshape(2000,96)
    result=dict(cutoff=best,baseline=.6,mean_AJ=float(means['after'].mean()),baseline_AJ=float(means['before'].mean()),
                difference=float(ds.mean()),paired_ci95=np.quantile(ds[ids].mean(1),[.025,.975]).tolist())
    (out/'summary.json').write_text(json.dumps(result,indent=2))
    print(result)


if __name__=='__main__':
    for arm in ('dit_open','dit_fresh','cog_alltracker','cog_alltracker_five',
                'cog_alltracker_seed43','cog_alltracker_five_seed43'):
        one=ROOT/'vr_adaptation_496'/arm
        fold=one if arm.startswith('cog_alltracker_') else ROOT/'dit_vr_eight_pass'/arm
        if (one/'after/summary.json').exists() and (fold/'dev_496/summary.json').exists():
            calibrate(arm)
        if (fold/'result.json').exists():
            selected=json.loads((fold/'result.json').read_text())['step']
            if selected!=496:
                calibrate(arm,selected)
        long_run=ROOT/'dit_vr_sixteen_pass'/arm
        if (long_run/'result.json').exists():
            selected=json.loads((long_run/'result.json').read_text())['step']
            if selected>3968:
                calibrate(arm,selected,long_run)
