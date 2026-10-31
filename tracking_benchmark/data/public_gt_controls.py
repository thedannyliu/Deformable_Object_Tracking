"""Prespecified controls: perturb ORIGINAL identity; label future-GT restarts oracle."""
import argparse,shutil
from pathlib import Path
import numpy as np
from tracking_benchmark.core.event_diagnostics import read_json,write_json,sha


def events(visible,known,min_hidden=3,min_visible=5):
    visible=np.asarray(visible,bool);known=np.asarray(known,bool);out=[];hidden=0
    for t in range(len(visible)):
        if not known[t]:hidden=0;continue
        if not visible[t]:hidden+=1;continue
        if hidden>=min_hidden and t+min_visible<=len(visible) and np.all(known[t:t+min_visible]&visible[t:t+min_visible]):out.append(t)
        hidden=0
    return out

def build(source,output,kind):
    if output.exists():raise ValueError('Immutable control')
    output.mkdir(parents=True);meta=read_json(source/'metadata.json');qs=read_json(source/'queries.json');gt=np.load(source/'gt.npz');rgb=np.load(source/'rgb.npy',mmap_mode='r');W,H=meta['working_wh'];anchor=0
    if kind=='oracle':
        candidates=[]
        for j,q in enumerate(qs):
            for t in events(gt['visible'][:,j],gt['visibility_labeled'][:,j]):
                if t>=16 and t+15<len(rgb):candidates.append((t,j,'reappearance'))
        if candidates:t,j,event_kind=min(candidates)
        else:
            # GT-only motion control, never claim first reappearance.
            candidates=[]
            for j,q in enumerate(qs):
                motion=np.linalg.norm((gt['tracks'][:,j]-gt['tracks'][0,j])*[256/W,256/H],axis=-1)
                for t in range(32,len(rgb)-15):
                    if motion[t]>=16 and np.all(gt['visible'][t:t+5,j]&gt['visibility_labeled'][t:t+5,j]):candidates.append((t,j,'motion_control'));break
            if not candidates:write_json(output/'skipped.json',dict(reason='No eligible GT-defined reappearance or moving control'));return None
            t,j,event_kind=min(candidates)
        anchor=t
        # Preserve all original identities and query budget. Reset is only valid when all original queries visible.
        eligible=gt['visible'][t]&gt['visibility_labeled'][t]
        if not eligible.all():
            # Matched single-query oracle/base conditions must be separate, not silently compare to multiquery baseline.
            selected=[j]
        else:selected=list(range(len(qs)))
        qs=[dict(qs[j],frame_id=t,x=float(gt['tracks'][t,j,0]),y=float(gt['tracks'][t,j,1])) for j in selected]
        np.savez_compressed(output/'gt.npz',**{k:gt[k][:,selected] if gt[k].ndim>=2 else gt[k][selected] for k in gt.files})
        meta.update(control_kind='privileged future-GT fresh restart',oracle_anchor=t,event_kind=event_kind,matched_point_ids=[q['point_id'] for q in qs],comparison_scope='matched score frames; joint query budget must match via singlepoint baseline replay if selected subset')
    else:
        for q in qs:
            dx=8*W/256;q['x']+=dx if q['x']+dx<W else -dx
        shutil.copy2(source/'gt.npz',output/'gt.npz');meta.update(control_kind='query x-offset8 normalized pixels; ORIGINAL GT identity retained')
    # Symlink immutable RGB rather than duplicate it. Original absolute timeline retained.
    (output/'rgb.npy').symlink_to((source/'rgb.npy').resolve());meta.update(clip_id=output.name,parent_clip=str(source),original_query_sha256=sha(source/'queries.json'))
    for q in qs:q['clip_id']=output.name
    write_json(output/'metadata.json',meta);write_json(output/'queries.json',qs);write_json(output/'control.json',dict(kind=kind,anchor=anchor,source=str(source),query_sha256=sha(output/'queries.json'),gt_sha256=sha(output/'gt.npz')))
    return output

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--kind',choices=['perturb','oracle'],required=True);a=p.parse_args();build(a.source,a.output,a.kind)
