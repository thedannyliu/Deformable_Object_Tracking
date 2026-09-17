"""Score same-device replay and aggregate repeated core throughput."""
import json,hashlib
from pathlib import Path
import numpy as np
from evaluate_dot_phase2 import score
from lift_cached_tracks import lift_sequence
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'results/l40s_comparison_20260917';DOC=ROOT/'docs/experiments/2026-09-17-l40s';rows=[]
for scene in ['C01','C05']:
 root=ROOT/f'results/3d_audit_phase2/dot/{scene}';ref=np.load(root/'reference.npz');meta=json.load(open(root/'prepared.json'));dep=np.load(root/'depths.npy',mmap_mode='r');diag=float(np.linalg.norm(np.ptp(ref['gt_world'][0],axis=0)))
 paths=[p for p in sorted((BASE/scene).glob('stride*/*/repeat*/run.json')) if p.parent.parent.name!='spatracker_v2']
 paths+=sorted((ROOT/'results/l40s_spatial_corrected_20260917'/scene).glob('stride*/repeat*/run.json'))
 for path in paths:
  m=json.load(open(path));stride=m['benchmark_stride'];method='spatracker_v2' if 'l40s_spatial_corrected_20260917' in str(path) else path.parent.parent.name;ids=np.arange(0,120,stride);pred=np.load(path.parent/'predictions.npz');uv=pred['tracks'];mask=ref['visible'][ids].copy();mask[0]=False;common=mask&((ids%6)==0)[:,None]
  if method in ['alltracker','cotracker3_online','cowtracker']:xyz,*_=lift_sequence(uv,dep[ids],np.repeat(ref['intrinsics'][None],len(ids),0),np.repeat(np.eye(4)[None],len(ids),0),meta['working_wh'])
  else:xyz=pred['coords_world']*(meta['neural_depth_scale'] if method in ['tapip3d','spatracker_v2'] else 1)
  native_lift=None
  if method=='spatracker_v2':
   native_xyz,*_=lift_sequence(pred['native_tracks'],dep[ids],np.repeat(ref['intrinsics'][None],len(ids),0),np.repeat(np.eye(4)[None],len(ids),0),meta['working_wh'])
   native_lift=score(native_xyz,pred['native_tracks'],ref['gt_world'][ids],ref['gt_uv'][ids],mask,diag,meta['working_wh'])
   assert m['attention_audit']['calls']['executed']>0
   assert m['attention_audit']['rng_preserved']
  secs=m.get('core_forward_seconds',m.get('core_seconds',m.get('seconds')));assert secs>0
  rows.append(dict(scene=scene,method=method,stride=stride,repeat=m['benchmark_repeat'],frames=len(ids),core_seconds=secs,core_fps=len(ids)/secs,host=m['benchmark_host'],job=m['benchmark_job'],precision=m.get('precision','FP32'),native_2d_lifted=native_lift,scope=m.get('core_timing_scope','synchronized first-pass GPU inference; loading/input preparation/extraction excluded' if method=='tapip3d' else 'synchronized first-pass inference; adapter preprocessing included'),visible=score(xyz,uv,ref['gt_world'][ids],ref['gt_uv'][ids],mask,diag,meta['working_wh']),common_visible=score(xyz,uv,ref['gt_world'][ids],ref['gt_uv'][ids],common,diag,meta['working_wh']),run=str(path.parent.relative_to(ROOT)),prediction_sha256=hashlib.sha256((path.parent/'predictions.npz').read_bytes()).hexdigest(),run_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
assert len(rows)==72,len(rows)
assert len({r['host'] for r in rows})==1
assert len({r['job'] for r in rows})<=2, 'One original allocation and one validity-correction allocation'
corrected_hw=json.load(open(ROOT/'results/l40s_spatial_corrected_20260917/hardware.json'));assert 'L40S' in corrected_hw['gpu_inventory']
assert corrected_hw['gpu_inventory']==json.load(open(BASE/'hardware.json'))['gpu_inventory'], 'GPU UUID must match original allocation'
for scene in ['C01','C05']:
 assert len({r['common_visible']['count'] for r in rows if r['scene']==scene})==1
assert all(r['common_visible']['count']>0 for r in rows)
replay=[]
for scene in ['C01','C05']:
 for method in ['official','tapip3d','alltracker','cotracker3_online','cowtracker','spatracker_v2']:
  newpath=(ROOT/'results/l40s_spatial_corrected_20260917'/scene/'stride1/repeat0/predictions.npz') if method=='spatracker_v2' else (BASE/scene/'stride1'/method/'repeat0/predictions.npz');new=np.load(newpath)['tracks'];old=np.load(ROOT/f'results/3d_audit_phase2/dot/{scene}/stride1/{method}/predictions.npz')['tracks'];err=np.linalg.norm(new-old,axis=-1)
  replay.append(dict(scene=scene,method=method,mean_original_pixel_change=float(np.nanmean(err)),max_original_pixel_change=float(np.nanmax(err)),finite_masks_identical=bool(np.array_equal(np.isfinite(new),np.isfinite(old)))))
summ=[]
for method in ['official','tapip3d','alltracker','cotracker3_online','cowtracker','spatracker_v2']:
 for scene in ['C01','C05']:
  rr=[r for r in rows if r['method']==method and r['scene']==scene and r['stride']==1];assert len(rr)==3;v=[r['core_fps'] for r in rr]
  summ.append(dict(method=method,scene=scene,median_fps=float(np.median(v)),min_fps=min(v),max_fps=max(v),precision=rr[0]['precision'],scope=rr[0]['scope']))
result=dict(complete=True,runs=rows,throughput=summ,original_replay_comparison=replay,invalid_spatial_attempts_excluded=12,preliminary_rng_correction_runs_excluded=12,corrected_hardware=corrected_hw,hardware=json.load(open(BASE/'hardware.json')),no_training=True,protocol='Same-host L40S, fixed settings; three independent first-pass measurements at stride 1, not warmed latency')
(DOC/'results.json').write_text(json.dumps(result,indent=2)+'\n')
lines=['# Same-host L40S results','','72 valid inference runs on the same L40S host; 12 invalid SpatialTracker attempts excluded. The corrected SpatialTracker replay uses a second allocation with an audited attention fix. CPU TrackDeform3D uses the same host, not the L40S. No training.','','| Method | Scene | Median FPS | Range (3 runs) | Precision |','|---|---|---:|---:|---|']
for r in summ:lines.append(f"| {r['method']} | {r['scene']} | {r['median_fps']:.2f} | {r['min_fps']:.2f}–{r['max_fps']:.2f} | {r['precision']} |")
lines+=['','FPS = input frames / synchronized core seconds. Fresh process/model load per repeat; loading is excluded from core timing, but first-call effects remain. Internal resolution, precision, context and timing scopes differ. This controls hardware, not total work or online latency. External depth/mask generation and 2D lifting are excluded. All four strides are scored on the same 19 source timestamps; capture FPS is unverified.','','Full per-run accuracy, timing scopes and provenance are in `results.json`.']
lines+=['','SpatialTracker correction: the original FP32 Flash-only path silently skipped attention after an unsupported-kernel exception. Its original accuracy and speed are invalid. The corrected replay executes equivalent FP32 SDPA, checked against explicit attention; weights, queries and geometry are unchanged. Original failed outputs remain available. GPU identifiers for both allocations are recorded in results.json.']
lines+=['','The 12 preliminary corrected runs changed RNG state during validation and are also excluded. All final corrected runs preserve CPU/CUDA RNG state. Total attempts in this replay campaign: 96; retained: 72.','','## Material accuracy at stride 1','','Repeat 0, shared visible material reference, excluding the query frame. EPE uses native DOT coordinate units, not assumed meters. PCK counts missing predictions as failures and uses 2% of the initial reference bounding-box diagonal.','','| Method | Scene | Material EPE | PCK@2% |','|---|---|---:|---:|']
for r in rows:
 if r['stride']==1 and r['repeat']==0:lines.append(f"| {r['method']} | {r['scene']} | {r['visible']['epe_mean']:.4f} | {100*r['visible']['relative_pck']['0.02']:.2f}% |")
(DOC/'RESULTS.md').write_text('\n'.join(lines)+'\n');print('Validated 72 runs on',rows[0]['host'])
