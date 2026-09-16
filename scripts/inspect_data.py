"""Inspect downloaded sources; no tracker-derived selection or reference."""
import json,pickle
from pathlib import Path
import numpy as np,av
from PIL import Image,ImageDraw
import pyarrow.parquet as pq
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'results/data_inspection';OUT.mkdir(parents=True,exist_ok=True)
def sheet(tiles,path,cols=5):
 w,h=320,270; canvas=Image.new('RGB',(cols*w,((len(tiles)+cols-1)//cols)*h),'white');d=ImageDraw.Draw(canvas)
 for i,(im,label) in enumerate(tiles):
  x,y=(i%cols)*w,(i//cols)*h;im=Image.fromarray(im);im.thumbnail((320,240));canvas.paste(im,(x,y));d.text((x+3,y+240),label[:90],fill='black')
 canvas.save(path)
def main():
 with (ROOT/'data/robotap/robotap_split0.pkl').open('rb') as f: data=pickle.load(f)
 rows=[];tiles=[]
 for name,v in data.items():
  video=v['video'];rows.append({'name':name,'shape':list(video.shape),'points':int(v['points'].shape[0]),'occlusion_fraction':float(v['occluded'].mean())})
  tiles.append((video[len(video)//2],name))
 (OUT/'robotap_inventory.json').write_text(json.dumps(rows,indent=2));sheet(tiles,OUT/'robotap_split0.jpg')
 print('robotap',len(rows),rows[:3],flush=True)
 del data
 rows=[];tiles=[]
 for p in sorted((ROOT/'data/droid_cloth_subset').glob('*/recordings/MP4/*.mp4')):
  with av.open(str(p)) as c:
   s=c.streams.video[0];frames=[];times=[]
   for f in c.decode(s):
    times.append(float(f.pts*f.time_base));
    if len(times)==1:frames.append(f.to_ndarray(format='rgb24'))
   rows.append({'path':str(p.relative_to(ROOT)),'frames':len(times),'width':s.width,'height':s.height,'duration_pts':times[-1]-times[0],'avg_rate':str(s.average_rate),'monotonic':bool(np.all(np.diff(times)>0))})
   tiles.append((frames[0],p.parts[-4]+'\n'+p.stem))
 (OUT/'droid_inventory.json').write_text(json.dumps(rows,indent=2));sheet(tiles,OUT/'droid_firstframes.jpg',cols=3)
 print('droid',len(rows),flush=True)
 p=ROOT/'data/aloha_static_towel/videos/observation.images.cam_high/chunk-000/file-000.mp4'
 tiles=[]
 with av.open(str(p)) as c:
  for i,f in enumerate(c.decode(video=0)):
   if i in [0,100,200,300,400]:tiles.append((f.to_ndarray(format='rgb24'),f'ALOHA episode0 frame{i}'))
   if i>=499:break
 sheet(tiles,OUT/'aloha_ep0.jpg');print('aloha ready',flush=True)
if __name__=='__main__':main()
