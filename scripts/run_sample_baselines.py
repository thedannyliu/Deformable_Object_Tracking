"""Common-query RGB/3D baselines on official sensor RGB-D samples.

These samples support shape agreement, not independent trajectory accuracy.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import cv2
import numpy as np
from scipy.spatial import cKDTree
from geometry_bridge import project, resize_matrix
from lift_cached_tracks import lift_sequence,sha
ROOT=Path(__file__).resolve().parents[1]


def run(script,*args):
    subprocess.run([sys.executable,str(ROOT/'scripts'/script),*map(str,args)],check=True,cwd=ROOT)


def restore_sample_arrays(kind,clip,stride):
    """Restore pruned sensor caches without changing saved scientific outputs."""
    names=('rgb.npy','sensor_depth.npy','sensor_mask.npy')
    missing=[name for name in names if not (clip/name).exists()]
    if not missing:return
    meta=json.loads((clip/'metadata.json').read_text())
    frames=list(range(0,300,stride))
    if meta['source_frame_ids']!=frames or meta['frames']!=len(frames):
        raise ValueError('Sensor cache source-frame mapping does not match stride')
    chunk={'fabric':14,'cloth':0}[kind]
    base=ROOT/'data/trackdeform_samples/input_data'/kind/f'chunk_{chunk}'
    source=base/'rgbd.npz'
    if sha(source)!=meta['source_sha256']:
        raise ValueError('Sensor cache source SHA256 does not match metadata')
    with np.load(source) as raw:
        for name in missing:
            if name=='rgb.npy':array=raw['color'][:300:stride,...,::-1].copy()
            elif name=='sensor_depth.npy':array=raw['depth'][:300:stride].astype(np.float32)*.001
            else:
                maskpath,key=('fg_mask.npz','fg_mask') if kind=='fabric' else ('fg_masks/masks.npz','masks')
                with np.load(base/maskpath) as masks:array=masks[key][:300:stride]
            if list(array.shape[:3])!=[meta['frames'],*meta['working_wh'][::-1]]:
                raise ValueError(f'Sensor cache shape does not match metadata: {name}')
            # Publish a complete file only; never overwrite an existing cache.
            with tempfile.NamedTemporaryFile(dir=clip,prefix=f'.{name}.',suffix='.tmp') as tmp:
                np.save(tmp,array);tmp.flush();os.fsync(tmp.fileno())
                try:os.link(tmp.name,clip/name)
                except FileExistsError:pass
            del array


def prepare(kind,out,stride):
    clip=out/'clip';clip.mkdir(parents=True,exist_ok=True)
    if (clip/'geometry.npz').exists():
        restore_sample_arrays(kind,clip,stride)
        return clip
    chunk={'fabric':14,'cloth':0}[kind];base=ROOT/'data/trackdeform_samples/input_data'/kind
    raw=np.load(base/f'chunk_{chunk}/rgbd.npz');color=raw['color'][:300:stride];depth=raw['depth'][:300:stride].astype(np.float32)*.001
    maskpath,key=('fg_mask.npz','fg_mask') if kind=='fabric' else ('fg_masks/masks.npz','masks')
    masks=np.load(base/f'chunk_{chunk}'/maskpath)[key][:300:stride]
    original=ROOT/f'results/3d_audit/trackdeform/{kind}/official_{30/stride:g}fps_rep0/clip_00/3d_keypoints.npz'
    pred=np.load(original);initial=pred['full'][0];nodes=np.flatnonzero(np.isfinite(initial).all(-1))
    k=np.load(base/'calibration/transform_ee_cam_world.npz')['K'];e=np.eye(4)
    uv,_=project((initial[nodes]*.001)[None],k[None],e[None]);H,W=color.shape[1:3];T=len(color)
    a=resize_matrix([W,H],[512,288]);small=np.stack([cv2.resize(d,(512,288)) for d in depth])
    meta=dict(clip_id='trackdeform_'+kind,protocol_id='trackdeform-sensor-common-nodes-v1',source_sha256=sha(base/f'chunk_{chunk}/rgbd.npz'),working_wh=[W,H],frames=T,fps=30/stride,source_frame_ids=list(range(0,300,stride)))
    queries=[dict(clip_id=meta['clip_id'],protocol_id=meta['protocol_id'],source_sha256=meta['source_sha256'],point_id=str(j),frame_id=0,x=float(p[0]),y=float(p[1])) for j,p in zip(nodes,uv[0])]
    np.save(clip/'rgb.npy',color[...,::-1].copy());np.save(clip/'sensor_depth.npy',depth);np.save(clip/'sensor_mask.npy',masks)
    np.savez_compressed(clip/'graph.npz',nodes=nodes,initial_mm=initial,edges=pred['edge_connections'],official_mm=pred['full'])
    (clip/'metadata.json').write_text(json.dumps(meta,indent=2));(clip/'queries.json').write_text(json.dumps(queries,indent=2))
    np.savez_compressed(clip/'geometry.npz',depths=small,intrinsics=np.repeat((a@k)[None],T,axis=0),extrinsics=np.repeat(e[None],T,axis=0),native_K=k)
    return clip


def evaluate(kind,out,clip):
    geom=np.load(clip/'geometry.npz');graph=np.load(clip/'graph.npz');meta=json.loads((clip/'metadata.json').read_text())
    depths=np.load(clip/'sensor_depth.npy',mmap_mode='r');masks=np.load(clip/'sensor_mask.npy',mmap_mode='r');k=geom['native_K']
    methods={'trackdeform_official':graph['official_mm']*.001}
    for model in ['alltracker','cotracker3_online']:
        pred=np.load(out/model/'predictions.npz');xyz,z,valid,span,_=lift_sequence(pred['tracks'],geom['depths'],geom['intrinsics'],geom['extrinsics'],meta['working_wh'])
        full=np.full_like(methods['trackdeform_official'],np.nan);full[:,graph['nodes']]=xyz
        methods[model+'_lifted']=full
        np.savez_compressed(out/f'{model}_lifted.npz',coords_world=xyz,depth_valid=valid,tracks=pred['tracks'])
        native_k=np.repeat(k[None],len(depths),axis=0)
        native_xyz,_,native_valid,_,_=lift_sequence(pred['tracks'],depths,native_k,geom['extrinsics'],meta['working_wh'])
        native_full=np.full_like(full,np.nan);native_full[:,graph['nodes']]=native_xyz
        methods[model+'_native_depth_lifted']=native_full
        np.savez_compressed(out/f'{model}_native_depth_lifted.npz',coords_world=native_xyz,depth_valid=native_valid,tracks=pred['tracks'])
    pred=np.load(out/'tapip3d/predictions.npz');full=np.full_like(methods['trackdeform_official'],np.nan);full[:,graph['nodes']]=pred['coords_world'];methods['tapip3d']=full
    edges=graph['edges'];lengths=np.linalg.norm((graph['initial_mm'][edges[:,0]]-graph['initial_mm'][edges[:,1]])*.001,axis=-1)
    records={name:[] for name in methods};rng=np.random.default_rng(0)
    for t in range(1,len(depths)):
        rows,cols=np.where((masks[t]>0)&(depths[t]>0))
        if len(rows)>5000:
            select=rng.choice(len(rows),5000,replace=False);rows,cols=rows[select],cols[select]
        cloud=np.linalg.solve(k,np.stack([cols,rows,np.ones(len(rows))])).T*depths[t,rows,cols,None]
        tree=cKDTree(cloud)
        for name,xyz in methods.items():
            kp=xyz[t];finite=np.isfinite(kp).all(-1);edgegood=finite[edges].all(-1)&np.isfinite(lengths)
            distance=tree.query(kp[graph['nodes']][finite[graph['nodes']]])[0]*1000
            edgeerr=(np.linalg.norm(kp[edges[:,0]]-kp[edges[:,1]],axis=-1)-lengths)*1000
            records[name].append(dict(frame=t,finite_fraction=float(finite[graph['nodes']].mean()),
              edge_fraction=float(edgegood.mean()),edge_rmse_mm=float(np.sqrt(np.mean(edgeerr[edgegood]**2))) if edgegood.any() else None,
              point_to_surface_mm=float(distance.mean()) if len(distance) else None))
    summary={name:{key:float(np.mean([r[key] for r in rows if r[key] is not None])) for key in ['finite_fraction','edge_fraction','edge_rmse_mm','point_to_surface_mm']} for name,rows in records.items()}
    report=dict(object=kind,input_fps=meta['fps'],metrics=summary,interpretation='Common first-frame nodes and same sensor depth source/camera; shape agreement only, not independent material-point accuracy. TrackDeform3D uses native depth, masks/topology and optional EE association. Plain lifted baselines use 512x288 working depth; native_depth_lifted is an added post hoc resampling diagnostic. TAPIP3D uses 512x288 input.',frames=meta['frames'],queries=len(graph['nodes']))
    (out/'shape_comparison.json').write_text(json.dumps(report,indent=2));(out/'shape_per_frame.json').write_text(json.dumps(records,indent=2))
    (ROOT/f'docs/experiments/2026-09-16/{kind}_{meta["fps"]:g}fps_sample_baselines.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)


def main():
    p=argparse.ArgumentParser();p.add_argument('--object',choices=['fabric','cloth'],required=True);p.add_argument('--strides',default='1,2,3,6');p.add_argument('--prepare-only',action='store_true');p.add_argument('--rescore-only',action='store_true');a=p.parse_args()
    for stride in map(int,a.strides.split(',')):
        out=ROOT/'results/3d_audit/sample_baselines'/a.object/f'{30/stride:g}fps';out.mkdir(parents=True,exist_ok=True);clip=prepare(a.object,out,stride)
        geom=np.load(clip/'geometry.npz');q=json.loads((clip/'queries.json').read_text());meta=json.loads((clip/'metadata.json').read_text())
        _,_,valid,_,_=lift_sequence(np.array([[[r['x'],r['y']] for r in q]]),geom['depths'][:1],geom['intrinsics'][:1],geom['extrinsics'][:1],meta['working_wh'])
        graph=np.load(clip/'graph.npz')
        np.save(clip/'initial_queries_world.npy',graph['initial_mm'][graph['nodes']]*.001)
        (clip/'initialization_audit.json').write_text(json.dumps(dict(queries=len(q),sampleable_resized_depth=int(valid.sum()),
            policy='Keep all finite official graph nodes; TAPIP3D receives that shared first-frame 3D graph directly. RGB baselines receive its projection. No future material-point GT is used. Depth holes are retained and reported.'),indent=2))
        if a.prepare_only:continue
        if a.rescore_only:
            evaluate(a.object,out,clip)
            continue
        for model in ['alltracker','cotracker3_online']:
            if not (out/model/'predictions.npz').exists():run('run_rgb_tracker.py','--model',model,'--clip',clip,'--queries',clip/'queries.json','--output',out/model)
        if not (out/'tapip3d/predictions.npz').exists():run('run_controlled_tapip3d.py','--clip',clip,'--geometry',clip/'geometry.npz','--query-xyz',clip/'initial_queries_world.npy','--output',out/'tapip3d')
        evaluate(a.object,out,clip)


if __name__=='__main__':main()
