"""Threshold-independent occlusion ranking after the one- versus two-weight experiment."""
import csv
import json
from pathlib import Path

import numpy as np

from evaluate_domain_comparison import AUDIT, QUEUE, digest
from train_domain_comparison import ABLATIONS, OCCLUSION, TRIAL_END


def ranking_metrics(hidden, scores):
    # Collapse tied scores before tracing the empirical ROC and precision-recall curves.
    order=np.argsort(-scores,kind='stable')
    sorted_scores=scores[order]
    ends=np.r_[np.flatnonzero(np.diff(sorted_scores)), len(order)-1]
    tp=np.cumsum(hidden[order],dtype=np.float64)[ends]
    fp=(ends+1)-tp
    tpr=np.r_[0.0,tp/tp[-1]]
    fpr=np.r_[0.0,fp/fp[-1]]
    auc=np.sum(np.diff(fpr)*(tpr[1:]+tpr[:-1])*.5)
    ap=np.sum(np.diff(tpr)*(tp/(ends+1)))
    return 100*auc,100*ap


def main():
    labels=np.array([True,False,True,False])
    assert ranking_metrics(labels,labels.astype(float))==(100.0,100.0)
    assert ranking_metrics(labels,np.ones(4))==(50.0,50.0)
    final=OCCLUSION/f'score_{TRIAL_END}'
    assert (final/'summary.json').is_file()
    with (final/'paired_scores.csv').open() as f:
        refs={r['clip']:r for r in csv.DictReader(f)}
    hashes={key:digest(OCCLUSION/key/f'step_{TRIAL_END}.pt') for key in ('control','weighted')}
    rows=[]
    for manifest in sorted(QUEUE.glob('*.json')):
        j=json.loads(manifest.read_text())
        if j['split']!='evaluation':continue
        name=j['clip']
        folder=AUDIT/j['path']
        assert digest(folder/'gt.npz')==j['gt_sha256']
        row={k:j[k] for k in ('clip','condition','source_group','category')}
        with np.load(folder/'gt.npz') as gt:
            known=gt['visibility_labeled'][1:].astype(bool)
            hidden=(~gt['visible'][1:].astype(bool))[known]
            assert hidden.any() and (~hidden).any()
            row['occluded_prevalence']=100*hidden.mean()
            for arm in hashes:
                with np.load(final/arm/(name+'.npz')) as pred:
                    np.testing.assert_array_equal(pred['point_ids'],gt['point_ids'])
                    assert str(pred['checkpoint_sha256'])==hashes[arm]
                    assert all(str(pred[k])==j[k] for k in ('rgb_sha256','query_sha256'))
                    v=pred['visibility_score'][1:][known]
                    np.testing.assert_array_equal(v>=.6,pred['visible'][1:][known])
                    assert abs(100*(v[hidden]>=.6).mean()-float(refs[name][arm+'_false_visible']))<1e-7
                    row[arm+'_AUROC'],row[arm+'_AP']=ranking_metrics(hidden, -v)
        rows.append(row)
    assert {r['clip'] for r in rows}==refs.keys() and len(rows)==192
    dst=ABLATIONS/'occlusion_ranking'
    dst.mkdir(exist_ok=True)
    with (dst/'paired.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
    table=['# Occlusion ranking after 496 VR updates','',
           'Occlusion is the positive class. Per-clip AUROC and average precision use the negative of the same continuous visibility × confidence score, all known post-query visibility labels and no threshold selection. Scores are percentages and are averaged across garments within each appearance.',
           '', '| Appearance | Metric | Control | Weight 2 | Difference in pp [paired 95% CI] |','|---|---|---:|---:|---:|']
    for cond in ('uniform','texture'):
        group=sorted((r for r in rows if r['condition']==cond),key=lambda r:(r['category'],r['source_group']))
        assert len({r['source_group'] for r in group})==96 and all(len({r['category'] for r in group[i:i+24]})==1 for i in range(0,96,24))
        indices=(24*np.arange(4)[None,:,None]+np.random.default_rng(0).integers(24,size=(2000,4,24))).reshape(2000,96)
        for k in ('AUROC','AP'):
            a,b=[np.array([r[arm+'_'+k] for r in group]) for arm in hashes]
            diff=b-a
            lo,hi=np.quantile(diff[indices].mean(1),[.025,.975])
            table.append(f'| {cond} | {k} | {a.mean():.2f} | {b.mean():.2f} | {diff.mean():+.2f} [{lo:+.2f}, {hi:+.2f}] |')
    tmp=dst/'summary.tmp'
    tmp.write_text('\n'.join(table)+'\n')
    tmp.replace(dst/'summary.md')
    print('\n'.join(table))


if __name__=='__main__':main()
