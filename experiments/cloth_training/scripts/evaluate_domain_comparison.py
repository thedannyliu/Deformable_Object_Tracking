"""Score each continuation with the exact previous VR inference adapter and fixed queries."""
import argparse
import csv
import fcntl
import hashlib
import json
import os
import time
from collections import Counter
from pathlib import Path

import numpy as np
from train_domain_comparison import OUT, BASE, FIRST, digest
from train_wan_alltracker import NATIVE, Net
from vr_wan_alltracker import AUDIT, QUEUE, OUT as ORIGINAL, SlidingTracker, inputs, predict
from tracking_benchmark.evaluation.vr_official_metrics import score
import torch

METRICS={'AJ':'average_jaccard','delta_avg':'average_pts_within_thresh','OA':'occlusion_accuracy'}

@torch.inference_mode()
def check_native_window(model,video):
    # Native sliding inference encodes frame zero as a singleton. Direct forward
    # encodes it in a 16-frame CNN batch, which can select different CUDA kernels.
    # Compare the deployed sliding entry point on the full and truncated clip.
    first=video[:,:16]
    flow,vc,_,_=model.forward_sliding(video,iters=3)
    short,short_vc,_,_=model.forward_sliding(first,iters=3)
    torch.testing.assert_close(flow[:,:16],short,atol=2e-4,rtol=1e-4)
    torch.testing.assert_close(vc[:,:16],short_vc,atol=2e-5,rtol=1e-4)
    direct,direct_vc,_,_=model(first,iters=3)
    assert torch.isfinite(direct).all() and torch.isfinite(direct_vc).all()
    print('Native sliding-window parity passed. Direct API max differences (pixels, probability):',
          float((short-direct.cpu()).abs().max()),float((short_vc-direct_vc.cpu()).abs().max()),flush=True)


def evaluate(domain,step,items,output,native=False,split='evaluation'):
    ckpt=(NATIVE if native else OUT)/domain/f'step_{step}.pt'
    if native and step==496:
        ckpt=NATIVE/'warmup/latest.pt'
    cksha=digest(ckpt)
    state=torch.load(ckpt,map_location='cpu',weights_only=True)
    assert state['step']==step and state['mode']==('native' if native else 'lora')
    if not native or step!=496:
        base=digest(NATIVE/'warmup/latest.pt') if native else json.loads((BASE/'comparison.json').read_text())['modes']['lora']['checkpoint_sha256']
        assert state['domain']==domain and state['parent']==base
    torch.manual_seed(12)
    model=Net(16,init_weights=False) if native else SlidingTracker('lora',16)
    assert {n for n,p in model.named_parameters() if p.requires_grad}==set(state['params'])
    model.load_state_dict(state['params'],strict=False)
    model.cuda().eval()
    predict_cohort(model,cksha,domain,items,output,split,native)


def predict_cohort(model,cksha,domain,items,output,split,native):
    device=torch.cuda.get_device_name()
    video,query,_=inputs(next(j for j in items if j['split']=='development'))
    if native:check_native_window(model,video)
    else:predict(model,video,query,check=True)
    dst=output/domain
    dst.mkdir(parents=True,exist_ok=True)
    adapter=digest(Path(__file__).with_name('vr_wan_alltracker.py'))
    for j in items:
        if j['split']!=split:continue
        path=dst/(j['clip']+'.npz')
        with path.with_suffix('.lock').open('a') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:continue
            if path.exists():
                with np.load(path) as old:assert str(old['checkpoint_sha256'])==cksha and str(old['adapter_sha256'])==adapter
                continue
            video,query,ids=inputs(j)
            preds=predict(model,video,query)
            tmp=path.with_suffix('.tmp')
            with tmp.open('wb') as f:
                np.savez_compressed(f,**preds,queries=query,point_ids=ids,rgb_sha256=j['rgb_sha256'],query_sha256=j['query_sha256'],
                                    checkpoint_sha256=cksha,adapter_sha256=adapter,job=os.environ['SLURM_JOB_ID'],gpu=device)
            tmp.replace(path)
            print(domain,j['clip'],flush=True)


