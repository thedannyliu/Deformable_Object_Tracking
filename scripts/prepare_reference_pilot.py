"""Prepare user-selected cameras, contiguous native-rate clips, lossless annotation frames."""
import csv,hashlib,json
from pathlib import Path
import av,numpy as np,imageio.v2 as imageio
ROOT=Path(__file__).resolve().parents[1]
SPECS=[('unitree_right_ep000_20to28','data/unitree_fold_towel/videos/chunk-000/observation.images.cam_right_high/episode_000000.mp4',600,840,30,'Unitree：雙臂摺毛巾，episode 0，20–28 秒'),('aloha_high_ep000_5to10','data/aloha_static_towel/videos/observation.images.cam_high/chunk-000/file-000.mp4',250,500,50,'ALOHA：紙巾搬移，episode 0，5–10 秒')]
def main():
 specs=[]
 for clip,path,start,end,fps,title in SPECS:
  src=ROOT/path;out=ROOT/'data/reference_pilot'/clip;out.mkdir(parents=True,exist_ok=True);frames=[];mapping=[]
  with av.open(str(src)) as c:
   for i,f in enumerate(c.decode(video=0)):
    if i>=end:break
    if i<start:continue
    frames.append(f.to_ndarray(format='rgb24'));mapping.append({'frame_id':i-start,'source_frame_id':i,'source_pts':f.pts,'source_time_sec':float(f.pts*f.time_base)})
  assert len(frames)==end-start
  arr=np.stack(frames);np.save(out/'rgb.npy',arr)
  with (out/'frame_mapping.csv').open('w') as f:
   w=csv.DictWriter(f,fieldnames=list(mapping[0]));w.writeheader();w.writerows(mapping)
  meta={'clip_id':clip,'title':title,'source_path':path,'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'source_start_frame':start,'source_end_frame_exclusive':end,'working_wh':[arr.shape[2],arr.shape[1]],'frames':len(arr),'fps':fps,'sampling':'contiguous native frames, no resize or temporal decimation','reference_status':'unannotated','query_status':'human selection pending','split':'dev','sparse_stride_frames':fps//5,'query_protocol':'one common query frame selected by human; evaluate strictly after it','annotation_image_format':'lossless PNG decoded RGB'}
  (out/'metadata.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False));specs.append(meta)
  with imageio.get_writer(str(out/'preview.mp4'),fps=fps,codec='libx264',quality=8,macro_block_size=None) as w:
   for fr in arr:w.append_data(fr)
  print(clip,len(arr),flush=True)
 dest=ROOT/'data/reference_pilot/manifest.json';dest.write_text(json.dumps(specs,indent=2,ensure_ascii=False))
if __name__=='__main__':main()
