"""Paired WAN tracking ablations on the frozen 96-garment VR-Folding cohort."""
import argparse
import csv
import fcntl
import json
import os
from pathlib import Path

import numpy as np
import torch

from evaluate_domain_comparison import AUDIT, QUEUE, METRICS, SlidingTracker, inputs, predict, score
from train_domain_comparison import ABLATIONS, BASE, OUT, digest

ARMS = {
    'matching': ('full', 'without_wan_cost', 'without_rgb_cost', 'without_both_costs'),
    'training': ('adapt', 'fixed'),
    'visibility': ('raw', 'causal_mean3', 'causal_median3'),
}


def load(model, path):
    state = torch.load(path, map_location='cpu', weights_only=True)
    assert state['mode'] == 'lora'
    params = {n for n,p in model.named_parameters() if p.requires_grad}
    assert set(state['params']) == params
    result = model.load_state_dict(state['params'], strict=False)
    assert not result.unexpected_keys and params.isdisjoint(result.missing_keys)
    return model.cuda().eval()


class MatchingTracker(SlidingTracker):
    def start_clip(self):
        self.features = []
        self.replay = False
        self.arm = 'full'

    def get_fmaps(self, images_, B, T, sw, is_training):
        assert not is_training
        if not self.replay:
            keys = super().get_fmaps(images_, B, T, sw, is_training)
            self.features.append((T, keys, self.anchor))
        else:
            frames, keys, self.anchor = self.features[self.cursor]
            assert frames == T
            self.cursor += 1
        return keys

    def forward_window(self, fmap1_single, fmaps2, *args, **kwargs):
        # Only the target maps enter the correlation calculation. Anchor maps also
        # initialize the recurrent state and context and are preserved in every arm.
        if self.arm != 'full':
            wan, rgb = fmaps2.chunk(2, dim=2)
            if self.arm in ('without_wan_cost', 'without_both_costs'):
                wan = torch.zeros_like(wan)
            if self.arm in ('without_rgb_cost', 'without_both_costs'):
                rgb = torch.zeros_like(rgb)
            fmaps2 = torch.cat((wan, rgb), dim=2)
        return super().forward_window(fmap1_single, fmaps2, *args, **kwargs)


def matching_predictions(model, video, queries):
    model.start_clip()
    for index, arm in enumerate(ARMS['matching']):
        model.arm, model.replay, model.cursor = arm, bool(index), 0
        result = predict(model, video, queries)
        if model.replay:
            assert model.cursor == len(model.features)
        yield arm, result
    model.features.clear()


def visibility_predictions(saved):
    scores = saved['visibility_score']
    history = np.stack([scores[np.maximum(np.arange(len(scores))-lag, 0)] for lag in (0,1,2)])
    for arm, values in zip(ARMS['visibility'], [scores, history.mean(0), np.median(history, axis=0)]):
        yield arm, dict(tracks=saved['tracks'], visible=values >= .6)


def metrics(gt, pred, q):
    values = score(gt, pred, q, (256,256))
    out = {k:100*float(values[v]) for k,v in METRICS.items()}
    valid, vis = (gt[k][1:].astype(bool) for k in ('visibility_labeled','visible'))
    pv = pred['visible'][1:].astype(bool)
    out['false_visible'] = 100 * float(pv[valid & ~vis].mean())
    out['missed_visible'] = 100 * float((~pv[valid & vis]).mean())
    assert np.isfinite(list(out.values())).all()
    return out


def write_json(path, value):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, indent=2)+'\n')
    tmp.replace(path)


def setup(group, items, source, design):
    if group == 'visibility':
        return {}
    torch.manual_seed(12)
    if group == 'matching':
        model = load(MatchingTracker('lora',16), source)
        dev = next(j for j in items if j['split']=='development')
        video, q, _ = inputs(dev)
        for arm, cached in list(matching_predictions(model,video,q)):
            model.start_clip()
            model.arm = arm
            check = predict(model,video,q)
            np.testing.assert_allclose(check['tracks'], cached['tracks'], rtol=1e-5, atol=1e-4)
            np.testing.assert_array_equal(check['visible'], cached['visible'])
        return {'model': model}
    models = {}
    parent = torch.load(BASE/'lora/latest.pt',map_location='cpu',weights_only=True)['params']
    lora_keys = [k for k in parent if '.lora_' in k]
    assert len(lora_keys)==4
    logs = []
    for arm in ARMS[group]:
        path = ABLATIONS/'training'/arm/'step_992.pt'
        state = torch.load(path,map_location='cpu',weights_only=True)
        assert state['parent']==design['warmup'] and state['lora_policy']==arm and state['step']==992
        changes=[float((state['params'][k]-parent[k]).abs().max()) for k in lora_keys]
        assert (max(changes)==0) if arm=='fixed' else (max(changes)>0)
        records = [json.loads(line) for line in (path.parent/'train.jsonl').read_text().splitlines()]
        assert [r['step'] for r in records]==list(range(497,993))
        logs.append([(r['clips'],r['queries'],r['draw_sha256'],r['job'],r['device']) for r in records])
        torch.manual_seed(12)
        models[arm] = load(SlidingTracker('lora',16),path)
    assert logs[0]==logs[1]
    return models


