from pathlib import Path
import json,hashlib,csv,shutil,subprocess
import numpy as np
import cv2
root=Path.cwd()
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
source=root/'results/world_memory/natural_codec_v1';d=read(source/'report.json');assert d['status']=='completed_codec_diagnostic' and len(d['cases'])==3
sid=d['slurm_job_id']+'.'+d['slurm_step_id'];cmd=['sacct','-n','-P','-j',sid,'--format=JobIDRaw,State,ExitCode,Elapsed'];p=subprocess.run(cmd,capture_output=True,text=True,check=True);assert any(s.startswith(sid+'|COMPLETED|0:0|') for s in p.stdout.splitlines())
out=root/'docs/experiments/2026-10-27-world-memory/natural_codec_v1';out.mkdir(exist_ok=False);(out/'media').mkdir();rows=[];proof=[];checks=0
assert sha(root/d['config']['checkpoint'])==d['config']['checkpoint_sha256']==d['model']['checkpoint_sha256']
for c in d['cases']:
 folder=Path(c['path']);original=Path(c['source']);assert sha(folder/'codec.npz')==c['codec_sha256'] and sha(original/'renders.npz')==c['source_sha256']
 with np.load(folder/'codec.npz') as a:target=a['observed_rgb'].copy();pred=a['reconstruction_rgb'].copy();frames=a['source_frame_ids'].copy()
 with np.load(original/'renders.npz') as a:np.testing.assert_array_equal(target,a['rgb_occluded']);object_mask=a['object_mask_occluded'].copy()
 assert np.array_equal(frames,np.arange(160));assert c['operation_counts'].get('encoder')==160 and c['operation_counts'].get('decoder')==480 and c['operation_counts'].get('dynamics',0)==0
 def orange(rgb):
  r,g,b=np.moveaxis(rgb.astype(float)/255,-1,0);return (r>.5)&(g>.2)&(g<.8)&(b<.3)&(r>1.15*g)
 r,g,b=np.moveaxis(pred.astype(float)/255,-1,0);blue=(b-r>.1)&(b-g>.08)
 for label,gt,estimate in [('object',object_mask,blue),('tool',orange(target),orange(pred))]:
  area=gt.sum((1,2));pred_area=estimate.sum((1,2));union=(gt|estimate).sum((1,2));overlap=(gt&estimate).sum((1,2));iou=np.full(160,np.nan);iou[union>0]=overlap[union>0]/union[union>0]
  stored=c['per_frame'][label];np.testing.assert_array_equal(area,stored['target_pixels']);np.testing.assert_array_equal(pred_area,stored['predicted_pixels']);np.testing.assert_allclose(iou,np.array([np.nan if x is None else x for x in stored['iou']]),rtol=0,atol=1e-15,equal_nan=True)
  eligible=area>=d['config']['minimum_target_pixels'];np.testing.assert_array_equal(eligible,stored['eligible']);checks+=160*4
  s=c['summary'][label];mean=float(iou[eligible].mean()) if eligible.any() else None;assert mean==s['mean_iou'];absent=area==0;false=float(pred_area[absent].mean()) if absent.any() else None;assert false==s['mean_absent_false_positive_pixels']
  rows.append(dict(seed=c['seed'],target=label,eligible_frames=int(eligible.sum()),mean_iou=mean,absent_GT_frames=int(absent.sum()),mean_absent_false_positive_pixels=false))
 mse=float((((pred.astype(float)-target)/255)**2).mean());assert abs(mse-c['rgb_mse'])<1e-15
 video=folder/'comparison.mp4';assert sha(video)==c['video']['sha256'];cap=cv2.VideoCapture(str(video));count=0
 while True:
  ok,_=cap.read()
  if not ok:break
  count+=1
 cap.release();assert count==160
 dest=out/'media'/f'seed{c["seed"]}.mp4';shutil.copyfile(video,dest);proof.append(dict(seed=c['seed'],source_sha256=c['source_sha256'],codec_sha256=c['codec_sha256'],video=str(dest.relative_to(root)),video_sha256=sha(dest)))
passed=bool(all(r['mean_iou'] is not None and r['mean_iou']>=d['config']['minimum_per_source_iou'] for r in rows) and all(np.mean([r['mean_iou'] for r in rows if r['target']==label])>=d['config']['minimum_macro_iou'] for label in ['object','tool']))
assert passed==d['development_gate_passed']
with (out/'summary.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
shutil.copyfile(Path(__file__),out/'audit_operator.py');shutil.copyfile(source/'report.json',out/'primary_report.json')
report=dict(status='passed_independent_codec_readback',development_gate_passed=passed,cases=proof,per_frame_scalar_checks=checks,summary_sha256=sha(out/'summary.csv'),operator_sha256=sha(__file__),primary_report_sha256=sha(source/'report.json'),actual_slurm_command=cmd,actual_slurm_stdout=p.stdout,scope='Privileged current-RGB reconstruction, no dynamics executed. Failure of declared color-IoU gate does not prove encoder lacks physical-state information. All3sources retained, no source/frame tuning.')
(out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
