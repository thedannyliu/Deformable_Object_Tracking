from pathlib import Path
import json,hashlib,subprocess
import numpy as np
import cv2
root=Path.cwd();public=root/'docs/experiments/2026-10-27-world-memory/pusht_partial_v1';campaign=root/'results/world_memory/pusht_partial_v1'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
report=json.loads((public/'report.json').read_text());manifest=json.loads((campaign/'manifest.json').read_text());steps=json.loads((campaign/'slurm_steps.json').read_text());assert steps['status']=='completed' and all(s['exit_code']==0 for s in steps['steps'])
sacct=subprocess.check_output(['sacct','-j','6626698.15,6626706.27','--format=JobID,State,ExitCode,Elapsed','-n','-P'],text=True)
assert all(any(line.startswith(step+'|COMPLETED|0:0|') for line in sacct.splitlines()) for step in ['6626698.15','6626706.27'])
assert report['status']=='completed' and len(report['rows'])==10
checks=0;maxdelta=0.;rows=[]
for item,spec in zip(report['rows'],manifest['cases']):
 assert item['id']==spec['id'];n=spec['frames'];folder=campaign/'runs'/spec['id']
 complete=json.loads((folder/'completion.json').read_text());assert complete['status']=='completed'
 assert all(sha(folder/name)==digest for name,digest in complete['artifacts'].items())
 gt=np.load(root/f"data/world_memory/iws_prepared/pusht/episode_{spec['episode']}/rgb.npy")[:n]
 pred=np.load(folder/'predicted_rgb.npy');obs=np.load(folder/'observed_rgb.npy');run=json.loads((folder/'run.json').read_text())
 assert np.isfinite(pred).all() and pred.shape==gt.shape
 mask=np.zeros((128,128),bool)
 if spec['bounds_y']:mask[slice(*spec['bounds_y'])]=True
 assert np.array_equal(obs[:,~mask],gt[:,~mask])
 assert not mask.any() or not obs[:,mask].any()
 assert len(run['timeline'])==n-1
 for t,trace in enumerate(run['timeline'],1):
  assert trace['prediction_frame']==t and trace['history_frames']==list(range(max(0,t-9),t))
  assert trace['conditioning_frames']==list(range(max(0,t-9),t+1))
  assert trace['current_observation_injected_after_prediction']==(spec['condition']!='native_clean')
 channels=gt.astype('float64')/255
 pink=(channels[...,0]-channels[...,1]>.10)&(channels[...,2]-channels[...,1]>.08)&(channels[...,0]>.35)
 den=np.count_nonzero(pink,axis=(1,2));num=np.count_nonzero(pink&mask,axis=(1,2));coverage=np.zeros(n);np.divide(num,den,out=coverage,where=den>0)
 err=np.square(pred.astype('float64')-channels);obs_err=np.square(pred.astype('float64')-obs.astype('float64')/255)
 expected=dict(mse_clean=err[1:].mean(),mse_observed_target=obs_err[1:].mean(),mse_outside_bar=err[1:,~mask].mean(),proxy_coverage_max=coverage.max(),proxy_coverage_mean=coverage.mean(),proxy_partial_frames=((coverage>0)&(coverage<.99)&(den>0)).sum(),proxy_full_frames=((coverage>=.99)&(den>0)).sum(),proxy_unknown_frames=(den==0).sum())
 for key,value in expected.items():
  delta=abs(float(value)-item[key]);maxdelta=max(maxdelta,delta);assert delta<1e-12,(spec['id'],key,delta);checks+=1
 with np.load(public/(spec['id']+'_diagnostics.npz')) as a:
  for key,value in [('source_frame_ids',np.arange(n)),('magenta_proxy_pixels',den),('proxy_occluded_fraction',coverage),('per_frame_mse_clean',err.mean((1,2,3))),('per_frame_mse_observed',obs_err.mean((1,2,3)))]:
   np.testing.assert_allclose(a[key],value,rtol=0,atol=1e-12);checks+=value.size
 with np.load(folder/'predictions.npz') as a,np.load(root/f"data/world_memory/iws_prepared/pusht/episode_{spec['episode']}/actions.npz") as b:
  for key in ['conditioning','timestamps','source_frame_ids']:
   expected_array=b['source_frames'][:n] if key=='source_frame_ids' else b[key][:n]
   assert np.array_equal(a[key],expected_array)
  assert np.isfinite(a['latents']).all()
 assert run['model']['checkpoint_sha256']==manifest['models']['checkpoints/best.ckpt']
 assert run['model']['config_sha256']==manifest['models']['.hydra/config.yaml']
 touch=np.flatnonzero(coverage>0)
 clean_p1=np.load(campaign/'runs'/f"episode{spec['episode']}_p1_clean"/'predicted_rgb.npy').astype('float64')
 clean_roi_error=np.square(clean_p1-channels)[1:,~mask].mean()
 rows.append(dict(matched_p1_clean_outside_bar_mse=float(clean_roi_error),outside_bar_paired_delta=float(expected['mse_outside_bar']-clean_roi_error),outside_bar_ratio=float(expected['mse_outside_bar']/clean_roi_error),id=spec['id'],late20_mse_clean=float(err[-20:].mean()),first_last_proxy_contact=touch[[0,-1]].tolist() if len(touch) else [],**{k:float(v) for k,v in expected.items()}))
for name,digest in manifest['models'].items():assert sha(root/'checkpoints/iws/pusht_cam1'/name)==digest
videos=[]
for item in report['rows']+report['overview_videos']:
 p=public/item['video'];assert sha(p)==item.get('video_sha256',item.get('sha256'))
 cap=cv2.VideoCapture(str(p));decoded=0
 while True:
  ok,frame=cap.read()
  if not ok:break
  assert np.isfinite(frame).all();decoded+=1
 cap.release();assert decoded==item['decoded_frames'];videos.append(dict(path=str(p.relative_to(root)),sha256=sha(p),decoded_frames=decoded))
result=dict(status='passed_partial_pusht_numeric_media_audit',report_path=str((public/'report.json').relative_to(root)),report_sha256=sha(public/'report.json'),manifest_sha256=sha(campaign/'manifest.json'),operation='Independent NumPy axis/channel implementation and scalar/array readback; exact raw inputs/actions/frame/time hashes; Slurm terminal states; full video decode',numeric_checks=checks,maximum_numeric_delta=maxdelta,rows=rows,videos=videos,slurm_terminal_stdout=sacct,auditor_sha256=sha(__file__))
(public/'audit.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k not in ['rows','videos']},indent=2))
