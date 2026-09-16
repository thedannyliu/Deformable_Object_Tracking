"""Build full-episode RGB audit inputs, fixed 640x360; preserve every decoded frame."""
import json,csv,hashlib
from pathlib import Path
import av,numpy as np
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1]
def main():
 selection=json.loads((ROOT/'data/droid_cloth_subset/selection.json').read_text())
 base=ROOT/'data/prepared';base.mkdir(exist_ok=True)
 tiles=[];manifest=[]
 for r in selection['episodes']:
  ep=ROOT/'data/droid_cloth_subset'/r['episode_id']
  meta=json.loads(next(ep.glob('metadata*.json')).read_text())
  # Fixed external camera 1 for every episode; never choose a camera using prediction quality.
  src=ep/'recordings/MP4'/f"{meta['ext1_cam_serial']}.mp4"
  clip='droid_'+r['episode_id'];out=base/clip;out.mkdir(exist_ok=True)
  frames=[];mapping=[]
  with av.open(str(src)) as c:
   s=c.streams.video[0]
   for i,f in enumerate(c.decode(s)):
    frames.append(f.reformat(width=640,height=360).to_ndarray(format='rgb24'))
    mapping.append({'frame_id':i,'source_frame_id':i,'source_pts':f.pts,'source_time_sec':float(f.pts*f.time_base)})
   original=[s.width,s.height];fps=float(s.average_rate)
  arr=np.stack(frames)
  assert np.all(np.diff([m['source_time_sec'] for m in mapping])>0)
  np.save(out/'rgb.npy',arr)
  with (out/'frame_mapping.csv').open('w') as f:
   w=csv.DictWriter(f,fieldnames=mapping[0].keys());w.writeheader();w.writerows(mapping)
  m={'clip_id':clip,'task':r['task'],'stratum':r['group'],'source_path':str(src.relative_to(ROOT)),
    'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'source_wh':original,'working_wh':[640,360],
    'frames':len(arr),'fps':fps,'fps_interpretation':'MP4 playback only; capture clock alignment unverified',
    'trajectory_alignment':'check results/droid_time_audit.json before assigning physical time or cross-camera correspondence',
    'camera':'ext1','scene_id':meta['scene_id'],'lab':r['lab'],
    'reference_status':'not_annotated','query_status':'not_selected','sampling':'all_decoded_frames; no temporal subsampling',
    'split':'exploratory_dev; not confirmatory held-out'}
  (out/'metadata.json').write_text(json.dumps(m,indent=2));manifest.append(m)
  for j in [0,len(arr)//3,2*len(arr)//3,len(arr)-1]:
   Image.fromarray(arr[j]).save(out/f'frame_{j:05d}.jpg')
   tiles.append((arr[j],clip+f' frame {j}'))
  print(clip,arr.shape,fps,flush=True)
 canvas=Image.new('RGB',(1280,len(manifest)*205),'white');d=ImageDraw.Draw(canvas)
 for i,(a,label) in enumerate(tiles):
  x=(i%4)*320;y=(i//4)*205;canvas.paste(Image.fromarray(a).resize((320,180)),(x,y));d.text((x,y+180),label.replace('droid_','')[:50],fill='black')
 canvas.save(ROOT/'results/droid_storyboard.jpg')
 (base/'manifest.json').write_text(json.dumps(manifest,indent=2))
if __name__=='__main__':main()
