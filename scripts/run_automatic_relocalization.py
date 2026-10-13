"""Online single-query recovery ablations, RGB/original query only, no GT."""
import argparse,os,sys,time,subprocess
from pathlib import Path
import numpy as np,torch
from event_diagnostics import ROOT,read_json,write_json,sha
from query_timeline import restore_timeline
from material_relocalizer import MaterialRelocalizer,distance


def run(a):
    if a.output.exists():raise ValueError('Preserve earlier runs')
    a.output.mkdir(parents=True)
    rgb=np.load(a.clip/'rgb.npy',mmap_mode='r');queries=read_json(a.queries);q=next(q for q in queries if q['point_id']==a.point);start=q['frame_id'];T,H,W=rgb.shape[:3]
    fm=read_json(a.features/'run.json');assert fm['start']==start and fm['rgb_sha256']==sha(a.clip/'rgb.npy') and fm['query_sha256']==sha(a.queries)
    features=np.load(a.features/'features.npy',mmap_mode='r')
    sys.path.insert(0,str(ROOT/'external/tapnet'))
    from tapnet.tapnextpp.votsp2026.model import TAPNextPP
    torch.set_num_threads(4);torch.manual_seed(0);np.random.seed(0);torch.cuda.reset_peak_memory_stats();tic=time.perf_counter();ck=ROOT/'checkpoints/tapnextpp_ckpt.pt';model=TAPNextPP.from_checkpoint(ck,device='cuda')
    xy=np.array([q['x'],q['y']]);matcher=MaterialRelocalizer(features[0],rgb[start],xy,np.array([W,H]),a.variant,start)
    state=None;tracks=[];visible=[];logs=[];resets=[];bad=0;last_reset=start;captured={}
    def hook(m,i,o):captured['score']=float(o[2][0,0,0,0].sigmoid().float().cpu())
    handle=model._model.register_forward_hook(hook);scores=[]
    for t in range(start,T):
        frame=np.asarray(rgb[t])[...,::-1]
        point,v,state=model.track_frame(frame,query_points_xy=xy[None].astype(np.float32) if t==start else None,state=state)
        point=point[0];v=bool(v[0]);f=features[t-start];accepted=False;candidates=[];reset=False
        if a.variant!='no_reset':
            proposal,accepted,candidates=matcher.propose(f,rgb[t])
            disagreement=accepted and distance(point,proposal,np.array([W,H]))>8
            bad=bad+1 if (not v or disagreement) else 0
            if bad>=3 and t-last_reset>=8 and accepted:
                # Only predicted proposal enters query. No annotation file is opened.
                point,vv,state=model.track_frame(frame,query_points_xy=proposal[None].astype(np.float32),state=None)
                point=point[0];v=bool(vv[0]);last_reset=t;bad=0;reset=True;resets.append(t)
            matcher.maybe_update(f,rgb[t],point,t,v,proposal,accepted)
        tracks.append(point);visible.append(v);scores.append(captured['score']);logs.append(dict(frame_id=t,accepted=accepted,reset=reset,candidates=candidates,memory_frames=[m['t'] for m in matcher.memory]))
        if (t-start)%50==0:print(a.variant,t,T,'resets',len(resets),'memory',len(matcher.memory),flush=True)
    handle.remove();torch.cuda.synchronize()
    np.savez_compressed(a.output/'predictions.npz',tracks=restore_timeline(np.array(tracks,np.float32)[:,None],start,T),visible=restore_timeline(np.array(visible,bool)[:,None],start,T,False),visibility_score=restore_timeline(np.array(scores,np.float32)[:,None],start,T),queries=np.array([[start,q['x'],q['y']]],np.float32),point_ids=np.array([q['point_id']]))
    write_json(a.output/'proposals.json',logs)
    write_json(a.output/'run.json',dict(variant=a.variant,checkpoint_sha256=sha(ck),feature_provenance=fm,query=q,query_sha256=sha(a.queries),adapter_sha256=sha(__file__),matcher_sha256=sha(ROOT/'scripts/material_relocalizer.py'),gpu=torch.cuda.get_device_name(),job_id=os.environ.get('SLURM_JOB_ID'),wall_seconds=time.perf_counter()-tic,reset_frames=resets,memory_admission_frames=matcher.admissions,temporal_access='causal frame-by-frame; no future RGB in matcher decisions',scope='single original-query TAPNext++ recovery ablation; no event GT or event time read',precision='TAPNext++ FP16 autocast; matcher FP32 on FP16 cached DINO',seed=0))
    print('DONE',a.variant,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('clip','queries','features','output'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--point',default='p1');p.add_argument('--variant',choices=['no_reset','fixed','history','support'],required=True);run(p.parse_args())
