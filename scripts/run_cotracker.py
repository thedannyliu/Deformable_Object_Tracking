"""Frozen official CoTracker3 offline inference on a prepared RGB clip.
Query JSON is t,x,y in working pixels. Outputs are predictions, never reference.
"""
import argparse,json,time,hashlib,subprocess,sys,os
from pathlib import Path
import numpy as np,torch,cv2,imageio.v2 as imageio
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'external/co-tracker'))
from cotracker.predictor import CoTrackerPredictor

def main():
 p=argparse.ArgumentParser();p.add_argument('--clip',required=True);p.add_argument('--queries',required=True);p.add_argument('--output',required=True);p.add_argument('--max-frames',type=int);a=p.parse_args()
 out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
 source=Path(a.clip);rgb=np.load(source/'rgb.npy',mmap_mode='r');qs=json.loads(Path(a.queries).read_text())
 video=rgb[:a.max_frames] if a.max_frames else rgb
 input_meta=json.loads((source/'metadata.json').read_text())
 for q in qs:
  if 'clip_id' in q:assert q['clip_id']==input_meta['clip_id'],'queries belong to a different clip'
  if 'protocol_id' in q:assert q['protocol_id']==input_meta.get('protocol_id'),'queries use a different clip protocol'
  if 'source_sha256' in q:assert q['source_sha256']==input_meta['source_sha256'],'query source hash mismatch'
 queries=np.array([[q['frame_id'],q['x'],q['y']] for q in qs],np.float32)
 assert len(queries)>0 and np.all(queries[:,0]<len(video))
 torch.manual_seed(0);np.random.seed(0);torch.set_num_threads(8)
 model=CoTrackerPredictor(checkpoint=str(ROOT/'checkpoints/scaled_offline.pth'),offline=True).cuda().eval()
 tensor=torch.from_numpy(np.array(video)).permute(0,3,1,2)[None].float().cuda()
 torch.cuda.reset_peak_memory_stats();torch.cuda.synchronize();start=time.perf_counter()
 with torch.inference_mode():tracks,visible=model(tensor,queries=torch.from_numpy(queries)[None].cuda(),backward_tracking=False)
 torch.cuda.synchronize();elapsed=time.perf_counter()-start
 tracks=tracks[0].cpu().numpy();visible=visible[0].cpu().numpy()
 np.savez_compressed(out/'predictions.npz',tracks=tracks,visible=visible,queries=queries,point_ids=np.array([q['point_id'] for q in qs]))
 meta={'model':'CoTracker3 scaled offline','repo_commit':subprocess.check_output(['git','-C',str(ROOT/'external/co-tracker'),'rev-parse','HEAD'],text=True).strip(),
 'checkpoint_sha256':hashlib.sha256((ROOT/'checkpoints/scaled_offline.pth').read_bytes()).hexdigest(),
 'query_sha256':hashlib.sha256(Path(a.queries).read_bytes()).hexdigest(),'input_metadata':json.loads((source/'metadata.json').read_text()),
 'frames_run':len(video),'query_count':len(qs),'query_mode':'joint user queries plus official 6x6 support grid; exploratory audit, not independent-query TAP-Vid benchmark',
 'input_wh':[video.shape[2],video.shape[1]],'internal_hw':list(model.interp_shape),'visibility_threshold':0.9,
 'gpu':torch.cuda.get_device_name(),'torch':torch.__version__,'seed':0,'wall_seconds':elapsed,'peak_gpu_allocated_gib':torch.cuda.max_memory_allocated()/2**30,
 'slurm_job_id':os.environ.get('SLURM_JOB_ID'),'accuracy_status':'not_scored_without_independent_reference',
 'overlay_fps':15,'overlay_timing':'visualization at 15 decoded frames/sec; not verified physical time'}
 (out/'run.json').write_text(json.dumps(meta,indent=2));(out/'queries.json').write_text(json.dumps(qs,indent=2))
 with imageio.get_writer(str(out/'overlay.mp4'),fps=15,codec='libx264',quality=8,macro_block_size=None) as w:
  for t,frame in enumerate(video):
   im=np.array(frame);cv2.rectangle(im,(0,0),(im.shape[1],27),(0,0,0),-1)
   cv2.putText(im,f'CoTracker3 prediction | frame {t} | no human GT',(6,18),cv2.FONT_HERSHEY_SIMPLEX,.48,(255,255,255),1)
   for j,q in enumerate(qs):
    if t<q['frame_id'] or not np.isfinite(tracks[t,j]).all():continue
    xy=tuple(np.rint(tracks[t,j]).astype(int));color=(255,0,255) if visible[t,j] else (130,130,130)
    if visible[t,j]:cv2.circle(im,xy,4,color,-1)
    else:cv2.drawMarker(im,xy,color,cv2.MARKER_TILTED_CROSS,7,1)
    cv2.putText(im,q['point_id'],(xy[0]+5,xy[1]-5),cv2.FONT_HERSHEY_SIMPLEX,.35,color,1)
    tail=tracks[max(q['frame_id'],t-10):t+1,j];vis=visible[max(q['frame_id'],t-10):t+1,j]
    for k in range(1,len(tail)):
     if vis[k-1] and vis[k] and np.isfinite(tail[k-1:k+1]).all():cv2.line(im,tuple(tail[k-1].astype(int)),tuple(tail[k].astype(int)),color,1)
   w.append_data(im)
 print(json.dumps(meta,indent=2),flush=True)
if __name__=='__main__':main()
