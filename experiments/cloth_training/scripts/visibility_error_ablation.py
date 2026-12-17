"""Measure AJ headroom from correcting each visibility error with ground truth."""
import csv
import json
import os
import numpy as np

from wan_ablation import ABLATIONS, ARMS, AUDIT, OUT, QUEUE, digest, metrics, report

GROUP='visibility_error_oracle'
ARMS[GROUP]=('raw','correct_false_visible','correct_missed_visible','correct_both')


def main():
    results=OUT/'score_25600'
    destination=ABLATIONS/GROUP
    destination.mkdir(parents=True,exist_ok=True)
    with (results/'paired_scores.csv').open() as f:
        refs={r['clip']:r for r in csv.DictReader(f)}
    info=json.loads((results/'comparison.json').read_text())
    assert digest(results/'paired_scores.csv')==info['score_csv_sha256']
    rows=[]
    for manifest in sorted(QUEUE.glob('*.json')):
        j=json.loads(manifest.read_text())
        if j['split']!='evaluation':continue
        name=j['clip']
        folder=AUDIT/j['path']
        assert digest(folder/'gt.npz')==refs[name]['gt_sha256']==j['gt_sha256']
        with np.load(folder/'gt.npz') as gt,np.load(results/'vr'/(name+'.npz')) as pred:
            assert str(pred['checkpoint_sha256'])==info['checkpoints']['vr']
            assert str(pred['adapter_sha256'])==info['adapter_sha256']
            assert all(str(pred[k])==refs[name][k]==j[k] for k in ('rgb_sha256','query_sha256'))
            np.testing.assert_array_equal(pred['point_ids'],gt['point_ids'])
            known=gt['visibility_labeled'].astype(bool)
            known[0]=False
            v=gt['visible'].astype(bool)
            raw=pred['visible'].astype(bool)
            corrected=(raw,raw & ~(known & ~v),raw | (known & v),np.where(known,v,raw))
            scores={arm:metrics(gt,dict(tracks=pred['tracks'],visible=vis),pred['queries']) for arm,vis in zip(ARMS[GROUP],corrected)}
            assert scores['correct_both']['OA']==100.0
            assert abs(scores['raw']['AJ']-100*float(refs[name]['vr_AJ']))<1e-7
            assert len({s['delta_avg'] for s in scores.values()})==1
        row={k:j[k] for k in ('clip','source_group','category','condition')}
        rows.append(dict(**row,scores=scores))
    assert {r['clip'] for r in rows}==refs.keys() and len(rows)==192
    tmp=destination/'paired_scores.tmp'
    tmp.write_text(json.dumps(rows)+'\n')
    os.replace(tmp,destination/'paired_scores.json')
    report(destination,GROUP,rows)


if __name__=='__main__':
    main()
