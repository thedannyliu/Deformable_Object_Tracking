"""Fresh asset reference preparation; initial queries never use later poses."""
import argparse,os,subprocess,sys,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np,zarr
from event_diagnostics import ROOT,read_json,write_json,sha
from public_gt_data import select_spread
from public_gt_ray_visibility import material_equivalence,exact_visibility
from prepare_vr_ray_v2 import prepare as prepare_reference
from prepare_material_cue_controls import prepare as prepare_conditions


def first_queries(source,group,path):
    if path.exists():return
    sel=read_json(source/'selection.json');name=sel['samples'][group][0];z=zarr.open(source/'extracted/vr_folding_dataset.zarr'/group.split('_')[1],mode='r');mesh=z['samples'][name]['mesh'];v=mesh['cloth_verts'][:];f=mesh['cloth_faces_tri'][:];canonical=mesh['cloth_nocs_verts'][:]
    classes,_=material_equivalence(canonical,v[None]);center=(v.min(0)+v.max(0))/2;scale=max(np.ptp(v[:,[0,2]],axis=0))*1.5;k=np.array([[220/scale,0,128],[0,220/scale,128],[0,0,1.]])
    vc=np.c_[v[:,0]-center[0],v[:,2]-center[2],1-(v[:,1]-center[1])];project=vc@k.T;uv=project[:,:2]/project[:,2:];visible=[];known=[]
    for start in range(0,len(v),128):
        ids=np.arange(start,min(start+128,len(v)));a,b,_=exact_visibility(vc,f,k,ids,[256,256],material_classes=classes);visible.extend(a);known.extend(b)
    ids=select_spread(uv,np.array(visible)&np.array(known));assert len(ids)==8
    write_json(path,[dict(point_id=str(j),frame_id=0,x=float(uv[j,0]),y=float(uv[j,1]),scope='FIRST-FRAME-only canonical+position equivalence/visibility and spread; frozen before full reference validation') for j in ids])


def run(source,out,per_type=6):
    source=source.resolve();out=out.resolve();out.mkdir(parents=True,exist_ok=True)
    while not (source/'download.json').exists():time.sleep(5)
    selection=read_json(source/'selection.json');rows=[]
    def one(group):
        q=out/'initial_queries'/f'{group}.json';q.parent.mkdir(parents=True,exist_ok=True);reference=ROOT/'data/material_cue_controls_v1/fresh_reference'/group
        try:
            first_queries(source,group,q);prepare_reference(source,group,reference,q)
            return dict(group=group,category=group.split('_')[1],status='reference_valid',reference=str(reference.relative_to(ROOT)),frozen_queries_sha256=sha(q))
        except Exception as e:
            return dict(group=group,category=group.split('_')[1],status='reference_excluded',reason=type(e).__name__+': '+str(e),frozen_queries_sha256=sha(q) if q.exists() else None)
    with ThreadPoolExecutor(2) as pool:
        for row in pool.map(one,selection['groups']):rows.append(row);write_json(out/'reference_quality.json',dict(rows=rows,selection_sha256=sha(source/'selection.json')));print(row['group'],row['status'],flush=True)
    selected=[];counts={}
    for row in rows:
        if row['status']=='reference_valid' and counts.get(row['category'],0)<per_type:
            selected.append(row);counts[row['category']]=counts.get(row['category'],0)+1
    write_json(out/'fresh_source_plan.json',dict(clips=selected,category_counts=counts,scope='first6reference-valid sources per predeclaredcategory from16candidateassets; no model scores inspected; exclusions retained',candidate_selection_sha256=sha(source/'selection.json')))
    def controls(row):
        paths=prepare_conditions(ROOT/row['reference'],ROOT/'data/material_cue_controls_v1/fresh',64,0)
        return dict(group=row['group'],paths=[str(p.relative_to(ROOT)) for p in paths])
    prepared=[]
    with ThreadPoolExecutor(2) as pool:
        for row in pool.map(controls,selected):prepared.append(row);write_json(out/'fresh_conditions_ready.json',dict(prepared=prepared));print('CUE CONDITIONS READY',row['group'],flush=True)
    write_json(out/'fresh_preparation_complete.json',dict(status='completed',assets=len(selected),category_counts=counts,exclusions=sum(r['status']=='reference_excluded' for r in rows)))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--per-type',type=int,default=6);a=p.parse_args();run(a.source,a.output,a.per_type)
