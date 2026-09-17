"""TrackDeform3D edge-force intervention, identical initialization and other steps."""
import json,os,time
from pathlib import Path
import numpy as np
from run_dot_phase2_cpu import make_tracker,BASE
from geometry_bridge import project
for scene in ['C01','C05']:
    root=BASE/scene;out=root/'stride1/no_edge_force';out.mkdir(exist_ok=True)
    if (out/'run.json').exists():continue
    ref=np.load(root/'reference.npz');depths=np.load(root/'depths.npy',mmap_mode='r');np.random.seed(0);tracker=make_tracker(ref['intrinsics']);hist=[];times=[]
    for t,d in enumerate(depths):
        if t>0:tracker.edge_weight=0.
        start=time.perf_counter();ret=tracker.process_frame(d,d>0,t);times.append(time.perf_counter()-start);hist.append(ret['keypoints'])
        if t==0:np.testing.assert_allclose(hist[-1],ref['initial'],atol=1e-5,rtol=0)
    xyz=np.stack(hist);uv,_=project(xyz,np.repeat(ref['intrinsics'][None],len(hist),0),np.repeat(np.eye(4)[None],len(hist),0))
    np.savez_compressed(out/'predictions.npz',coords_world=xyz,tracks=uv,source_indices=np.arange(len(hist)))
    (out/'run.json').write_text(json.dumps(dict(scene=scene,method='no_edge_force',seed=0,intervention='edge_weight=0 only after official initialization; all anchors, surface projection, repulsion and iteration counts unchanged',core_seconds=sum(times),core_fps=len(times)/sum(times),update_seconds=times,job_id=os.environ.get('SLURM_JOB_ID')),indent=2))
    print('COMPLETE',scene,flush=True)
