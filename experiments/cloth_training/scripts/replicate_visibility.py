"""Freeze an unused cohort before inference and replicate the preselected visibility contrast."""
from cloth_paths import CLOTH_BENCHMARK, CLOTH_STORAGE
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import numpy as np

PROJECT=Path(__file__).resolve().parents[1]
AUDIT=CLOTH_BENCHMARK
TEAM=CLOTH_STORAGE
DATA=TEAM/'data/VR_Folding_train'
RESULT=TEAM/'results/vr_adaptation_496/unused_garments'
CKPT=TEAM/'results/wan_vr_occlusion_trial/weighted/step_26096.pt'
ARCHIVE=AUDIT/'results/vr_fair100_20261028'


def read(path):return json.loads(path.read_text())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def plan():
    train=read(DATA/'manifest/train.json')
    quality=[read(p) for p in sorted((DATA/'quality').glob('*.json'))]
    valid=[r for r in quality if r['status']=='reference_valid']
    prior=[read(p) for p in (ARCHIVE/'queue/alltracker').glob('*.json')]
    historical=set(read(ARCHIVE/'candidate_plan.json')['excluded_asset_ids'])
    trained=set(train['assets'])
    excluded=trained|historical|{r['source_group'].split('_')[0] for r in prior}
    meshes={r['canonical_mesh_sha256'] for r in valid if r['asset'] in trained}
    meshes.update(read(AUDIT/r['path']/'metadata.json')['canonical_mesh_sha256'] for r in prior)
    candidates=[r for r in valid if r['asset'] not in excluded and r['canonical_mesh_sha256'] not in meshes]
    assert len({r['canonical_mesh_sha256'] for r in candidates})==len(candidates)
    items=[]
    for cat in ('Skirt','Top','Trousers','Tshirt'):
        eligible=sorted((r for r in candidates if r['category']==cat),key=lambda r:hashlib.sha256(('reserve-confirmation-v1:'+r['asset']).encode()).hexdigest())
        assert len(eligible)>=6
        for r in eligible[:6]:
            for path in sorted(r['paths']):
                folder=AUDIT/path
                m=read(folder/'metadata.json')
                assert m['frames']==32 and m['canonical_mesh_sha256']==r['canonical_mesh_sha256']
                items.append(dict(category=cat,source_group=r['group'],condition=m['condition'],path=path,
                                  frames=32,clip=folder.name,asset=r['asset'],mesh=r['canonical_mesh_sha256'],
                                  **{key+'_sha256':sha(folder/file) for key,file in [('gt','gt.npz'),('rgb','rgb.npy'),('query','queries.json'),('metadata','metadata.json')]}))
    assert len(items)==48 and len({i['asset'] for i in items})==24 and len({i['mesh'] for i in items})==24
    output=dict(checkpoint_sha256=sha(CKPT),temporal=[.60,.95],static=.85,
                primary='Equal garment mean of paired AJ difference, temporal minus static 0.85; average two appearances before resampling',
                interval='2000 within-category bootstrap replicates, seed 0; four categories, six garments each',
                sensitivity='Report every category and both appearances; one fixed checkpoint; no tuning',
                data='Prepared 32-export reserve motion per unused garment. Source split is the garment-training inventory; IDs and mesh hashes disjoint from models and threshold fitting.',
                items=items)
    RESULT.mkdir(parents=True,exist_ok=True)
    path=RESULT/'frozen_plan.json'
    if path.exists():assert read(path)==output
    else:
        with path.open('x') as f:json.dump(output,f,indent=2)
    print('Frozen plan',sha(path),len(items),'clips',flush=True)