def report(dst, group, rows):
    arms = ARMS[group]
    ref = arms[0]
    paired = []
    for appearance in ('uniform','texture'):
        subset = sorted((r for r in rows if r['condition']==appearance),key=lambda r:(r['category'],r['source_group']))
        assert len({r['source_group'] for r in subset})==96
        assert all(len({r['category'] for r in subset[i:i+24]})==1 for i in range(0,96,24))
        indices = (np.arange(4)[None,:,None]*24 +
                   np.random.default_rng(0).integers(24,size=(2000,4,24))).reshape(2000,96)
        for arm in arms:
            for k in subset[0]['scores'][ref]:
                data=np.array([r['scores'][arm][k] for r in subset])
                diff=data-np.array([r['scores'][ref][k] for r in subset])
                lo,hi=np.quantile(diff[indices].mean(1),[.025,.975])
                paired.append(dict(appearance=appearance,arm=arm,metric=k,mean=float(data.mean()),
                                   difference_pp=float(diff.mean()),low=float(lo),high=float(hi)))
    write_json(dst/'summary.json', paired)
    lines=['# '+group.capitalize()+' ablation','',
           'Same 96 garments, paired by asset within appearance. Intervals resample garments within category and condition on this checkpoint and seed.',
           '',f'| Appearance | Arm | AJ | Δ AJ vs {ref} [95% CI] | δ avg | OA | False visible | Missed visible |',
           '|---|---|---:|---:|---:|---:|---:|---:|']
    for appearance in ('uniform','texture'):
        for arm in arms:
            m={r['metric']:r for r in paired if r['appearance']==appearance and r['arm']==arm}
            a=m['AJ']
            lines.append(f"| {appearance} | {arm} | {a['mean']:.2f} | {a['difference_pp']:+.2f} [{a['low']:+.2f}, {a['high']:+.2f}] | "+
                         ' | '.join(f"{m[k]['mean']:.2f}" for k in ('delta_avg','OA','false_visible','missed_visible'))+' |')
    text='\n'.join(lines)+'\n'
    tmp=dst/'summary.tmp'
    tmp.write_text(text)
    tmp.replace(dst/'summary.md')
    print(text,flush=True)


def run(group):
    dst=ABLATIONS/(group+'_evaluation')
    dst.mkdir(exist_ok=True,parents=True)
    step=992 if group=='training' else 25600
    base=OUT/f'score_{step}'
    source=OUT/'vr'/f'step_{step}.pt'
    info=json.loads((base/'comparison.json').read_text())
    assert digest(source)==info['checkpoints']['vr']
    assert digest(base/'paired_scores.csv')==info['score_csv_sha256']
    with (base/'paired_scores.csv').open() as f:
        references={r['clip']:r for r in csv.DictReader(f)}
    items=[json.loads(p.read_text()) for p in sorted(QUEUE.glob('*.json'))]
    design=dict(group=group,arms=ARMS[group],reference=info['checkpoints']['vr'],
                warmup=digest(BASE/'lora/latest.pt'),source_code=digest(Path(__file__)),
                inference_adapter=digest(Path(__file__).with_name('vr_wan_alltracker.py')),
                threshold=0.6,seed=12)
    assert design['inference_adapter']==info['adapter_sha256']
    if group=='training':
        design['trained_checkpoints']={arm:digest(ABLATIONS/'training'/arm/'step_992.pt') for arm in ARMS[group]}
    with (dst/'worker.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if (dst/'design.json').exists():
            assert json.loads((dst/'design.json').read_text())==json.loads(json.dumps(design))
        else:write_json(dst/'design.json',design)
        models=setup(group,items,source,design)
        records=dst/'clips'
        records.mkdir(exist_ok=True)
        rows=[]
        for j in items:
            if j['split']!='evaluation':continue
            path=records/(j['clip']+'.json')
            if path.exists():
                rows.append(json.loads(path.read_text()))
                continue
            folder=AUDIT/j['path']
            ref=references[j['clip']]
            assert all(ref[k]==j[k] for k in ('query_sha256','rgb_sha256','gt_sha256'))
            assert digest(folder/'gt.npz')==j['gt_sha256']
            with np.load(folder/'gt.npz') as gt, np.load(base/'vr'/(j['clip']+'.npz')) as saved:
                assert str(saved['checkpoint_sha256'])==design['reference']
                assert all(str(saved[k])==ref[k] for k in ('query_sha256','rgb_sha256'))
                np.testing.assert_array_equal(gt['point_ids'],saved['point_ids'])
                q=saved['queries']
                if group=='visibility':
                    predictions=visibility_predictions(saved)
                else:
                    video,actual,ids=inputs(j)
                    np.testing.assert_array_equal(actual,q)
                    np.testing.assert_array_equal(ids,gt['point_ids'])
                    predictions=(matching_predictions(models['model'],video,q) if group=='matching'
                                 else ((arm,predict(models[arm],video,q)) for arm in ARMS[group]))
                results={arm:metrics(gt,pred,q) for arm,pred in predictions}
                baseline=metrics(gt,saved,q)
                assert abs(baseline['AJ']-100*float(ref['vr_AJ']))<1e-7
                if group=='visibility':assert results['raw']==baseline
                row={k:j[k] for k in ('clip','source_group','category','condition')}
                row.update(scores=results,historical=baseline,job=os.getenv('SLURM_JOB_ID'))
            write_json(path,row)
            rows.append(row)
            if len(rows)%16==0:print(group,len(rows),'/ 192',flush=True)
        assert len(rows)==192 and {r['clip'] for r in rows}==set(references)
        report(dst,group,rows)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('group',choices=ARMS)
    torch.set_num_threads(2)
    run(p.parse_args().group)
