import json
from pathlib import Path
import av,numpy as np,pyarrow.parquet as pq
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1]
def main():
 base=ROOT/'data/unitree_fold_towel';manifest=json.loads((base/'download_manifest.json').read_text());rows=[];tiles=[]
 for ep in manifest['episodes']:
  table=pq.read_table(base/f'data/chunk-000/episode_{ep:06d}.parquet');ts=table['timestamp'].to_numpy();n=table.num_rows
  for cam in ['cam_left_high','cam_right_high','cam_left_wrist','cam_right_wrist']:
   p=base/f'videos/chunk-000/observation.images.{cam}/episode_{ep:06d}.mp4';times=[]
   with av.open(str(p)) as c:
    s=c.streams.video[0];fps=float(s.average_rate)
    for i,f in enumerate(c.decode(s)):
     times.append(float(f.pts*f.time_base))
     if cam=='cam_left_high' and i in [0,n//3,2*n//3,n-1]:tiles.append((f.to_ndarray(format='rgb24'),f'G1 episode {ep} frame {i}'))
    wh=[s.width,s.height]
   rows.append({'episode':ep,'camera':cam,'path':str(p.relative_to(ROOT)),'decoded_frames':len(times),'parquet_rows':n,'fps':fps,'wh':wh,'pts_duration_sec':times[-1]-times[0],'parquet_duration_sec':float(ts[-1]-ts[0]),'max_pts_timestamp_difference_sec':float(np.max(np.abs(np.array(times)-ts))) if len(times)==n else None})
 canvas=Image.new('RGB',(1280,4*265),'white');d=ImageDraw.Draw(canvas)
 for i,(im,label) in enumerate(tiles):
  x=(i%4)*320;y=(i//4)*265;canvas.paste(Image.fromarray(im).resize((320,240)),(x,y));d.text((x,y+240),label,fill='black')
 canvas.save(ROOT/'results/unitree_storyboard.jpg');(ROOT/'results/unitree_media_audit.json').write_text(json.dumps(rows,indent=2));print(json.dumps(rows,indent=2))
if __name__=='__main__':main()
