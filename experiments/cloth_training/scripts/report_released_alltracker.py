"""Compare published AllTracker outputs to its weights at the local inference settings."""
import csv
import json
from pathlib import Path

import numpy as np
import torch

from evaluate_domain_comparison import AUDIT, QUEUE, OUT, METRICS, Net, digest, predict_cohort, score


def main():
    torch.set_num_threads(2)
    items=[json.loads(p.read_text()) for p in sorted(QUEUE.glob('*.json'))]
    ckpt=AUDIT/'checkpoints/alltracker.pth'
    sha=digest(ckpt)
    state=torch.load(ckpt,weights_only=True,map_location='cpu')
    model=Net(16,init_weights=False)
    model.load_state_dict(state['model'],strict=True)
    model.cuda().eval()
    final=OUT/'score_25600'
    dst=final/'final_report/released_alltracker_matched'
    predict_cohort(model,sha,'predictions',items,dst,'evaluation',True)
    ref=json.loads((final/'comparison.json').read_text())
    assert digest(final/'paired_scores.csv')==ref['score_csv_sha256']
    with (final/'paired_scores.csv').open() as f:
        controls={r['clip']:r for r in csv.DictReader(f)}
    rows=[]
    for item in items:
        if item['split']!='evaluation':continue
        name=item['clip']; folder=AUDIT/item['path']; old=controls[name]
        assert all(item[k]==old[k] for k in ('rgb_sha256','query_sha256','gt_sha256'))
        assert digest(folder/'gt.npz')==item['gt_sha256']
        with np.load(dst/'predictions'/(name+'.npz')) as pred, np.load(folder/'gt.npz') as gt:
            assert str(pred['checkpoint_sha256'])==sha and str(pred['adapter_sha256'])==ref['adapter_sha256']
            assert all(str(pred[k])==item[k] for k in ('rgb_sha256','query_sha256'))
            np.testing.assert_array_equal(pred['point_ids'],gt['point_ids'])
            np.testing.assert_array_equal(pred['visible'],pred['visibility_and_confidence'].prod(-1)>=.6)
            m=score(gt,pred,pred['queries'],(256,256))
        row={k:item[k] for k in ('clip','condition','category','source_group')}
        for k,key in METRICS.items():
            row[k]=100*m[key];row[k+'_512_4']=100*float(old['AllTracker_'+k])
        rows.append(row)
    assert len(rows)==192 and {r['clip'] for r in rows}==controls.keys()
    with (dst/'paired_scores.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    lines=['# Released AllTracker at matched inference settings','',
           'Same released checkpoint, test clips, queries and visibility rule. The previous run used 512 × 512 and four refinement iterations. The matched run used 256 × 256 and three. This measures their combined effect.',
           '', '| Appearance | Metric | 512 / 4 | 256 / 3 | Change, pp [paired 95% CI] |','|---|---|---:|---:|---:|']
    for cond in ('uniform','texture'):
        g=sorted((r for r in rows if r['condition']==cond),key=lambda r:(r['category'],r['source_group']))
        assert len({r['source_group'] for r in g})==96 and all(len({r['category'] for r in g[i:i+24]})==1 for i in range(0,96,24))
        ids=(24*np.arange(4)[None,:,None]+np.random.default_rng(0).integers(24,size=(2000,4,24))).reshape(2000,96)
        for k in METRICS:
            a,b=[np.array([r[key] for r in g]) for key in (k+'_512_4',k)]
            d=b-a;lo,hi=np.quantile(d[ids].mean(1),[.025,.975])
            lines.append(f'| {cond} | {k} | {a.mean():.2f} | {b.mean():.2f} | {d.mean():+.2f} [{lo:+.2f}, {hi:+.2f}] |')
    lines.extend(['',f'Checkpoint SHA-256: `{sha}`'])
    tmp=dst/'summary.tmp';tmp.write_text('\n'.join(lines)+'\n');tmp.replace(dst/'summary.md')
    print('\n'.join(lines),flush=True)


if __name__=='__main__':main()
