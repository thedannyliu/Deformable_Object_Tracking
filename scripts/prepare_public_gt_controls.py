"""Build exact/offset and GT-restart pairs from frozen source selection, no outcomes."""
import argparse,time
from pathlib import Path
import numpy as np
from event_diagnostics import ROOT,read_json,write_json
from public_gt_controls import build


def prepare(plan,output):
    source=read_json(plan);clips=[];statuses=[]
    for spec in source['clips']:
        if spec['split']!='heldout':continue
        path=ROOT/spec['path'];meta=read_json(path/'metadata.json');suffix=path.name
        pert=ROOT/'data/public_gt_controls_v1'/('perturb_'+suffix)
        if not (pert/'metadata.json').exists():build(path,pert,'perturb')
        clips.append(dict(spec,path=str(pert.relative_to(ROOT))))
        oracle=ROOT/'data/public_gt_controls_v1'/('oracle_'+suffix)
        if not (oracle/'metadata.json').exists() and not (oracle/'skipped.json').exists():build(path,oracle,'oracle')
        if (oracle/'skipped.json').exists():statuses.append(dict(clip=suffix,oracle='no eligible GT event/motion control'));continue
        om=read_json(oracle/'metadata.json');selected=read_json(oracle/'queries.json');original=read_json(path/'queries.json');ids=[q['point_id'] for q in selected]
        if len(ids)!=len(original):
            matched=ROOT/'data/public_gt_controls_v1'/('matched_'+suffix);matched.mkdir(parents=True,exist_ok=True)
            if not (matched/'metadata.json').exists():
                gt=np.load(path/'gt.npz');indices=[original.index(next(q for q in original if q['point_id']==p)) for p in ids]
                np.savez_compressed(matched/'gt.npz',**{k:gt[k][:,indices] if gt[k].ndim>=2 else gt[k][indices] for k in gt.files});(matched/'rgb.npy').symlink_to((path/'rgb.npy').resolve());qs=[dict(q,clip_id=matched.name) for q in original if q['point_id'] in ids];write_json(matched/'queries.json',qs);write_json(matched/'metadata.json',dict(meta,clip_id=matched.name,control_kind='matched original-query subset for privileged oracle pair',matched_point_ids=ids,parent_clip=str(path)))
            clips.append(dict(spec,path=str(matched.relative_to(ROOT))))
        else:matched=path
        clips.append(dict(spec,path=str(oracle.relative_to(ROOT))))
        statuses.append(dict(clip=suffix,oracle_anchor=om['oracle_anchor'],event_kind=om['event_kind'],matched_baseline=str(matched.relative_to(ROOT)),oracle=str(oracle.relative_to(ROOT)),point_ids=ids))
    write_json(output,dict(protocol=source['protocol'],models=['tapnextpp','cotracker3_online'],clips=clips,scope='exact vs offset8; future GT restart and matched original-query sets; subset selections GT-only, oracle diagnostic',oracle_pairs=statuses))
    print('CONTROLS',len(clips)*2,'runs',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--plan',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();prepare(a.plan,a.output)
