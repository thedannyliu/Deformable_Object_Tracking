"""Estimate the paired architecture-by-training-domain interaction at a common step."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np

ROOT=Path('/storage/ice-shared/cs8803dml/Deformable-Tracking/results')


def main(step):
    scored=ROOT/'native_alltracker_matched'
    scores={}
    for key,path in [('vr',scored/f'score_{step}'),('kubric',scored/f'score_kubric_{step}')]:
        assert (path/'summary.md').is_file()
        with (path/'paired_scores.csv').open() as f:
            scores[key]={r['clip']:r for r in csv.DictReader(f)}
    assert len(scores['vr'])==192 and scores['vr'].keys()==scores['kubric'].keys()
    with (ROOT/f'wan_domain_comparison/score_{step}/paired_scores.csv').open() as f:
        original={r['clip']:r for r in csv.DictReader(f)}
    per_clip=[]
    for clip,vr in scores['vr'].items():
        kubric=scores['kubric'][clip]
        row={k:vr[k] for k in ('clip','condition','category','source_group')}
        assert all(kubric[k]==original[clip][k]==v for k,v in row.items())
        for metric in ('AJ','delta_avg','OA'):
            for domain,r in [('vr',vr),('kubric',kubric)]:
                assert float(r['wan_'+metric])==float(original[clip][domain+'_'+metric])
            for model in ('wan','native'):
                row[model+'_'+metric]=100*(float(vr[model+'_'+metric])-float(kubric[model+'_'+metric]))
            row['interaction_'+metric]=row['wan_'+metric]-row['native_'+metric]
        per_clip.append(row)
    out=ROOT/'wan_vr_ablations'/f'domain_interaction_{step}'
    out.mkdir(exist_ok=True)
    with (out/'paired.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=per_clip[0])
        writer.writeheader()
        writer.writerows(per_clip)
    lines=[f'# Training-domain interaction at step {step:,}','',
           'For each garment, subtract the Kubric-continuation score from the VR-continuation score for each training recipe, then subtract the native gain from the WAN gain. Bootstraps resample garments within category and condition on one training run per cell.',
           '', '| Appearance | Metric | VR minus Kubric, WAN | VR minus Kubric, native | Interaction, pp [95% CI] |',
           '|---|---|---:|---:|---:|']
    for cond in ('uniform','texture'):
        group=sorted((r for r in per_clip if r['condition']==cond),key=lambda r:(r['category'],r['source_group']))
        assert len({r['source_group'] for r in group})==96 and len({r['category'] for r in group})==4
        assert all(len({r['category'] for r in group[i:i+24]})==1 for i in range(0,96,24))
        ids=(24*np.arange(4)[None,:,None]+np.random.default_rng(0).integers(24,size=(2000,4,24))).reshape(2000,96)
        for metric in ('AJ','delta_avg','OA'):
            w,n,d=[np.array([r[t+'_'+metric] for r in group]) for t in ('wan','native','interaction')]
            lo,hi=np.quantile(d[ids].mean(1),[.025,.975])
            lines.append(f'| {cond} | {metric} | {w.mean():+.2f} | {n.mean():+.2f} | {d.mean():+.2f} [{lo:+.2f}, {hi:+.2f}] |')
    (out/'summary.md').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('step',type=int,choices=[992,25600])
    main(parser.parse_args().step)
