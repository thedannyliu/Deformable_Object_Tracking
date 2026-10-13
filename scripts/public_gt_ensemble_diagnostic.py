"""Privileged four-candidate coverage ceiling, not a learned verifier or method."""
import argparse
from pathlib import Path
import numpy as np
from event_diagnostics import ROOT,read_json,write_json,sha
from evaluate_public_gt import bootstrap

MODELS=['tapnextpp','trackon2','cotracker3_online','alltracker']

def coverage(gt,visible,known,predictions,pred_visible,wh):
    gt=np.asarray(gt);scale=np.array([256/wh[0],256/wh[1]]);errors=np.linalg.norm((np.asarray(predictions)-gt[None])*scale,axis=-1);errors[~np.isfinite(errors)]=np.inf
    valid=visible&known&np.isfinite(gt).all(-1);valid[0]=False
    motion=np.linalg.norm((gt-gt[0])*scale,axis=-1);moving=valid&(motion>=16)
    any_correct=(errors<4).any(0);any_correct_visible=((errors<4)&pred_visible).any(0)
    per_model=[float((e<4)[valid].mean()) if valid.any() else None for e in errors]
    return dict(valid_count=int(valid.sum()),oracle_candidate_pck4=float(any_correct[valid].mean()) if valid.any() else None,oracle_candidate_correct_visible4=float(any_correct_visible[valid].mean()) if valid.any() else None,best_single_model_pck4=max(x for x in per_model if x is not None) if valid.any() else None,all_candidates_fail_count=int((~any_correct&valid).sum()),moving_count=int(moving.sum()),moving_oracle_candidate_pck4=float(any_correct[moving].mean()) if moving.any() else None,per_model_pck4=dict(zip(MODELS,per_model)))

def report(campaign_path,output):
    camp=read_json(campaign_path);plan=read_json(camp['plan']);rows=[]
    jobs={(j['clip'],j['model']):j for j in camp['jobs'] if j['status'] in ['completed','cached']}
    for s in plan['clips']:
        if s['split']!='heldout':continue
        clip=ROOT/s['path'];name=clip.name
        if not all((name,m) in jobs for m in MODELS):continue
        meta=read_json(clip/'metadata.json');gt=np.load(clip/'gt.npz');preds=[];vis=[];hashes={}
        for m in MODELS:
            p=ROOT/jobs[name,m]['output']/'predictions.npz';z=np.load(p);assert list(z['point_ids'])==list(gt['point_ids']);preds.append(z['tracks']);vis.append(z['visible']);hashes[m]=sha(p)
        c=coverage(gt['tracks'],gt['visible'],gt['visibility_labeled'],preds,np.array(vis),meta['working_wh']);rows.append(dict(dataset=meta['dataset'],source_group=meta['source_group'],clip=name,coverage=c,prediction_hashes=hashes))
    summaries=[]
    for dataset in sorted({x['dataset'] for x in rows}):
        r=[x for x in rows if x['dataset']==dataset];summaries.append(dict(dataset=dataset,oracle_candidate_pck4=bootstrap([x['coverage']['oracle_candidate_pck4'] for x in r]),oracle_minus_best_single_per_group=bootstrap([x['coverage']['oracle_candidate_pck4']-x['coverage']['best_single_model_pck4'] for x in r]),moving_oracle_pck4=bootstrap([x['coverage']['moving_oracle_candidate_pck4'] for x in r if x['coverage']['moving_oracle_candidate_pck4'] is not None])))
    output.mkdir(parents=True,exist_ok=True);write_json(output/'ensemble_candidate_ceiling.json',dict(scope='GT-privileged per-frame per-point candidate union from four trackers; not official learned verifier, temporal trajectory or deployable ensemble; same GT assumptions as source adapters',models=MODELS,rows=rows,summary=summaries));print('ENSEMBLE CEILING',len(rows),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--campaign',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();report(a.campaign,a.output)
