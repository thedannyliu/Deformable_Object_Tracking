"""Six-method videos with corrected SpatialTracker predictions from the L40S replay."""
from pathlib import Path
import json,cv2,av,numpy as np
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results/phd_progress_20260917_english/assets';OUT.mkdir(parents=True,exist_ok=True)
methods=['official','tapip3d','spatracker_v2','cotracker3_online','alltracker','cowtracker'];labels=['TrackDeform3D (3D, CPU)','TAPIP3D (3D)','SpatialTrackerV2 (3D, corrected attention)','CoTracker3 (2D)','AllTracker (2D)','CoWTracker (2D)']
for sc in ['C01','C05']:
 base=ROOT/f'results/3d_audit_phase2/dot/{sc}';ref=np.load(base/'reference.npz');rgb=np.load(base/'rgb.npy',mmap_mode='r');pred=[]
 for m in methods:
  path=ROOT/f'results/l40s_spatial_corrected_20260917/{sc}/stride1/repeat0/predictions.npz' if m=='spatracker_v2' else ROOT/f'results/l40s_comparison_20260917/{sc}/stride1/{m}/repeat0/predictions.npz'
  pred.append(np.load(path)['tracks'])
 dest=OUT/f'{sc}_comparison_h264.mp4'
 with av.open(str(dest),'w') as output:
  stream=output.add_stream('libx264',rate=15);stream.width=1536;stream.height=848;stream.pix_fmt='yuv420p';stream.options={'crf':'22','preset':'medium'}
  for t,im in enumerate(rgb):
   panels=[];scale=np.array([512/im.shape[1],384/im.shape[0]])
   for pp,label in zip(pred,labels):
    panel=np.zeros((424,512,3),np.uint8);panel[40:]=cv2.resize(im[...,::-1],(512,384));cv2.putText(panel,label,(8,16),cv2.FONT_HERSHEY_SIMPLEX,.43,(255,255,255),1);cv2.putText(panel,f'Frame {t}: GT green / pred red; hidden gray',(8,32),cv2.FONT_HERSHEY_SIMPLEX,.38,(255,255,255),1)
    for gt,pr,vis in zip(ref['gt_uv'][t],pp[t],ref['visible'][t]):
     for pt,co,rr in [(gt,(0,255,0) if vis else (130,130,130),3),(pr,(0,0,255) if vis else (180,180,180),2)]:
      xy=pt*scale+[0,40]
      if np.isfinite(xy).all() and 0<=xy[0]<512 and 40<=xy[1]<424:cv2.circle(panel,tuple(np.rint(xy).astype(int)),rr,co,1 if rr==3 else -1)
    panels.append(panel)
   frame=np.concatenate([np.concatenate(panels[:3],1),np.concatenate(panels[3:],1)],0)
   for packet in stream.encode(av.VideoFrame.from_ndarray(frame,format='bgr24')):output.mux(packet)
  for packet in stream.encode():output.mux(packet)
 cv2.imwrite(str(OUT/f'{sc}_comparison_last.jpg'),frame)
 with av.open(str(dest)) as inp:assert sum(1 for _ in inp.decode(video=0))==120
 print(sc,'validated 120 frames')
