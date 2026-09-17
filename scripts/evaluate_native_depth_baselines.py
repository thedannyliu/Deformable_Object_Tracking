"""Evaluator-only strong native-resolution lifting controls on frozen LSFOdyssey tracks."""
import json
from pathlib import Path
import numpy as np
from lift_cached_tracks import lift_sequence
from run_lsfodyssey_pilot import metrics
ROOT=Path(__file__).resolve().parents[1]


def lift_nearest(uv,depth,k,e):
    T,H,W=depth.shape;world=np.full((*uv.shape[:2],3),np.nan)
    for t,p in enumerate(uv):
        valid=np.isfinite(p).all(-1)&(p[:,0]>=0)&(p[:,0]<=W-1)&(p[:,1]>=0)&(p[:,1]<=H-1)
        xy=np.floor(np.where(valid[:,None],p,0)+.5).astype(int);z=depth[t,xy[:,1],xy[:,0]]
        valid&=np.isfinite(z)&(z>0)
        rays=np.linalg.solve(k[t],np.c_[p,np.ones(len(p))].T).T*z[:,None];inv=np.linalg.inv(e[t]);world[t]=rays@inv[:3,:3].T+inv[:3,3];world[t,~valid]=np.nan
    return world


def main():
    manifest=json.loads((ROOT/'docs/experiments/2026-09-16/lsfodyssey_manifest.json').read_text())
    for rel in manifest['pilot']:
        source=ROOT/rel;old=ROOT/'results/3d_audit/lsfodyssey'/source.parent.name/source.name;out=ROOT/'results/3d_audit_phase2/depth'/source.parent.name/source.name
        if (out/'native_lifting.json').exists():continue
        depth=np.load(source/'deps.npz')['deps'][:,0].astype(np.float32);cam=np.load(source/'intris.npz');k,e=cam['intris'][0],cam['extris'][0]
        gt=np.load(old/'clip/gt.npz');pred=np.load(old/'alltracker/predictions.npz');wh=json.loads((old/'clip/metadata.json').read_text())['working_wh'];mask=gt['visible']&gt['valid'];mask[0]=False
        rows={}
        for method,uv in [('alltracker',pred['tracks']),('gt2d',gt['uv'])]:
            xyz,*_=lift_sequence(uv,depth,k,e,wh);rows[method+'_native_bilinear_lift']=metrics(uv,xyz,gt['uv'],gt['xyz'],mask,wh)
            xyz=lift_nearest(uv,depth,k,e);rows[method+'_native_nearest_lift']=metrics(uv,xyz,gt['uv'],gt['xyz'],mask,wh)
        (out/'native_lifting.json').write_text(json.dumps(dict(sequence=rel,results=rows,interpretation='Frozen 2D tracks, native depth, no new inference. GT-2D is evaluator-only. All visible/valid points retained, missing depth counts as failure.'),indent=2))
        print('SCORED',rel,flush=True)


if __name__=='__main__':main()
