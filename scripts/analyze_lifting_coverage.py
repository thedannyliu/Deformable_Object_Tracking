"""Fixed native-depth sampling controls on cached 2D correspondence; no GT tuning."""
import json
from pathlib import Path
import numpy as np
from evaluate_dot_phase2 import score
from lift_cached_tracks import lift_sequence
ROOT=Path(__file__).resolve().parents[1];DOC=ROOT/'docs/experiments/2026-09-17-review';BASE=ROOT/'results/3d_audit_phase2/dot'

def lift(uv,depth,k,radius):
    T,N=uv.shape[:2];H,W=depth.shape[1:];xyz=np.full((T,N,3),np.nan);fallback=np.zeros((T,N),bool)
    for t,p in enumerate(uv):
        finite=np.isfinite(p).all(-1);q=np.where(finite[:,None],p,0);xy=np.floor(q+.5).astype(int);inside=finite&(xy[:,0]>=0)&(xy[:,0]<W)&(xy[:,1]>=0)&(xy[:,1]<H)
        z=depth[t,np.clip(xy[:,1],0,H-1),np.clip(xy[:,0],0,W-1)].copy();valid=inside&np.isfinite(z)&(z>0)
        if radius is not None:
            for j in np.flatnonzero(finite&~valid):
                offsets=np.array([(dx,dy) for dy in [-1,0,1,2] for dx in [-1,0,1,2]]);c=np.floor(q[j]).astype(int)+offsets;dist=np.linalg.norm(c-q[j],axis=-1);ok=(c[:,0]>=0)&(c[:,0]<W)&(c[:,1]>=0)&(c[:,1]<H)&(dist<=radius)
                zz=depth[t,np.clip(c[:,1],0,H-1),np.clip(c[:,0],0,W-1)];ok &= np.isfinite(zz)&(zz>0)
                if ok.any():idx=np.argmin(np.where(ok,dist,np.inf));z[j]=zz[idx];valid[j]=True;fallback[t,j]=True
        ray=np.c_[q,np.ones(N)]@np.linalg.inv(k).T;xyz[t,valid]=ray[valid]*z[valid,None]
    return xyz,fallback

rows=[]
for scene in ['C01','C05']:
    root=BASE/scene;ref=np.load(root/'reference.npz');meta=json.load(open(root/'prepared.json'));depths=np.load(root/'depths.npy',mmap_mode='r');diag=float(np.linalg.norm(np.ptp(ref['gt_world'][0],axis=0)))
    for stride in [1,2,3,6]:
        ids=np.arange(0,120,stride);mask=ref['visible'][ids].copy();mask[0]=False;k=ref['intrinsics'];ex=np.repeat(np.eye(4)[None],len(ids),0)
        for method in ['alltracker','cotracker3_online','cowtracker','spatracker_v2']:
            path=root/f'stride{stride}/{method}/predictions.npz'
            if not path.exists():continue
            p=np.load(path);uv=p['native_tracks'] if method=='spatracker_v2' else p['tracks']
            bilinear,*_=lift_sequence(uv,depths[ids],np.repeat(k[None],len(ids),0),ex,meta['working_wh'])
            for mode in ['strict_bilinear','nearest','bounded_nearest_valid']:
                xyz,fallback=(bilinear,np.zeros(mask.shape,bool)) if mode=='strict_bilinear' else lift(uv,depths[ids],k,1.5 if mode=='bounded_nearest_valid' else None)
                rows.append(dict(scene=scene,stride=stride,method=method,lifting=mode,results=score(xyz,uv,ref['gt_world'][ids],ref['gt_uv'][ids],mask,diag,meta['working_wh']),fallback_visible_count=int((fallback&mask).sum()),radius_native_pixels=1.5 if mode=='bounded_nearest_valid' else None))
(DOC/'lifting_coverage.json').write_text(json.dumps(rows,indent=2))
for r in rows:
 if r['stride']==1:print(r['scene'],r['method'],r['lifting'],round(r['results']['epe_mean'],3),round(100*r['results']['relative_pck']['0.02'],2),round(100*r['results']['finite_fraction'],2))
