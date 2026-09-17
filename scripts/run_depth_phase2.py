"""P0: frozen LSFOdyssey clips, shared privileged initialization, no training."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import numpy as np
from depth_interventions import resize_depth
from lift_cached_tracks import lift_sequence,sample_depth
from geometry_bridge import resize_matrix,transform_uv
from run_lsfodyssey_pilot import metrics
ROOT=Path(__file__).resolve().parents[1]
DOC=ROOT/'docs/experiments/2026-09-16-phase2'


def main():
    p=argparse.ArgumentParser();p.add_argument('--start',type=int,default=0);p.add_argument('--count',type=int,default=20);p.add_argument('--array-task',action='store_true');a=p.parse_args()
    if a.array_task:a.start=int(os.environ['SLURM_ARRAY_TASK_ID']);a.count=1
    manifest=json.loads((ROOT/'docs/experiments/2026-09-16/lsfodyssey_manifest.json').read_text())
    for rel in manifest['pilot'][a.start:a.start+a.count]:
        source=ROOT/rel;old=ROOT/'results/3d_audit/lsfodyssey'/source.parent.name/source.name
        out=ROOT/'results/3d_audit_phase2/depth'/source.parent.name/source.name;out.mkdir(parents=True,exist_ok=True)
        if (out/'metrics.json').exists():continue
        clip=old/'clip';gt=np.load(clip/'gt.npz');meta=json.loads((clip/'metadata.json').read_text());g=np.load(clip/'reference_geometry.npz')
        native=np.load(source/'deps.npz')['deps'][:,0].astype(np.float32)
        np.save(out/'initial_gt_world.npy',gt['xyz'][0])
        mask=gt['visible']&gt['valid'];mask[0]=False
        histories={};consistency={};strata={};a_resize=resize_matrix(meta['working_wh'],[512,288])
        allpred=np.load(old/'alltracker/predictions.npz')['tracks']
        for mode in ['bilinear','nearest','boundary_aware','estimated']:
            d=np.stack([resize_depth(frame,(512,288),mode) for frame in native]) if mode!='estimated' else np.load(old/'estimated_geometry.npz')['depths']
            path=out/f'{mode}_geometry.npz';np.savez_compressed(path,depths=d,intrinsics=g['intrinsics'],extrinsics=g['extrinsics'])
            dest=out/mode
            if not (dest/'predictions.npz').exists():
                subprocess.run([sys.executable,str(ROOT/'scripts/run_controlled_tapip3d.py'),'--clip',str(clip),'--geometry',str(path),'--query-xyz',str(out/'initial_gt_world.npy'),'--output',str(dest)],cwd=ROOT,check=True)
            pred=np.load(dest/'predictions.npz');histories[mode]=(pred['tracks'],pred['coords_world'])
            xyz,*_=lift_sequence(allpred,d,g['intrinsics'],g['extrinsics'],meta['working_wh']);histories['alltracker_'+mode]=(allpred,xyz)
            xyz,*_=lift_sequence(gt['uv'],d,g['intrinsics'],g['extrinsics'],meta['working_wh']);histories['gt2d_'+mode]=(gt['uv'],xyz)
            true=np.load(source/'track.npz')['track_g'][:,gt['point_ids'],2]
            sampled=np.stack([sample_depth(frame,transform_uv(uv,a_resize))[0] for frame,uv in zip(d,gt['uv'])])
            relative=np.abs(sampled-true)/np.maximum(true,1e-8)
            consistency[mode]=dict(within5pct=float((relative[mask]<=.05).mean()),relative_median=float(np.nanmedian(relative[mask])))
        spans=np.stack([sample_depth(frame,uv)[2] for frame,uv in zip(native,gt['uv'])])
        # sample_depth returns relative neighborhood span as its third value.
        boundary=mask&(spans>.05)
        for label,m in [('all_visible',mask),('depth_boundary',boundary),('non_boundary',mask&~boundary)]:
            if not m.any():continue
            strata[label]={name:metrics(uv,xyz,gt['uv'],gt['xyz'],m,meta['working_wh']) for name,(uv,xyz) in histories.items()}
        record=dict(sequence=rel,initialization='Identical frame-zero dataset 3D queries for all conditions; privileged diagnostic; no future trajectories supplied',depth_consistency=consistency,strata=strata,
                    original_bilinear=json.loads((old/'metrics.json').read_text())['results']['tapip3d_reference'],job_id=os.environ.get('SLURM_JOB_ID'))
        (out/'metrics.json').write_text(json.dumps(record,indent=2));print('COMPLETE',rel,flush=True)


if __name__=='__main__':main()
