from pathlib import Path
import json,subprocess,hashlib
import numpy as np
import cv2
root=Path.cwd().resolve();output=root/'docs/experiments/2026-10-27-world-memory/pusht_partial_timeline_v2';output.mkdir(exist_ok=False)
ffmpeg=root/'.venv/lib/python3.10/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v7.0.2'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
items=[]
for condition in ['clean','narrow','medium','wide']:
 name='episode4_p1_'+condition;source=root/'results/world_memory/pusht_partial_v1/runs'/name;complete=json.loads((source/'completion.json').read_text())
 assert complete['status']=='completed' and all(sha(source/k)==v for k,v in complete['artifacts'].items())
 observed=np.load(source/'observed_rgb.npy');predicted=np.load(source/'predicted_rgb.npy');reference=np.load(root/'data/world_memory/iws_prepared/pusht/episode_4/rgb.npy')
 with np.load(source/'predictions.npz') as a:timestamps=a['timestamps'].copy();assert np.array_equal(a['source_frame_ids'],np.arange(200))
 assert observed.shape==predicted.shape==reference.shape==(200,128,128,3)
 path=output/(name+'_causal.mp4');command=[str(ffmpeg),'-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1536x468','-r','10','-i','-','-an','-c:v','libx264','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart',str(path)]
 process=subprocess.Popen(command,stdin=subprocess.PIPE);timeline=[]
 for t in range(1,200):
  ids=list(range(max(0,t-9),t));past=np.full((384,384,3),225,np.uint8)
  for j,i in enumerate(ids,9-len(ids)):
   x=j%3*128;y=j//3*128;tile=observed[i].copy();cv2.rectangle(tile,(0,0),(127,17),(245,245,245),-1);cv2.putText(tile,f'INPUT f{i}',(3,13),cv2.FONT_HERSHEY_SIMPLEX,.4,(20,20,20),1);past[y:y+128,x:x+128]=tile
  canvas=np.full((468,1536,3),248,np.uint8)
  panels=[past,np.clip(predicted[t]*255,0,255).astype(np.uint8),reference[t],observed[t]]
  titles=[f'INPUT: real RGB f{ids[0]}..f{ids[-1]}',f'OUTPUT: predict f{t}',f'GT f{t}: comparison only',f'OBS f{t}: injected AFTER output']
  for col,(panel,title) in enumerate(zip(panels,titles)):
   x=col*384;canvas[30:414,x:x+384]=cv2.resize(panel,(384,384),interpolation=cv2.INTER_NEAREST);cv2.putText(canvas,title,(x+5,20),cv2.FONT_HERSHEY_SIMPLEX,.43,(15,35,45),1)
  line=f'P1 / {condition} / source t={timestamps[t]-timestamps[0]:.2f}s: past RGB <=f{t-1} + actions f{ids[0]}..f{t} -> predict f{t}; then observe f{t}.'
  cv2.putText(canvas,line,(6,436),cv2.FONT_HERSHEY_SIMPLEX,.43,(15,35,45),1)
  cv2.putText(canvas,'Frozen official PushT weights. No output mask. Frame0 initialization omitted. Same predictions as v1.',(6,456),cv2.FONT_HERSHEY_SIMPLEX,.43,(15,35,45),1)
  process.stdin.write(canvas.tobytes());timeline.append(dict(output_frame=t,input_RGB_frames=ids,conditioning_frames=list(range(ids[0],t+1)),observation_arrives_after_prediction=t))
  if t==100:cv2.imwrite(str(output/(name+'_f100.png')),cv2.cvtColor(canvas,cv2.COLOR_RGB2BGR))
 process.stdin.close();assert process.wait()==0
 cap=cv2.VideoCapture(str(path));count=0
 while True:
  ok,frame=cap.read()
  if not ok:break
  assert frame.shape[:2]==(468,1536);count+=1
 cap.release();assert count==199
 items.append(dict(condition=condition,video=path.name,sha256=sha(path),frames=199,input_source_sha256=sha(source/'observed_rgb.npy'),prediction_source_sha256=sha(source/'predicted_rgb.npy'),timeline=timeline))
 print('TIMELINE VIDEO',condition,count,flush=True)
(output/'report.json').write_text(json.dumps(dict(status='completed_timeline_visualization',scope='Saved P1 predictions only; no new inference or changed pixels in source arrays. History labels are display overlays.',items=items,operator_sha256=sha(Path(__file__))),indent=2)+'\n')
