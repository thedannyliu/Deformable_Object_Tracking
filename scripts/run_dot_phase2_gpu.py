"""DOT RGB baselines at common graph queries and frozen frame strides."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import numpy as np
from depth_interventions import resize_depth
from geometry_bridge import resize_matrix,project
ROOT=Path(__file__).resolve().parents[1]
DOC=ROOT/'docs/experiments/2026-09-16-phase2'
BASE=ROOT/'results/3d_audit_phase2/dot'


def run(script,*args):
    subprocess.run([sys.executable,str(ROOT/'scripts'/script),*map(str,args)],cwd=ROOT,check=True)


def prepare(scene,stride):
    root=BASE/scene;out=root/f'stride{stride}';clip=out/'clip';clip.mkdir(parents=True,exist_ok=True)
    if (clip/'geometry.npz').exists():return out,clip
    ref=np.load(root/'reference.npz');original=json.loads((root/'prepared.json').read_text());ids=np.arange(0,120,stride)
    rgb=np.load(root/'rgb.npy',mmap_mode='r')[ids];depths=np.load(root/'depths.npy',mmap_mode='r')[ids];scale=original['neural_depth_scale']
    uv,_=project(ref['initial'][None],ref['intrinsics'][None],np.eye(4)[None])
    meta=dict(clip_id=f'DOT_{scene}_stride{stride}',protocol_id='dot-material-phase2-v1',source_sha256=original['source_archive_sha256'],
        working_wh=original['working_wh'],frames=len(ids),fps=15/stride,fps_interpretation='playback only; capture FPS unknown',
        source_frame_ids=(ids+1).tolist(),geometry_scale_to_ply=scale,query_provenance='Same official initial graph nodes as CPU trackers; only frame zero supplied')
    queries=[dict(clip_id=meta['clip_id'],protocol_id=meta['protocol_id'],source_sha256=meta['source_sha256'],point_id=str(j),frame_id=0,x=float(p[0]),y=float(p[1])) for j,p in enumerate(uv[0])]
    np.save(clip/'rgb.npy',rgb);np.save(clip/'initial_normalized.npy',ref['initial']/scale)
    (clip/'metadata.json').write_text(json.dumps(meta,indent=2));(clip/'queries.json').write_text(json.dumps(queries,indent=2))
    k=resize_matrix(original['working_wh'],[512,416])@ref['intrinsics']
    small=np.stack([resize_depth(d,(512,416),'boundary_aware') for d in depths])/scale
    np.savez_compressed(clip/'geometry.npz',depths=small,intrinsics=np.repeat(k[None],len(ids),0),extrinsics=np.repeat(np.eye(4)[None],len(ids),0))
    return out,clip


def main():
    p=argparse.ArgumentParser();p.add_argument('--scene');a=p.parse_args()
    scenes=json.loads((DOC/'dot_gate.json').read_text())['accepted']
    for scene in scenes:
        if a.scene and scene!=a.scene:continue
        for stride in [1,2,3,6]:
            out,clip=prepare(scene,stride)
            for method in ['alltracker','cotracker3_online']:
                if not (out/method/'predictions.npz').exists():run('run_rgb_tracker.py','--model',method,'--clip',clip,'--queries',clip/'queries.json','--output',out/method)
            if not (out/'tapip3d/predictions.npz').exists():run('run_controlled_tapip3d.py','--clip',clip,'--geometry',clip/'geometry.npz','--query-xyz',clip/'initial_normalized.npy','--output',out/'tapip3d')
            print('COMPLETE',scene,stride,flush=True)


if __name__=='__main__':main()
