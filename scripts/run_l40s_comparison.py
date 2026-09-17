"""Sequential, same-device replay of all six DOT trackers. No training."""
import argparse,json,os,subprocess,sys,time,hashlib
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'results/l40s_comparison_20260917';DOC=ROOT/'docs/experiments/2026-09-17-l40s'
METHODS=['tapip3d','alltracker','cotracker3_online','cowtracker','spatracker_v2','official']
p=argparse.ArgumentParser();p.add_argument('--worker',action='store_true');p.add_argument('--method');p.add_argument('--scene');p.add_argument('--stride',type=int);p.add_argument('--repeat',type=int);a=p.parse_args()
if not a.worker:
    BASE.mkdir(parents=True,exist_ok=True)
    gpu=subprocess.check_output(['nvidia-smi','--query-gpu=name,uuid,driver_version','--format=csv,noheader'],text=True)
    assert 'L40S' in gpu,gpu
    meta=dict(host=os.uname().nodename,gpu_inventory=gpu,cuda_visible_devices=os.environ.get('CUDA_VISIBLE_DEVICES'),cpu=subprocess.check_output(['lscpu'],text=True),job_id=os.environ.get('SLURM_JOB_ID'),cpu_threads=os.environ.get('OMP_NUM_THREADS'),protocol=str(DOC/'PROTOCOL.md'))
    (BASE/'hardware.json').write_text(json.dumps(meta,indent=2))
    for method in METHODS:
      for scene in ['C01','C05']:
       for stride in [1,2,3,6]:
        for repeat in range(3 if stride==1 else 1):
         out=BASE/scene/f'stride{stride}'/method/f'repeat{repeat}'
         if (out/'run.json').exists():continue
         py=ROOT/('.venv-trackdeform/bin/python' if method=='official' else '.venv/bin/python')
         subprocess.run([str(py),__file__,'--worker','--method',method,'--scene',scene,'--stride',str(stride),'--repeat',str(repeat)],check=True,cwd=ROOT)
         print('COMPLETE',method,scene,stride,repeat,flush=True)
    print('ALL 72 RUNS COMPLETE',flush=True)
    sys.exit()
scene=ROOT/f'results/3d_audit_phase2/dot/{a.scene}';clip=scene/f'stride{a.stride}/clip';out=BASE/a.scene/f'stride{a.stride}'/a.method/f'repeat{a.repeat}';out.mkdir(parents=True,exist_ok=True);np.random.seed(0)
if a.method in ['tapip3d','alltracker','cotracker3_online']:
    if a.method=='tapip3d':cmd=[sys.executable,str(ROOT/'scripts/run_controlled_tapip3d.py'),'--clip',str(clip),'--geometry',str(clip/'geometry.npz'),'--query-xyz',str(clip/'initial_normalized.npy'),'--output',str(out)]
    else:cmd=[sys.executable,str(ROOT/'scripts/run_rgb_tracker.py'),'--model',a.method,'--clip',str(clip),'--queries',str(clip/'queries.json'),'--output',str(out)]
    subprocess.run(cmd,check=True,cwd=ROOT)
elif a.method=='official':
    from run_dot_phase2_cpu import make_tracker
    from geometry_bridge import project
    ref=np.load(scene/'reference.npz');depth=np.load(scene/'depths.npy',mmap_mode='r')[::a.stride];tracker=make_tracker(ref['intrinsics']);hist=[];times=[]
    for t,d in enumerate(depth):
        start=time.perf_counter();ret=tracker.process_frame(d,d>0,t);times.append(time.perf_counter()-start);hist.append(ret['keypoints'])
        if t==0:np.testing.assert_allclose(hist[-1],ref['initial'],rtol=0,atol=1e-5)
    xyz=np.stack(hist);uv,_=project(xyz,np.repeat(ref['intrinsics'][None],len(hist),0),np.repeat(np.eye(4)[None],len(hist),0))
    np.savez_compressed(out/'predictions.npz',tracks=uv,coords_world=xyz)
    (out/'run.json').write_text(json.dumps(dict(model=a.method,core_seconds=sum(times),core_update_seconds=times,precision='CPU float64 geometry',core_timing_scope='CPU process_frame, initialization included; excludes depth generation, loading and rendering'),indent=2))
else:
    import torch
    from run_review_tracker import cow,spa
    torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS',8)));torch.manual_seed(0)
    rgb=np.load(clip/'rgb.npy',mmap_mode='r');qs=json.load(open(clip/'queries.json'));q=np.array([[x['frame_id'],x['x'],x['y']] for x in qs],np.float32)
    pred,detail=cow(rgb,q,precision='float16') if a.method=='cowtracker' else spa(rgb,q,clip)
    np.savez_compressed(out/'predictions.npz',**pred,queries=q,point_ids=np.array([x['point_id'] for x in qs]))
    (out/'run.json').write_text(json.dumps(dict(model=a.method,gpu=torch.cuda.get_device_name(),**detail),indent=2))
meta=json.load(open(out/'run.json'));meta.update(benchmark_scene=a.scene,benchmark_stride=a.stride,benchmark_repeat=a.repeat,benchmark_host=os.uname().nodename,benchmark_job=os.environ.get('SLURM_JOB_ID'),benchmark_cpu_threads=os.environ.get('OMP_NUM_THREADS'),benchmark_gpu_visibility=os.environ.get('CUDA_VISIBLE_DEVICES'),benchmark_runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest());(out/'run.json').write_text(json.dumps(meta,indent=2))
