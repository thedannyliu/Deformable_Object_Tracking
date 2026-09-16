"""Two-clip evaluator calibration using official human-reviewed RoboTAP tracks.
Not a cloth benchmark. Each official query is inferred separately with support grid.
"""
import sys,json,pickle,time,hashlib,subprocess,os
from pathlib import Path
import numpy as np,torch,cv2,imageio.v2 as imageio
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'external/co-tracker'))
from cotracker.predictor import CoTrackerPredictor
from metrics import evaluate
NAMES=['plush5-robot0_camera1_rgb_img','gear_v2_9-basket_front_right_rgb_img-0']
def main():
 out=ROOT/'results/robotap_pilot';out.mkdir(exist_ok=True)
 with (ROOT/'data/robotap/robotap_split0.pkl').open('rb') as f:d=pickle.load(f)
 selected={n:d[n] for n in NAMES};del d
 torch.manual_seed(0);torch.set_num_threads(8)
 model=CoTrackerPredictor(checkpoint=str(ROOT/'checkpoints/scaled_offline.pth'),offline=True).cuda().eval();results=[]
 for name,v in selected.items():
  rgb=np.asarray(v['video']);gt=np.asarray(v['points']);vis=~v['occluded'];T,H,W,_=rgb.shape
  # Predetermined first 8 annotation IDs; no performance or visibility-quality selection.
  ids=np.arange(min(8,len(gt)));gt=gt[ids].transpose(1,0,2)*[W,H];vis=vis[ids].T
  assert vis.any(axis=0).all()
  q=vis.argmax(axis=0);queries=np.stack([q,gt[q,np.arange(len(ids)),0],gt[q,np.arange(len(ids)),1]],-1).astype(np.float32)
  video=torch.tensor(rgb).permute(0,3,1,2)[None].float().cuda();tracks=[];visible=[]
  torch.cuda.reset_peak_memory_stats();torch.cuda.synchronize();start=time.perf_counter()
  for query in queries:
   with torch.inference_mode():p,pv=model(video,queries=torch.from_numpy(query)[None,None].cuda())
   tracks.append(p[0,:,0].cpu().numpy());visible.append(pv[0,:,0].cpu().numpy())
  torch.cuda.synchronize();elapsed=time.perf_counter()-start
  pred=np.stack(tracks,1);pv=np.stack(visible,1);r=evaluate(gt,vis,pred,pv,q,W,H)
  r.update({'clip_id':name,'frames':T,'queries':len(ids),'point_ids':ids.tolist(),'point_roles':'mixed official points; object-only roles not annotated',
   'source':'official RoboTAP split0','category':'plush nonrigid' if name.startswith('plush') else 'rigid manipulation',
   'protocol':'first-visible, all frames, first 8 annotation IDs, independent query calls; partial calibration subset, not official full benchmark score',
   'input_wh':[W,H],'internal_hw':list(model.interp_shape),'wall_seconds':elapsed,'peak_gpu_gib':torch.cuda.max_memory_allocated()/2**30,
   'repo_commit':subprocess.check_output(['git','-C',str(ROOT/'external/co-tracker'),'rev-parse','HEAD'],text=True).strip(),
   'checkpoint_sha256':hashlib.sha256((ROOT/'checkpoints/scaled_offline.pth').read_bytes()).hexdigest(),
   'gpu':torch.cuda.get_device_name(),'torch':torch.__version__,'seed':0,'visibility_threshold':.9,'slurm_job_id':os.environ.get('SLURM_JOB_ID')})
  folder=out/name;folder.mkdir(exist_ok=True)
  np.savez_compressed(folder/'tracks.npz',gt=gt,gt_visible=vis,tracks=pred,visible=pv,queries=queries,point_ids=ids)
  (folder/'metrics.json').write_text(json.dumps(r,indent=2))
  with imageio.get_writer(str(folder/'overlay.mp4'),fps=15,codec='libx264',quality=8,macro_block_size=None) as writer:
   for t,fr in enumerate(rgb):
    im=fr.copy();cv2.rectangle(im,(0,0),(W,24),(0,0,0),-1);cv2.putText(im,f'frame {t}: green reference; magenta prediction',(3,15),cv2.FONT_HERSHEY_SIMPLEX,.35,(255,255,255),1)
    for j in range(len(ids)):
     if t<q[j]:continue
     xy=tuple(np.rint(pred[t,j]).astype(int))
     if pv[t,j]:cv2.circle(im,xy,3,(255,0,255),-1)
     if vis[t,j]:
      ref=tuple(np.rint(gt[t,j]).astype(int));cv2.circle(im,ref,5,(0,255,0),1);cv2.line(im,xy,ref,(255,200,0),1)
    writer.append_data(im)
  results.append(r);(out/'summary.json').write_text(json.dumps(results,indent=2));print(name,r['delta_avg'],r['average_jaccard'],elapsed,flush=True)
  del video;torch.cuda.empty_cache()
if __name__=='__main__':main()
