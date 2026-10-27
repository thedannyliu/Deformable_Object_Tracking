from pathlib import Path
import json,hashlib,subprocess
import numpy as np
import cv2
root=Path.cwd();campaign=root/'results/world_memory/pusht_partial_codec_v1';public=root/'docs/experiments/2026-10-27-world-memory/pusht_partial_codec_v1'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
manifest=json.loads((campaign/'manifest.json').read_text());report=json.loads((public/'report.json').read_text());assert report['status']=='completed_codec_diagnostics'
parent=(root/manifest['config']['parent_manifest']).parent
steps=json.loads((campaign/'slurm_steps.json').read_text());assert steps['status']=='completed' and all(s['exit_code']==0 for s in steps['steps'])
sacct=subprocess.check_output(['sacct','-j','6626698.20,6626706.30','--format=JobID,State,ExitCode,Elapsed','-n','-P'],text=True)
assert all(any(line.startswith(step+'|COMPLETED|0:0|') for line in sacct.splitlines()) for step in ['6626698.20','6626706.30'])
checks=0;maxdelta=0.;zero_checks=[];scalars=[];allmethods=['current_AE_privileged','previous_AE_persistence','raw_previous_persistence','IWS_P1_cached']
for spec in manifest['cases']:
 folder=campaign/'runs'/spec['id'];n=spec['frames'];run=json.loads((folder/'run.json').read_text());complete=json.loads((folder/'completion.json').read_text());assert complete['status']=='completed'
 assert all(sha(folder/k)==h for k,h in complete['artifacts'].items())
 counts=run['operation_counts'];assert counts['encoder']==n and counts['decoder']==3*(2*n-1) and counts.get('dynamics',0)==0
 parent_case=parent/'runs'/spec['id'];parent_run=json.loads((parent_case/'run.json').read_text())
 for k in ['checkpoint_sha256','config_sha256','effective_algorithm','precision','gpu','attention_backend']:assert run['model'][k]==parent_run['model'][k]
 for k,h in manifest['parent_inputs'][spec['id']].items():
  p=parent_case/'completion.json' if k=='completion_sha256' else parent_case/k
  assert sha(p)==h
 gt=np.load(root/f"data/world_memory/iws_prepared/pusht/episode_{spec['episode']}/rgb.npy")[:n].astype(float)/255
 obs=np.load(parent_case/'observed_rgb.npy').astype(float)/255;ae=np.load(folder/'current_AE.npy');previous=np.load(folder/'previous_AE.npy');p1=np.load(parent_case/'predicted_rgb.npy')
 assert np.array_equal(ae[0],p1[0]),'Frame0 AE must exactly reproduce original matched hardware/RNG initialization'
 with np.load(folder/'latents.npz') as a,np.load(parent_case/'predictions.npz') as b:
  assert np.array_equal(a['latents'][0],b['latents'][0])
  assert np.array_equal(a['current_source_frame_ids'],np.arange(n))
  assert np.array_equal(a['persistence_input_frame_ids'],np.arange(n-1)) and np.array_equal(a['persistence_target_frame_ids'],np.arange(1,n))
  assert np.array_equal(a['source_timestamps'],b['timestamps'])
 zero_checks.append(dict(id=spec['id'],AE_frame0_exact_parent=True,latent_frame0_exact_parent=True,no_dynamics=True))
 values=dict(zip(allmethods,[ae[1:],previous,obs[:-1],p1[1:]]))
 clean_id=f"episode{spec['episode']}_p1_clean";clean_folder=campaign/'runs'/clean_id
 clean=dict(zip(allmethods,[np.load(clean_folder/'current_AE.npy')[1:],np.load(clean_folder/'previous_AE.npy'),gt[:-1],np.load(parent/'runs'/clean_id/'predicted_rgb.npy')[1:]]))
 mask=np.zeros((128,128),bool)
 if spec['bounds_y']:mask[slice(*spec['bounds_y'])]=True
 assert np.array_equal(obs[:,~mask],gt[:,~mask])
 if mask.any():assert not obs[:,mask].any()
 with np.load(public/(spec['id']+'_diagnostics.npz')) as d:
  np.testing.assert_array_equal(d['source_frame_ids'],np.arange(1,n));checks+=n-1
  for method,images in values.items():
   assert images.shape==gt[1:].shape and np.isfinite(images).all()
   error=np.square(images.astype(float)-gt[1:]);outside=error[:,~mask].mean(axis=(1,2));baseline=np.square(clean[method].astype(float)-gt[1:])[:,~mask].mean(axis=(1,2))
   obs_error=np.square(images.astype(float)-obs[1:]).mean(axis=(1,2,3))
   for suffix,value in [('outside_mse',outside),('matched_clean_outside_mse',baseline),('observed_target_mse',obs_error)]:
    np.testing.assert_allclose(d[method+'_'+suffix],value,rtol=0,atol=1e-12);checks+=len(value)
   expected=dict(outside_mse=outside.mean(),matched_clean_outside_mse=baseline.mean(),outside_ratio=outside.mean()/baseline.mean(),clean_all_mse=error.mean(),observed_target_mse=obs_error.mean())
   row=next(r for r in report['rows'] if r['id']==spec['id'] and r['method']==method)
   for k,value in expected.items():
    delta=abs(row[k]-float(value));assert delta<1e-12,(spec['id'],method,k,delta);maxdelta=max(maxdelta,delta);checks+=1
   assert row['frames']==n-1 and row['privileged']==(method=='current_AE_privileged')
   scalars.append(dict(id=spec['id'],method=method,**{k:float(v) for k,v in expected.items()}))
   if method=='raw_previous_persistence':assert np.array_equal(outside,baseline)
videos=[]
for video in report['videos']:
 p=public/video['video'];assert sha(p)==video['sha256'];cap=cv2.VideoCapture(str(p));decoded=0
 while True:
  ok,frame=cap.read()
  if not ok:break
  assert frame.shape[:2]==(440,1536);decoded+=1
 cap.release();assert decoded==video['frames'];videos.append(dict(path=str(p.relative_to(root)),sha256=sha(p),decoded_frames=decoded))
result=dict(status='passed_independent_partial_codec_audit',report_path=str((public/'report.json').relative_to(root)),report_sha256=sha(public/'report.json'),manifest_sha256=sha(campaign/'manifest.json'),numeric_checks=checks,maximum_numeric_delta=maxdelta,initialization_checks=zero_checks,rows=scalars,videos=videos,slurm_terminal_stdout=sacct,auditor_sha256=sha(__file__),scope=manifest['config']['scope'])
(public/'audit.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k not in ['rows','videos','initialization_checks']},indent=2))