def measure(challenger=False):
    import torch
    from vr_wan_alltracker import inputs,predict,SlidingTracker
    from vr_visibility_hysteresis import visibility
    from tracking_benchmark.evaluation.vr_official_metrics import score
    from audit_temporal_control import trailing_mean, reappearance
    p=RESULT/'frozen_plan.json'
    design=read(p)
    comparison=read(RESULT.parent/'temporal_control/summary.json') if challenger else None
    reference={r['clip']:r for r in csv.DictReader((RESULT/'paired.csv').open())} if challenger else None
    assert sha(CKPT)==design['checkpoint_sha256']
    torch.set_num_threads(2);torch.manual_seed(12)
    model=SlidingTracker('lora',16)
    state=torch.load(CKPT,weights_only=True,map_location='cpu')
    assert state['trial']=='weighted' and state['step']==26096
    assert {n for n,v in model.named_parameters() if v.requires_grad}==state['params'].keys()
    model.load_state_dict(state['params'],strict=False);del state
    model.cuda().eval()
    rows=[]
    for item in design['items']:
        video,q,ids=inputs(item)
        pred=predict(model,video,q)
        folder=AUDIT/item['path']
        assert sha(folder/'gt.npz')==item['gt_sha256']
        with np.load(folder/'gt.npz') as gt:
            np.testing.assert_array_equal(ids,gt['point_ids'])
            def evaluate(pair):
                mask=visibility(pred['visibility_score'],*pair)
                return 100*score(gt,dict(tracks=pred['tracks'],visible=mask),q,(256,256))['average_jaccard']
            ref=evaluate([design['static']]*2); temporal=evaluate(design['temporal'])
            if challenger:
                assert abs(ref-float(reference[item['clip']]['before']))<1e-6 and abs(temporal-float(reference[item['clip']]['after']))<1e-6
                smooth=trailing_mean(pred['visibility_score'])>=comparison['selected_cutoff']
                ref=100*score(gt,dict(tracks=pred['tracks'],visible=smooth),q,(256,256))['average_jaccard']
                event=reappearance(gt)&gt['position_labeled'].astype(bool)
                close=((pred['tracks'][event].astype(float)-gt['tracks'][event].astype(float))**2).sum(-1)<16
                mask=visibility(pred['visibility_score'],*design['temporal'])
                events=dict(eligible=int(event.sum()),smooth_localized=int((smooth[event]&close).sum()),temporal_localized=int((mask[event]&close).sum()))
            else:events={}
        rows.append(dict(clip=item['clip'],category=item['category'],source_group=item['source_group'],condition=item['condition'],before=ref,after=temporal,**events))
    stem='challenger' if challenger else 'paired'
    with (RESULT/(stem+'.tmp')).open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    (RESULT/(stem+'.tmp')).replace(RESULT/(stem+'.csv'))
    result={}
    categories=sorted({r['category'] for r in rows})
    index=(6*np.arange(4)[None,:,None]+np.random.default_rng(0).integers(6,size=(2000,4,6))).reshape(2000,24)
    for c in ('both','uniform','texture'):
        byrow=sorted({(r['category'],r['source_group']) for r in rows})
        d=[];before=[];after=[]
        for cat,g in byrow:
            matched=[r for r in rows if r['source_group']==g and c in ('both',r['condition'])]
            assert len(matched)==(2 if c=='both' else 1)
            before.append(np.mean([r['before'] for r in matched]));after.append(np.mean([r['after'] for r in matched]))
        d=np.array(after)-before
        result[c]=dict(static=float(np.mean(before)),temporal=float(np.mean(after)),difference=float(d.mean()),
                       paired_interval=np.quantile(d[index].mean(1),[.025,.975]).tolist(),
                       categories={cat:float(d[6*i:6*i+6].mean()) for i,cat in enumerate(categories)},positive_garments=int((d>0).sum()))
        if challenger:
            result[c]['trailing_mean']=result[c].pop('static')
            grouped=[[r for r in rows if r['source_group']==g and c in ('both',r['condition'])] for _,g in byrow]
            denom=np.array([sum(r['eligible'] for r in g) for g in grouped])
            keep=denom>0
            deltas=np.array([sum(r['temporal_localized']-r['smooth_localized'] for r in g) for g in grouped])
            result[c]['eligible_garments']=int(keep.sum())
            result[c]['eligible_observations']=int(denom.sum())
            result[c]['localized_difference_pp']=float(100*(deltas[keep]/denom[keep]).mean()) if keep.any() else None
    output='challenger_summary' if challenger else 'summary'
    out=RESULT/(output+'.tmp');out.write_text(json.dumps(dict(plan_sha256=sha(p),scores=result),indent=2));out.replace(RESULT/(output+'.json'))
    print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['plan','measure','challenger']);a=p.parse_args()
    if a.stage=='plan':plan()
    else:measure(challenger=a.stage=='challenger')
