"""Sanity replay on a replacement GPU after an allocation-level ECC failure."""
import json
from pathlib import Path
import subprocess
import sys
import numpy as np
ROOT=Path(__file__).resolve().parents[1]


def main():
    old=ROOT/'results/3d_audit/lsfodyssey/animal4_s/000000/clip';out=ROOT/'results/3d_audit_phase2/depth/animal4_s/000000';rows=[]
    for mode in ['bilinear','nearest']:
        dest=out/(mode+'_clean_gpu_replay')
        if not (dest/'predictions.npz').exists():subprocess.run([sys.executable,str(ROOT/'scripts/run_controlled_tapip3d.py'),'--clip',str(old),'--geometry',str(out/f'{mode}_geometry.npz'),'--query-xyz',str(out/'initial_gt_world.npy'),'--output',str(dest)],cwd=ROOT,check=True)
        a=np.load(out/mode/'predictions.npz');b=np.load(dest/'predictions.npz')
        row=dict(condition=mode,max_world_difference=float(np.max(np.abs(a['coords_world']-b['coords_world']))),max_pixel_difference=float(np.max(np.abs(a['tracks']-b['tracks']))))
        rows.append(row)
    path=ROOT/'docs/experiments/2026-09-16-phase2/clean_gpu_replay.json';path.write_text(json.dumps(rows,indent=2))
    assert all(r['max_pixel_difference']<.05 for r in rows),'Replacement-GPU replay differs; investigate before extending'
    subprocess.run([sys.executable,str(ROOT/'scripts/run_depth_native_init.py')],cwd=ROOT,check=True)


if __name__=='__main__':main()
