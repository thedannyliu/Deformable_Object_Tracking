"""Render the six evaluated DOT methods and sparse-reference CoW review videos."""
import argparse,json,subprocess,sys
from pathlib import Path
import av,cv2,numpy as np
def panel(image,gt,pred,visible,name,frame):
    H,W=image.shape[:2];scale=np.array([512/W,384/H]);canvas=np.zeros((424,512,3),np.uint8)
    canvas[40:]=cv2.resize(image[...,::-1],(512,384))
    cv2.putText(canvas,name,(8,16),cv2.FONT_HERSHEY_SIMPLEX,.43,(255,255,255),1)
    cv2.putText(canvas,f'Frame {frame}: GT green / pred red; hidden gray',(8,32),cv2.FONT_HERSHEY_SIMPLEX,.38,(255,255,255),1)
    for uv,pp,vis in zip(gt,pred,visible):
        for xy,color,radius in [(uv,(0,255,0) if vis else (130,130,130),3),(pp,(0,0,255) if vis else (180,180,180),2)]:
            p=xy*scale+[0,40]
            if np.isfinite(p).all() and 0<=p[0]<512 and 40<=p[1]<424:cv2.circle(canvas,tuple(np.rint(p).astype(int)),radius,color,1 if radius==3 else -1)
    return canvas

ROOT=Path(__file__).resolve().parents[1];out=ROOT/'results/phd_progress_20260917/assets';out.mkdir(parents=True,exist_ok=True)
p=argparse.ArgumentParser();p.add_argument('--six',action='store_true');a=p.parse_args()
if a.six:
    report=json.loads((ROOT/'results/common_metrics.json').read_text())
    for clip,spec in report['clips'].items():
        run=ROOT/f'results/review_20260917/{clip}/cowtracker'
        if (run/'overlay_manifest.json').exists():continue
        subprocess.run([sys.executable,str(ROOT/'scripts/compare_reference.py'),'--reference',str(ROOT/spec['reference']),'--run',str(run),'--clip',str(ROOT/spec['prepared'])],check=True)
else:
    methods=['official','tapip3d','spatracker_v2','cotracker3_online','alltracker','cowtracker']
    labels=['TrackDeform3D','TAPIP3D','SpatialTrackerV2: native 3D projection','CoTracker3 online: 2D','AllTracker: 2D','CoWTracker: 2D']
    for scene in ['C01','C05']:
        base=ROOT/f'results/3d_audit_phase2/dot/{scene}';rgb=np.load(base/'rgb.npy',mmap_mode='r');ref=np.load(base/'reference.npz');pred=[np.load(base/'stride1'/f'{m}_review_evaluated.npz')['tracks'] for m in methods];dest=out/f'{scene}_comparison_h264.mp4'
        with av.open(str(dest),'w') as output:
            stream=output.add_stream('libx264',rate=15);stream.width=1536;stream.height=848;stream.pix_fmt='yuv420p';stream.options={'crf':'22','preset':'medium'}
            for t,im in enumerate(rgb):
                panels=[panel(np.array(im),ref['gt_uv'][t],pp[t],ref['visible'][t],label,t) for pp,label in zip(pred,labels)]
                frame=np.concatenate([np.concatenate(panels[:3],1),np.concatenate(panels[3:],1)],0)
                avframe=av.VideoFrame.from_ndarray(frame,format='bgr24')
                for packet in stream.encode(avframe):output.mux(packet)
            for packet in stream.encode():output.mux(packet)
        cv2.imwrite(str(out/f'{scene}_comparison_last.jpg'),frame)
        with av.open(str(dest)) as check:assert sum(1 for _ in check.decode(video=0))==120
        (out/f'{scene}_video_manifest.json').write_text(json.dumps(dict(methods=methods,frames=120,playback_fps=15,source_fps_verified=False,gt_interpolation=False,point_count=36,scope='projected native 3D or native RGB 2D, independent of predicted visibility; not a 3D accuracy visualization'),indent=2))
        print(scene,120,dest.stat().st_size)
