"""Frozen 20-sequence LSFOdyssey pilot; subprocesses isolate external model packages."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import cv2
import numpy as np
from geometry_bridge import resize_matrix, transform_uv, project
from lift_cached_tracks import lift_sequence, sha, sample_depth
ROOT = Path(__file__).resolve().parents[1]


def metrics(uv, xyz, gt_uv, gt_xyz, mask, wh):
    good2 = np.isfinite(uv).all(-1); good3 = np.isfinite(xyz).all(-1)
    e2 = np.linalg.norm((uv-gt_uv)*np.array([256/wh[0],256/wh[1]]),axis=-1)
    e3 = np.linalg.norm(xyz-gt_xyz,axis=-1)
    e2[~good2] = np.inf; e3[~good3] = np.inf
    def finite_stats(err):
        v = err[mask & np.isfinite(err)]
        return dict(mean=float(v.mean()),median=float(np.median(v)),p90=float(np.quantile(v,.9))) if len(v) else None
    return dict(count=int(mask.sum()),finite_2d=float(good2[mask].mean()),finite_3d=float(good3[mask].mean()),
                epe2d_256=finite_stats(e2),epe3d_dataset_units=finite_stats(e3),
                delta_avg=float(np.mean([(e2[mask]<t).mean() for t in [1,2,4,8,16]])),
                pck3d={str(t):float((e3[mask]<t).mean()) for t in [.01,.02,.05,.1,.2]})


def command(script, *args):
    subprocess.run([sys.executable,str(ROOT/'scripts'/script),*map(str,args)],check=True,cwd=ROOT)


def prepare(source, out):
    clip=out/'clip';clip.mkdir(parents=True,exist_ok=True)
    if (clip/'gt.npz').exists(): return clip
    cap=cv2.VideoCapture(str(source/'rgb.mp4')); frames=[]
    while True:
        ok,f=cap.read()
        if not ok:break
        frames.append(cv2.cvtColor(f,cv2.COLOR_BGR2RGB))
    fps=cap.get(cv2.CAP_PROP_FPS);cap.release();rgb=np.stack(frames);T,H,W,_=rgb.shape
    d=np.load(source/'deps.npz')['deps'][:,0].astype(np.float32)
    cam=np.load(source/'intris.npz');k=cam['intris'][0];e=cam['extris'][0]
    gt=np.load(source/'track.npz')['track_g'];uv,z=gt[...,:2],gt[...,2]
    rays=np.einsum('tij,tnj->tni',np.linalg.inv(k),np.concatenate([uv,np.ones_like(z)[...,None]],-1))*z[...,None]
    c2w=np.linalg.inv(e);xyz=np.einsum('tij,tnj->tni',c2w[:,:3,:3],rays)+c2w[:,None,:3,3]
    projected,_=project(xyz,k,e)
    np.testing.assert_allclose(projected,uv,atol=.01,rtol=0)
    tw,th=512,288;a=resize_matrix([W,H],[tw,th]);ks=(a@k).astype(np.float32)
    depth=np.stack([cv2.resize(f,(tw,th)) for f in d]);depth[~np.isfinite(depth)|(depth<0)]=0
    # Shared queries are selected only by first-frame visibility/validity and usable reference input depth.
    _,valid,_=sample_depth(depth[0],transform_uv(uv[0],a))
    selected=np.flatnonzero(valid & (gt[0,:,3]>0) & (gt[0,:,4]>0))
    protocol='lsfodyssey-fixed-camera-depth-v1';clip_id=source.parent.name+'_'+source.name
    source_hash=sha(source/'rgb.mp4')
    meta=dict(clip_id=clip_id,protocol_id=protocol,source_sha256=source_hash,working_wh=[W,H],frames=T,fps=fps)
    queries=[dict(clip_id=clip_id,protocol_id=protocol,source_sha256=source_hash,point_id=str(j),frame_id=0,x=float(uv[0,j,0]),y=float(uv[0,j,1])) for j in selected]
    np.save(clip/'rgb.npy',rgb);(clip/'metadata.json').write_text(json.dumps(meta,indent=2));(clip/'queries.json').write_text(json.dumps(queries,indent=2))
    np.savez_compressed(clip/'reference_geometry.npz',depths=depth,intrinsics=ks,extrinsics=e)
    np.savez_compressed(clip/'gt.npz',uv=uv[:,selected],xyz=xyz[:,selected],visible=gt[:,selected,3]>0,valid=gt[:,selected,4]>0,point_ids=selected)
    (clip/'provenance.json').write_text(json.dumps({name:sha(source/name) for name in ['rgb.mp4','deps.npz','intris.npz','track.npz']},indent=2))
    return clip


def run_sequence(source, rescore=False):
    out=ROOT/'results/3d_audit/lsfodyssey'/source.parent.name/source.name;out.mkdir(parents=True,exist_ok=True)
    if (out/'metrics.json').exists() and not rescore:return
    clip=prepare(source,out);vg=out/'vggt'
    if not (vg/'geometry.npz').exists():
        command('run_vggt_geometry.py','--clip',clip,'--output',vg,'--chunk-size',40)
    reference=np.load(clip/'reference_geometry.npz');estimated=np.load(vg/'geometry.npz')['depths']
    # One positive scale calibrated with first-frame depth, then frozen for all frames.
    valid=(reference['depths'][0]>0)&np.isfinite(estimated[0])&(estimated[0]>0)
    scale=float(np.median(reference['depths'][0][valid]/estimated[0][valid]));estimated=estimated*scale
    np.savez_compressed(out/'estimated_geometry.npz',depths=estimated,intrinsics=reference['intrinsics'],extrinsics=reference['extrinsics'])
    if not (out/'alltracker/predictions.npz').exists():
        command('run_rgb_tracker.py','--model','alltracker','--clip',clip,'--queries',clip/'queries.json','--output',out/'alltracker')
    geometry_paths={'estimated':out/'estimated_geometry.npz','reference':clip/'reference_geometry.npz'}
    for condition,gpath in geometry_paths.items():
        dest=out/('tapip3d_'+condition)
        if not (dest/'predictions.npz').exists():command('run_controlled_tapip3d.py','--clip',clip,'--geometry',gpath,'--output',dest)
    gt=np.load(clip/'gt.npz');meta=json.loads((clip/'metadata.json').read_text());wh=meta['working_wh'];allpred=np.load(out/'alltracker/predictions.npz')
    mask=gt['visible']&gt['valid'];mask[0]=False
    occluded=(~gt['visible'])&gt['valid'];occluded[0]=False
    source_gt=np.load(source/'track.npz')['track_g'][:,gt['point_ids']]
    native_depth=np.load(source/'deps.npz')['deps'][:,0].astype(np.float32)
    native_relative=[];working_relative=[]
    a=resize_matrix(wh,[reference['depths'].shape[2],reference['depths'].shape[1]])
    for t in range(len(native_depth)):
        native_z,_,_=sample_depth(native_depth[t],source_gt[t,:,:2])
        working_z,_,_=sample_depth(reference['depths'][t],transform_uv(source_gt[t,:,:2],a))
        true_z=source_gt[t,:,2]
        native_relative.append(np.abs(native_z-true_z)/np.maximum(true_z,1e-8))
        working_relative.append(np.abs(working_z-true_z)/np.maximum(true_z,1e-8))
    native_relative=np.stack(native_relative);working_relative=np.stack(working_relative)
    consistent=mask & (native_relative<=.05) & (working_relative<=.05)
    results={};consistent_results={}
    for condition,gpath in geometry_paths.items():
        g=np.load(gpath)
        for label,uv in [('alltracker',allpred['tracks']),('gt2d',gt['uv'])]:
            xyz,z,valid,span,rt=lift_sequence(uv,g['depths'],g['intrinsics'],g['extrinsics'],wh)
            np.savez_compressed(out/f'{label}_{condition}_lifted.npz',coords_world=xyz,tracks=uv,depth_valid=valid)
            results[label+'_'+condition]=metrics(uv,xyz,gt['uv'],gt['xyz'],mask,wh)
            if consistent.any():consistent_results[label+'_'+condition]=metrics(uv,xyz,gt['uv'],gt['xyz'],consistent,wh)
        pred=np.load(out/('tapip3d_'+condition)/'predictions.npz')
        results['tapip3d_'+condition]=metrics(pred['tracks'],pred['coords_world'],gt['uv'],gt['xyz'],mask,wh)
        if consistent.any():consistent_results['tapip3d_'+condition]=metrics(pred['tracks'],pred['coords_world'],gt['uv'],gt['xyz'],consistent,wh)
        if occluded.any():results['tapip3d_'+condition+'_occluded']=metrics(pred['tracks'],pred['coords_world'],gt['uv'],gt['xyz'],occluded,wh)
    depthmask=reference['depths']>0
    info=dict(sequence=str(source.relative_to(ROOT)),scale_from_first_frame=scale,scale_status='reference-calibrated diagnostic, not deployable monocular metric depth',
              depth_absrel=float(np.mean(np.abs(estimated[depthmask]-reference['depths'][depthmask])/reference['depths'][depthmask])),
              query_count=gt['uv'].shape[1],camera='dataset reference K and world-to-camera E in all conditions',
              preprocessing='512x288 bilinear depth; no edge filling in either TAPIP3D condition',results=results,
              reference_depth_diagnostic=dict(native_relative_p50_p90_p99=np.nanquantile(native_relative[mask],[.5,.9,.99]).tolist(),
                working_relative_p50_p90_p99=np.nanquantile(working_relative[mask],[.5,.9,.99]).tolist(),
                consistent_count=int(consistent.sum()),all_visible_count=int(mask.sum()),
                definition='Both native and working-depth bilinear samples at GT UV agree with GT trajectory depth within 5%; diagnostic stratum, not a replacement for all-visible evaluation. Chosen after inspecting first pilot sequence.'),
              reference_consistent_results=consistent_results)
    (out/'metrics.json').write_text(json.dumps(info,indent=2));print('SEQUENCE COMPLETE',json.dumps(info),flush=True)


def main():
    p=argparse.ArgumentParser();p.add_argument('--start',type=int,default=0);p.add_argument('--count',type=int,default=20);p.add_argument('--rescore',action='store_true');p.add_argument('--array-task',action='store_true');a=p.parse_args()
    if a.array_task:a.start=int(os.environ['SLURM_ARRAY_TASK_ID']);a.count=1
    manifest=json.loads((ROOT/'docs/experiments/2026-09-16/lsfodyssey_manifest.json').read_text())
    for rel in manifest['pilot'][a.start:a.start+a.count]:run_sequence(ROOT/rel,a.rescore)


if __name__=='__main__':main()
