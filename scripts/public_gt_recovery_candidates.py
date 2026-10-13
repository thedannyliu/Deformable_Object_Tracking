"""GT-privileged candidate availability after reappearance, never inference input."""
import argparse
from pathlib import Path
import numpy as np
from event_diagnostics import ROOT, read_json, write_json, sha
from public_gt_controls import events
from evaluate_public_gt import bootstrap


def diagnostic(campaign_path,output,models):
    c=read_json(campaign_path);p=read_json(c['plan']);jobs={(j['clip'],j['model']):j for j in c['jobs'] if j['status'] in ('completed','cached')};rows=[]
    for s in p['clips']:
        if s['split']!='heldout':continue
        clip=ROOT/s['path'];gt=np.load(clip/'gt.npz');m=read_json(clip/'metadata.json');W,H=m['working_wh'];pred=[];vis=[];hashes={}
        for name in models:
            j=jobs.get((clip.name,name))
            if j is None:break
            path=ROOT/j.get('output',str(campaign_path.parent/clip.name/name))/'predictions.npz';z=np.load(path)
            assert list(z['point_ids'])==list(gt['point_ids']) and np.all(z['queries'][:,0]==0)
            pred.append(z['tracks']);vis.append(z['visible']);hashes[name]=sha(path)
        if len(pred)!=len(models):continue
        err=np.linalg.norm((np.array(pred)-gt['tracks'][None])*[256/W,256/H],axis=-1);err[~np.isfinite(err)]=np.inf
        correct=err<4;available=correct.any(0);available_visible=(correct&np.array(vis)).any(0)
        records=[]
        for point in range(gt['tracks'].shape[1]):
            for anchor in events(gt['visible'][:,point],gt['visibility_labeled'][:,point]):
                record=dict(point_id=str(gt['point_ids'][point]),anchor=anchor)
                for horizon in [5,15,30]:
                    end=anchor+horizon
                    if end>len(gt['tracks']):continue
                    valid=(gt['visible']&gt['visibility_labeled']&gt['position_labeled'])[anchor:end,point]
                    record[str(horizon)]=dict(visible_count=int(valid.sum()),candidate_union_pck4=float(available[anchor:end,point][valid].mean()) if valid.any() else None,candidate_union_correct_visible4=float(available_visible[anchor:end,point][valid].mean()) if valid.any() else None,all_candidates_fail_count=int((~available[anchor:end,point]&valid).sum()))
                records.append(record)
        rows.append(dict(dataset=m['dataset'],source_group=m['source_group'],events=records,prediction_hashes=hashes,gt_sha256=sha(clip/'gt.npz'),metadata_sha256=sha(clip/'metadata.json')))
    summary=[]
    for dataset in sorted({r['dataset'] for r in rows}):
        for horizon in ['5','15','30']:
            sources=[]
            for r in rows:
                if r['dataset']!=dataset:continue
                values=[e[horizon]['candidate_union_pck4'] for e in r['events'] if horizon in e and e[horizon]['candidate_union_pck4'] is not None]
                if values:sources.append(float(np.mean(values)))
            if sources:summary.append(dict(dataset=dataset,horizon_exported_frames=int(horizon),candidate_union_pck4=bootstrap(sources)))
    output.mkdir(parents=True,exist_ok=True);write_json(output/'recovery_candidate_ceiling.json',dict(scope='GT-only per-frame four-candidate union after GT-defined reappearance. Per-event mean within source, source macro bootstrap. Different candidates may win each frame; this is not a coherent deployable trajectory or learned-verifier result. Events can overlap, so sample counts are descriptive only.',models=models,rows=rows,summary=summary,adapter_sha256=sha(__file__),source_campaign_sha256=sha(campaign_path),source_plan_sha256=sha(c['plan'])))
    print('RECOVERY CANDIDATE CEILING',len(rows),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--campaign',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--models',nargs='+',default=['tapnextpp','trackon2','cotracker3_online','alltracker'])
    a=p.parse_args();diagnostic(a.campaign,a.output,a.models)
