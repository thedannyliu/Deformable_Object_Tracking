"""P0 practical control: initialize only from native input depth, not GT 3D tracks."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import numpy as np
from run_lsfodyssey_pilot import metrics
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser();p.add_argument('--start',type=int,default=0);p.add_argument('--count',type=int,default=20);a=p.parse_args()
    manifest=json.loads((ROOT/'docs/experiments/2026-09-16/lsfodyssey_manifest.json').read_text())
    for rel in manifest['pilot'][a.start:a.start+a.count]:
        source=ROOT/rel;old=ROOT/'results/3d_audit/lsfodyssey'/source.parent.name/source.name;clip=old/'clip'
        out=ROOT/'results/3d_audit_phase2/depth'/source.parent.name/source.name
        if (out/'metrics_native_init.json').exists():continue
        queries=json.loads((clip/'queries.json').read_text());uv=np.array([[q['x'],q['y']] for q in queries])
        depth=np.load(source/'deps.npz')['deps'][0,0].astype(np.float32);cam=np.load(source/'intris.npz');k=cam['intris'][0,0];e=cam['extris'][0,0]
        xy=np.floor(uv+.5).astype(int);assert ((xy>=0)&(xy<[depth.shape[1],depth.shape[0]])).all()
        z=depth[xy[:,1],xy[:,0]];assert np.isfinite(z).all() and (z>0).all(),'Invalid native query depth; do not silently drop queries'
        rays=np.linalg.solve(k,np.c_[uv,np.ones(len(uv))].T).T*z[:,None];inverse=np.linalg.inv(e);xyz=rays@inverse[:3,:3].T+inverse[:3,3]
        np.save(out/'initial_native_world.npy',xyz)
        predictions={}
        for mode in ['nearest','boundary_aware']:
            dest=out/(mode+'_native_init')
            if not (dest/'predictions.npz').exists():subprocess.run([sys.executable,str(ROOT/'scripts/run_controlled_tapip3d.py'),'--clip',str(clip),'--geometry',str(out/f'{mode}_geometry.npz'),'--query-xyz',str(out/'initial_native_world.npy'),'--output',str(dest)],cwd=ROOT,check=True)
            predictions[mode]=np.load(dest/'predictions.npz')
        # Future reference enters evaluation only, after inference completes.
        gt=np.load(clip/'gt.npz');meta=json.loads((clip/'metadata.json').read_text());mask=gt['visible']&gt['valid'];mask[0]=False
        result=dict(sequence=rel,initialization='Backproject given subpixel query with nearest native first-frame INPUT depth; no GT trajectory depth used by inference',
            initial_epe_mean=float(np.linalg.norm(xyz-gt['xyz'][0],axis=-1).mean()),job_id=os.environ.get('SLURM_JOB_ID'),
            results={name:metrics(d['tracks'],d['coords_world'],gt['uv'],gt['xyz'],mask,meta['working_wh']) for name,d in predictions.items()})
        (out/'metrics_native_init.json').write_text(json.dumps(result,indent=2));print('COMPLETE',rel,flush=True)


if __name__=='__main__':main()