def summarize(steps,items,dst):
    hashes={m:digest(OUT/m/f'step_{step}.pt') for m,step in steps.items()}
    previous=json.loads((ORIGINAL/'comparison.json').read_text())
    assert digest(ORIGINAL/'paired_scores.csv')==previous['score_csv_sha256']
    adapter=digest(Path(__file__).with_name('vr_wan_alltracker.py'))
    assert adapter==previous['adapter_sha256']
    with (ORIGINAL/'paired_scores.csv').open() as f: refs={r['clip']:r for r in csv.DictReader(f)}
    milestone = {}
    if min(steps.values()) > FIRST:
        first = OUT / f'score_{FIRST}'
        previous_milestone = json.loads((first/'comparison.json').read_text())
        assert previous_milestone['adapter_sha256'] == adapter
        assert digest(first/'paired_scores.csv') == previous_milestone['score_csv_sha256']
        with (first/'paired_scores.csv').open() as f:
            milestone = {row['clip']:row for row in csv.DictReader(f)}
        assert milestone.keys() == refs.keys()
    rows=[]
    for j in items:
        if j['split']!='evaluation':continue
        folder=AUDIT/j['path']; ref=refs[j['clip']]
        row={k:j[k] for k in ('clip','source_group','category','condition')}
        for k,fn in [('rgb','rgb.npy'),('query','queries.json'),('gt','gt.npz')]:
            key=k+'_sha256'; assert digest(folder/fn)==ref[key]==j[key];row[key]=ref[key]
        if milestone:
            old_row = milestone[j['clip']]
            assert all(old_row[k] == row[k] for k in row)
            for domain in steps:
                for metric in METRICS:
                    row[f'{domain}_{FIRST}_{metric}'] = float(old_row[f'{domain}_{metric}'])
        qs=json.loads((folder/'queries.json').read_text())
        query=np.array([[q['frame_id'],q['x'],q['y']] for q in qs],np.float32)
        with np.load(folder/'gt.npz') as gt:
            for old in ['lora','frozen','AllTracker','DiTracker','stationary']:
                for k in METRICS:row[old+'_'+k]=float(ref[old+'_'+k])
            for m in hashes:
                path=dst/m/(j['clip']+'.npz')
                with np.load(path) as pred:
                    assert str(pred['adapter_sha256'])==adapter and str(pred['checkpoint_sha256'])==hashes[m]
                    assert all(str(pred[k+'_sha256'])==j[k+'_sha256'] for k in ('query','rgb'))
                    np.testing.assert_array_equal(pred['queries'],query)
                    np.testing.assert_array_equal(pred['point_ids'],gt['point_ids'])
                    assert np.isfinite(pred['tracks']).all() and pred['tracks'].shape==(j['frames'],16,2)
                    np.testing.assert_array_equal(pred['visible'],pred['visibility_and_confidence'].prod(-1)>=.6)
                    vals=score(gt,pred,query,(256,256))
                    for k,v in METRICS.items():row[m+'_'+k]=vals[v]
                    row[m+'_sha256']=digest(path)
        rows.append(row)
    assert len(rows)==192 and set(refs)=={r['clip'] for r in rows}
    summary={}
    for cond in ('uniform','texture'):
        sub=sorted([r for r in rows if r['condition']==cond],key=lambda r:(r['category'],r['source_group']))
        assert len({r['source_group'] for r in sub})==96 and list(Counter(r['category'] for r in sub).values())==[24]*4
        idx=(24*np.arange(4)[None,:,None]+np.random.default_rng(0).integers(24,size=(2000,4,24))).reshape(2000,96)
        scores={};ci={}
        def values(m,k):return 100*np.array([r[m+'_'+k] for r in sub])
        for m in ('kubric','vr','lora','frozen','AllTracker','DiTracker','stationary'):
            scores[m]={k:values(m,k).mean() for k in METRICS}
        contrasts = [('vr','kubric'),('vr','lora'),('kubric','lora')]
        if milestone:
            contrasts.extend((domain,f'{domain}_{FIRST}') for domain in steps)
        for a,b in contrasts:
            ci[a+' minus '+b]={}
            for k in METRICS:
                d=values(a,k)-values(b,k)
                ci[a+' minus '+b][k]=[float(d.mean()),*np.quantile(d[idx].mean(1),[.025,.975]).tolist()]
        summary[cond]=dict(scores_percent=scores,paired_difference_and_ci95_pp=ci)
    path=dst/'paired_scores.csv';temp=path.with_suffix('.tmp')
    with temp.open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    temp.replace(path)
    p=dst/'comparison.json';temp=p.with_suffix('.tmp')
    result=dict(steps=steps,assets=96,predictions=384,adapter_sha256=adapter,checkpoints=hashes,baseline_csv_sha256=previous['score_csv_sha256'],
                score_csv_sha256=digest(path),summary=summary)
    if steps['kubric']==steps['vr']:
        result['step']=steps['vr']
        title=f"at update {steps['vr']:,}"
    else:
        title=f"at Kubric update {steps['kubric']:,} and VR update {steps['vr']:,}"
    lines=[f'# VR-Folding paired evaluation {title}', '',
           'Both branches start from the same Kubric LoRA checkpoint at step 496. The 96 held-out garments contribute one uniform and one textured clip each. Scores are clip-weighted percentages.', '',
           '| Model | Uniform AJ | Uniform δ avg | Uniform OA | Textured AJ | Textured δ avg | Textured OA |',
           '|---|---:|---:|---:|---:|---:|---:|']
    labels={'kubric':'Kubric continuation','vr':'VR-Folding continuation','lora':'LoRA at step 496','frozen':'Frozen WAN at step 496',
            'AllTracker':'Released AllTracker','DiTracker':'Released DiTracker','stationary':'Stationary and always visible'}
    for m,label in labels.items():
        nums=[summary[c]['scores_percent'][m][k] for c in ('uniform','texture') for k in METRICS]
        lines.append('| '+label+' | '+' | '.join(f'{v:.2f}' for v in nums)+' |')
    lines+=['','Paired AJ differences in percentage points with 95% intervals from 2,000 garment resamples stratified by category.', '',
            '| Comparison | Uniform | Textured |','|---|---:|---:|']
    for pair in ('vr minus kubric','vr minus lora','kubric minus lora'):
        cells=[]
        for cond in ('uniform','texture'):
            mean,lo,hi=summary[cond]['paired_difference_and_ci95_pp'][pair]['AJ']
            cells.append(f'{mean:+.2f} [{lo:+.2f}, {hi:+.2f}]')
        lines.append('| '+pair+' | '+' | '.join(cells)+' |')
    if milestone:
        result['milestone_csv_sha256'] = previous_milestone['score_csv_sha256']
        lines += ['', f'Change from each branch’s update {FIRST:,} checkpoint. Values are paired percentage-point differences with garment-level 95% intervals.', '',
                  '| Training branch | Appearance | Δ AJ | Δ δ avg | Δ OA |', '|---|---|---:|---:|---:|']
        for m, step in steps.items():
            for cond in ('uniform','texture'):
                paired = summary[cond]['paired_difference_and_ci95_pp'][f'{m} minus {m}_{FIRST}']
                cells = [f'{mean:+.2f} [{lo:+.2f}, {hi:+.2f}]' for mean,lo,hi in (paired[k] for k in METRICS)]
                lines.append('| '+ ' | '.join([f'{labels[m]} ({step:,})',cond,*cells]) + ' |')
        if steps['vr'] != steps['kubric']:
            lines += ['', 'The two snapshots have different training budgets. Their head-to-head gap includes differences in both domain and update count.']
    report=dst/'summary.md'
    tmp_report=report.with_suffix('.tmp')
    tmp_report.write_text('\n'.join(lines)+'\n');tmp_report.replace(report)
    temp.write_text(json.dumps(result,allow_nan=False,indent=2)+'\n');temp.replace(p)
    print(json.dumps(summary),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['kubric','vr','score'])
    p.add_argument('step',type=int,help='VR checkpoint step, also used for Kubric by default')
    p.add_argument('--kubric-step',type=int,help='Kubric checkpoint step when the snapshots differ')
    args=p.parse_args()
    torch.set_num_threads(2)
    items=[json.loads(p.read_text()) for p in sorted(QUEUE.glob('*.json'))]
    steps={'vr':args.step,'kubric':args.step if args.kubric_step is None else args.kubric_step}
    dst=OUT/(f'score_{args.step}' if steps['kubric']==steps['vr'] else f"score_kubric_{steps['kubric']}_vr_{steps['vr']}")
    if args.action=='score':
        with (dst/'aggregate.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            report=dst/'comparison.json'
            if report.exists():
                saved=json.loads(report.read_text())
                assert saved['score_csv_sha256']==digest(dst/'paired_scores.csv')
            else:summarize(steps,items,dst)
    else:evaluate(args.action,steps[args.action],items,dst)
