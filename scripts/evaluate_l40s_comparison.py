"""Score same-device replay and aggregate repeated core throughput."""
import json,hashlib
from pathlib import Path
import numpy as np
from evaluate_dot_phase2 import score
from lift_cached_tracks import lift_sequence
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'results/l40s_comparison_20260917';DOC=ROOT/'docs/experiments/2026-09-17-l40s';rows=[]
for scene in ['C01','C05']:
 root=ROOT/f'results/3d_audit_phase2/dot/{scene}';ref=np.load(root/'reference.npz');meta=json.load(open(root/'prepared.json'));dep=np.load(root/'depths.npy',mmap_mode='r');diag=float(np.linalg.norm(np.ptp(ref['gt_world'][0],axis=0)))
 for path in sorted((BASE/scene).glob('stride*/*/repeat*/run.json')):
  m=json.load(open(path));stride=m['benchmark_stride'];method=path.parent.parent.name;ids=np.arange(0,120,stride);pred=np.load(path.parent/'predictions.npz');uv=pred['tracks'];mask=ref['visible'][ids].copy();mask[0]=False;common=mask&((ids%6)==0)[:,None]
  if method in ['alltracker','cotracker3_online','cowtracker']:xyz,*_=lift_sequence(uv,dep[ids],np.repeat(ref['intrinsics'][None],len(ids),0),np.repeat(np.eye(4)[None],len(ids),0),meta['working_wh'])
  else:xyz=pred['coords_world']*(meta['neural_depth_scale'] if method in ['tapip3d','spatracker_v2'] else 1)
  secs=m.get('core_forward_seconds',m.get('core_seconds',m.get('seconds')));assert secs>0
  rows.append(dict(scene=scene,method=method,stride=stride,repeat=m['benchmark_repeat'],frames=len(ids),core_seconds=secs,core_fps=len(ids)/secs,host=m['benchmark_host'],job=m['benchmark_job'],precision=m.get('precision','FP32'),scope=m.get('core_timing_scope','synchronized first-pass GPU inference; loading/input preparation/extraction excluded' if method=='tapip3d' else 'synchronized first-pass inference; adapter preprocessing included'),visible=score(xyz,uv,ref['gt_world'][ids],ref['gt_uv'][ids],mask,diag,meta['working_wh']),common_visible=score(xyz,uv,ref['gt_world'][ids],ref['gt_uv'][ids],common,diag,meta['working_wh']),run=str(path.parent.relative_to(ROOT)),prediction_sha256=hashlib.sha256((path.parent/'predictions.npz').read_bytes()).hexdigest(),run_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
assert len(rows)==72,len(rows)
assert len({r['host'] for r in rows})==1
assert len({r['job'] for r in rows})==1, 'All runs must share one allocation/device'
for scene in ['C01','C05']:
 assert len({r['common_visible']['count'] for r in rows if r['scene']==scene})==1
assert all(r['common_visible']['count']>0 for r in rows)
replay=[]
for scene in ['C01','C05']:
 for method in ['official','tapip3d','alltracker','cotracker3_online','cowtracker','spatracker_v2']:
  new=np.load(BASE/scene/'stride1'/method/'repeat0/predictions.npz')['tracks'];old=np.load(ROOT/f'results/3d_audit_phase2/dot/{scene}/stride1/{method}/predictions.npz')['tracks'];err=np.linalg.norm(new-old,axis=-1)
  replay.append(dict(scene=scene,method=method,mean_original_pixel_change=float(np.nanmean(err)),max_original_pixel_change=float(np.nanmax(err)),finite_masks_identical=bool(np.array_equal(np.isfinite(new),np.isfinite(old)))))
summ=[]
for method in ['official','tapip3d','alltracker','cotracker3_online','cowtracker','spatracker_v2']:
 for scene in ['C01','C05']:
  rr=[r for r in rows if r['method']==method and r['scene']==scene and r['stride']==1];assert len(rr)==3;v=[r['core_fps'] for r in rr]
  summ.append(dict(method=method,scene=scene,median_fps=float(np.median(v)),min_fps=min(v),max_fps=max(v),precision=rr[0]['precision'],scope=rr[0]['scope']))
result=dict(complete=True,runs=rows,throughput=summ,original_replay_comparison=replay,hardware=json.load(open(BASE/'hardware.json')),no_training=True,protocol='Same-host L40S, fixed settings; three independent first-pass measurements at stride 1, not warmed latency')
(DOC/'results.json').write_text(json.dumps(result,indent=2)+'\n')
lines=['# Same-host L40S results','','72 completed inference runs. Same host/device allocation, fixed native settings. CPU TrackDeform3D uses the same host, not the L40S. No training.','','| Method | Scene | Median FPS | Range (3 runs) | Precision |','|---|---|---:|---:|---|']
for r in summ:lines.append(f"| {r['method']} | {r['scene']} | {r['median_fps']:.2f} | {r['min_fps']:.2f}–{r['max_fps']:.2f} | {r['precision']} |")
lines+=['','FPS = input frames / synchronized core seconds. Fresh process/model load per repeat; loading is excluded from core timing, but first-call effects remain. Internal resolution, precision, context and timing scopes differ. This controls hardware, not total work or online latency. External depth/mask generation and 2D lifting are excluded. All four strides are scored on the same 19 source timestamps; capture FPS is unverified.','','Full per-run accuracy, timing scopes and provenance are in `results.json`.']
(DOC/'RESULTS.md').write_text('\n'.join(lines)+'\n');print('Validated 72 runs on',rows[0]['host'])
