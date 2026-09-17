"""Corrected SpatialTracker replay; retain all invalid original outputs for audit."""
import json,os,subprocess,sys,time,hashlib
from pathlib import Path
import numpy as np,torch
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'results/l40s_comparison_20260917';CORRECTED=ROOT/'results/l40s_spatial_corrected_20260917'
if len(sys.argv)==1:
 CORRECTED.mkdir(parents=True,exist_ok=True)
 hardware=dict(host=os.uname().nodename,gpu_inventory=subprocess.check_output(['nvidia-smi','--query-gpu=name,uuid,driver_version','--format=csv,noheader'],text=True),job_id=os.environ.get('SLURM_JOB_ID'));assert 'L40S' in hardware['gpu_inventory'];(CORRECTED/'hardware.json').write_text(json.dumps(hardware,indent=2))
 for scene in ['C01','C05']:
  for stride in [1,2,3,6]:
   for repeat in range(3 if stride==1 else 1):
    out=CORRECTED/scene/f'stride{stride}'/f'repeat{repeat}'
    if (out/'run.json').exists():continue
    subprocess.run([sys.executable,__file__,scene,str(stride),str(repeat)],check=True,cwd=ROOT)
 print('ALL 12 CORRECTED SPATIAL RUNS COMPLETE',flush=True);sys.exit()
scene,stride,repeat=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]);clip=ROOT/f'results/3d_audit_phase2/dot/{scene}/stride{stride}/clip';out=CORRECTED/scene/f'stride{stride}'/f'repeat{repeat}';out.mkdir(parents=True,exist_ok=True)
from run_review_tracker import spa
rgb=np.load(clip/'rgb.npy',mmap_mode='r');qs=json.load(open(clip/'queries.json'));q=np.array([[x['frame_id'],x['x'],x['y']] for x in qs],np.float32);torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS',8)));np.random.seed(0);torch.manual_seed(0)
pred,detail=spa(rgb,q,clip,safe_attention=True);assert detail['attention_audit']['calls']['executed']>0
np.savez_compressed(out/'predictions.npz',**pred,queries=q,point_ids=np.array([x['point_id'] for x in qs]))
meta=dict(model='spatracker_v2',benchmark_scene=scene,benchmark_stride=stride,benchmark_repeat=repeat,benchmark_host=os.uname().nodename,benchmark_job=os.environ.get('SLURM_JOB_ID'),benchmark_cpu_threads=os.environ.get('OMP_NUM_THREADS'),gpu=torch.cuda.get_device_name(),precision='FP32',correction='Unsupported Flash-only SDPA previously swallowed an exception and skipped attention; now execute equivalent FP32-safe SDPA',**detail);(out/'run.json').write_text(json.dumps(meta,indent=2));print('CORRECTED COMPLETE',scene,stride,repeat,flush=True)
