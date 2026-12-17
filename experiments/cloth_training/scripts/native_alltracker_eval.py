"""Score the matched native architecture against the WAN model on the same garments."""
import argparse
import csv
import fcntl
import json
from collections import Counter
from pathlib import Path

import numpy as np
import torch

from evaluate_domain_comparison import AUDIT, QUEUE, METRICS, FIRST, OUT, NATIVE, digest, evaluate, score

INTERIM = {
    ('kubric', 4526): 'score_kubric_4526_vr_5952',
    ('vr', 5952): 'score_kubric_4526_vr_5952',
    ('kubric', 10602): 'score_kubric_10602_vr_16616',
    ('vr', 16616): 'score_kubric_10602_vr_16616',
}

def summarize(step, items, dst, domain='vr'):
    reference = OUT / INTERIM.get((domain,step),f'score_{max(step, FIRST)}')
    ref_info = json.loads((reference/'comparison.json').read_text())
    if (domain,step) in INTERIM:assert ref_info['steps'][domain] == step
    assert digest(reference/'paired_scores.csv') == ref_info['score_csv_sha256']
    with (reference/'paired_scores.csv').open() as f:
        refs = {r['clip']:r for r in csv.DictReader(f)}
    checkpoint = NATIVE/'warmup/latest.pt' if step == 496 else NATIVE/domain/f'step_{step}.pt'
    sha = digest(checkpoint)
    rows = []
    for j in items:
        if j['split'] != 'evaluation':
            continue
        name = j['clip']
        folder = AUDIT/j['path']
        ref = refs[name]
        row = {k:j[k] for k in ('clip','source_group','category','condition')}
        for key,file in [('gt','gt.npz'),('rgb','rgb.npy'),('query','queries.json')]:
            assert digest(folder/file) == j[key+'_sha256'] == ref[key+'_sha256']
        with np.load(dst/domain/(name+'.npz')) as pred, np.load(folder/'gt.npz') as gt:
            assert str(pred['checkpoint_sha256']) == sha
            assert str(pred['adapter_sha256']) == ref_info['adapter_sha256']
            for k in ('query_sha256','rgb_sha256'):
                assert str(pred[k]) == j[k]
            np.testing.assert_array_equal(pred['point_ids'],gt['point_ids'])
            q = json.loads((folder/'queries.json').read_text())
            queries = np.array([[p['frame_id'],p['x'],p['y']] for p in q],np.float32)
            np.testing.assert_array_equal(pred['queries'],queries)
            np.testing.assert_array_equal(pred['visible'], pred['visibility_and_confidence'].prod(-1)>=.6)
            metrics = score(gt,pred,queries,(256,256))
            for k,src in METRICS.items():
                row['native_'+k]=metrics[src]
                row['wan_'+k]=float(ref[('lora_' if step==496 else domain+'_')+k])
        rows.append(row)
    assert len(rows)==192 and {r['clip'] for r in rows}==refs.keys()
    dataset = 'VR-Folding' if domain == 'vr' else 'Kubric'
    setup = 'Both models have completed the same 496 Kubric warm-up draws and use 256 × 256 inputs with three refinements.' if step == 496 else f'Both use the same Kubric warm-up and {dataset} continuation draws, 256 × 256 inputs, and three refinements.'
    report = [f'# Native AllTracker and WAN + AllTracker at step {step:,}', '',
              setup + ' The native model uses an ImageNet-initialized ConvNeXt and full-network optimization. The WAN model uses a pretrained video backbone with LoRA. Models are compared on the same 96 held-out garments.', '',
              '| Appearance | Metric | Native | WAN | Native minus WAN, pp [95% CI] |', '|---|---|---:|---:|---:|']
    for cond in ('uniform','texture'):
        group=sorted((r for r in rows if r['condition']==cond),key=lambda r:(r['category'],r['source_group']))
        assert len({r['source_group'] for r in group})==96 and sorted(Counter(r['category'] for r in group).values())==[24]*4
        idx=(24*np.arange(4)[None,:,None]+np.random.default_rng(0).integers(24,size=(2000,4,24))).reshape(2000,96)
        for k in METRICS:
            n,w = [100*np.array([r[p+'_'+k] for r in group]) for p in ('native','wan')]
            d=n-w
            lo,hi=np.quantile(d[idx].mean(1),[.025,.975])
            report.append(f'| {cond} | {k} | {n.mean():.2f} | {w.mean():.2f} | {d.mean():+.2f} [{lo:+.2f}, {hi:+.2f}] |')
    path=dst/'paired_scores.csv'
    with path.with_suffix('.tmp').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    path.with_suffix('.tmp').replace(path)
    path=dst/'summary.md'
    path.with_suffix('.tmp').write_text('\n'.join(report)+'\n')
    path.with_suffix('.tmp').replace(path)
    print(path.read_text(),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('step',type=int)
    parser.add_argument('--domain',choices=['vr','kubric'],default='vr')
    args=parser.parse_args()
    step,domain=args.step,args.domain
    if step not in (496,992,25600) and (domain,step) not in INTERIM:parser.error('No matched WAN checkpoint')
    if domain=='kubric' and step==496:parser.error('Step 496 is the shared warm-up. Use the existing step-496 report.')
    torch.set_num_threads(2)
    items=[json.loads(p.read_text()) for p in sorted(QUEUE.glob('*.json'))]
    dst=NATIVE/(f'score_{step}' if domain=='vr' else f'score_kubric_{step}')
    dst.mkdir(parents=True,exist_ok=True)
    with (dst/'evaluation.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if not (dst/'summary.md').exists():
            evaluate(domain,step,items,dst,native=True)
            summarize(step,items,dst,domain)
    if step==25600 and all((NATIVE/f'{name}_{step}'/'summary.md').exists() for name in ('score','score_kubric')):
        from report_domain_interaction import main as report_interaction
        with (NATIVE/'domain_interaction.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            report_interaction(step)
