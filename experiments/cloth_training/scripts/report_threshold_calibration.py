"""Choose one visibility cutoff on the development garments; apply it once to both test appearances."""
import csv
import json
from pathlib import Path

import numpy as np
import torch

from evaluate_domain_comparison import OUT, QUEUE, AUDIT, METRICS, evaluate, digest, score
from train_domain_comparison import VR

FINAL = OUT/'score_25600'
DEST = FINAL/'final_report'/'calibration'
GRID = [i/20 for i in range(1,20)]
BASELINE = 0.6


def threshold_scores(item, pred_dir, thresholds, checkpoint, adapter):
    folder = AUDIT/item['path']
    assert digest(folder/'gt.npz') == item['gt_sha256']
    with np.load(pred_dir/(item['clip']+'.npz')) as pred, np.load(folder/'gt.npz') as gt:
        assert str(pred['checkpoint_sha256']) == checkpoint and str(pred['adapter_sha256']) == adapter
        assert str(pred['query_sha256']) == item['query_sha256'] and str(pred['rgb_sha256']) == item['rgb_sha256']
        np.testing.assert_array_equal(pred['point_ids'],gt['point_ids'])
        result = {}
        for threshold in thresholds:
            visible = pred['visibility_score'] >= threshold
            if threshold == BASELINE:
                np.testing.assert_array_equal(visible,pred['visible'])
            metrics = score(gt,dict(tracks=pred['tracks'],visible=visible),pred['queries'],(256,256))
            result[threshold] = {key:100*metrics[name] for key,name in METRICS.items()}
        return result


def main():
    torch.set_num_threads(2)
    jobs = [json.loads(p.read_text()) for p in sorted(QUEUE.glob('*.json'))]
    dev = [j for j in jobs if j['split']=='development']
    test = [j for j in jobs if j['split']=='evaluation']
    groups = lambda seq:{j['source_group'] for j in seq}
    train = {s.split('_',1)[1] for s in json.loads((VR/'manifest/train.json').read_text())['clips']}
    assert len(dev)==8 and len(groups(dev))==4 and len(test)==192 and len(groups(test))==96
    assert groups(dev).isdisjoint(groups(test)) and train.isdisjoint(groups(dev)|groups(test))
    evaluate('vr',25600,dev,DEST,native=False,split='development')
    ref = json.loads((FINAL/'comparison.json').read_text())
    checksum, adapter = ref['checkpoints']['vr'],ref['adapter_sha256']
    scores = [threshold_scores(j,DEST/'vr',GRID,checksum,adapter) for j in dev]
    averages = {t:float(np.mean([s[t]['AJ'] for s in scores])) for t in GRID}
    t = max(GRID,key=lambda v:(averages[v],-abs(v-BASELINE),-v))
    selection = dict(criterion='Mean development clip AJ; ties closest to 0.60, then lower threshold',
                     clips=[j['clip'] for j in dev],mean_development_AJ=averages,threshold=t)
    (DEST/'development_selection.json').write_text(json.dumps(selection,indent=2)+'\n')
    assert digest(FINAL/'paired_scores.csv') == ref['score_csv_sha256']
    with (FINAL/'paired_scores.csv').open() as f:
        refs={r['clip']:r for r in csv.DictReader(f)}
    rows = []
    for j in test:
        scores=threshold_scores(j,FINAL/'vr',[BASELINE,t],checksum,adapter)
        row={k:j[k] for k in ('clip','source_group','category','condition')}
        for k in METRICS:
            assert abs(scores[BASELINE][k]-100*float(refs[j['clip']]['vr_'+k]))<1e-7
            row[k]=scores[t][k]
            row['diff_'+k]=scores[t][k]-scores[BASELINE][k]
        rows.append(row)
    with (DEST/'test_scores.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    report=[f'# Visibility calibration at step 25,600', '',
            f'One threshold ({t:.2f}) was selected for both appearances on the four reserved development garments (eight renders), maximizing mean AJ over thresholds 0.05 through 0.95 in increments of 0.05. The original cutoff was 0.60. The same saved coordinates and probabilities are used for the 96 evaluation garments.', '',
            '| Appearance | Metric | Calibrated score | Change from 0.60, pp [paired 95% CI] |','|---|---|---:|---:|']
    for c in ('uniform','texture'):
        sub=sorted((r for r in rows if r['condition']==c),key=lambda r:(r['category'],r['source_group']))
        assert len(sub)==96 and len(set(r['category'] for r in sub))==4 and all(len({r['category'] for r in sub[i:i+24]})==1 for i in range(0,96,24))
        idx=(24*np.arange(4)[None,:,None]+np.random.default_rng(0).integers(24,size=(2000,4,24))).reshape(2000,96)
        for k in METRICS:
            v=np.mean([r[k] for r in sub]);d=np.array([r['diff_'+k] for r in sub])
            lo,hi=np.quantile(d[idx].mean(1),[.025,.975])
            report.append(f'| {c} | {k} | {v:.2f} | {d.mean():+.2f} [{lo:+.2f}, {hi:+.2f}] |')
    report += ['','The test cohort was previously used for diagnosis. This follow-up is exploratory. Intervals resample test garments and condition on the selected cutoff.']
    tmp=DEST/'summary.tmp';tmp.write_text('\n'.join(report)+'\n');tmp.replace(DEST/'summary.md')
    print('\n'.join(report),flush=True)


if __name__=='__main__':main()
