"""Render saved LSFOdyssey predictions with independent GT; no inference."""
import json
import argparse
from pathlib import Path
import cv2
import numpy as np
import plotly.graph_objects as go
ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--force',action='store_true');args=parser.parse_args()
    for completed in sorted((ROOT/'results/3d_audit/lsfodyssey').glob('*/*/metrics.json')):
        out=completed.parent
        if not args.force and (out/'comparison_2d.mp4').exists() and (out/'trajectories_3d.html').exists():continue
        rgb=np.load(out/'clip/rgb.npy',mmap_mode='r');gt=np.load(out/'clip/gt.npz');meta=json.loads((out/'clip/metadata.json').read_text())
        methods={name:np.load(out/name/'predictions.npz') for name in ['alltracker','tapip3d_estimated','tapip3d_reference']}
        ids=np.unique(np.linspace(0,gt['uv'].shape[1]-1,min(32,gt['uv'].shape[1])).astype(int))
        W,H=meta['working_wh'];scale=np.array([640/W,360/H]);video=cv2.VideoWriter(str(out/'comparison_2d.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),meta['fps'],(1920,400))
        assert video.isOpened()
        for t,image in enumerate(rgb):
            panels=[]
            for name,pred in methods.items():
                panel=np.zeros((400,640,3),np.uint8);panel[40:]=cv2.resize(cv2.cvtColor(np.array(image),cv2.COLOR_RGB2BGR),(640,360))
                cv2.putText(panel,name,(8,16),cv2.FONT_HERSHEY_SIMPLEX,.5,(255,255,255),1)
                cv2.putText(panel,f'frame {t}: visible GT green / pred red; hidden pred gray',(8,33),cv2.FONT_HERSHEY_SIMPLEX,.4,(255,255,255),1)
                for j in ids:
                    if gt['visible'][t,j] and gt['valid'][t,j]:
                        xy=gt['uv'][t,j]*scale+[0,40];cv2.circle(panel,tuple(np.rint(xy).astype(int)),4,(0,255,0),1)
                    xy=pred['tracks'][t,j]*scale+[0,40]
                    if np.isfinite(xy).all() and 0<=xy[0]<640 and 40<=xy[1]<400:cv2.circle(panel,tuple(np.rint(xy).astype(int)),2,(0,0,255) if gt['visible'][t,j] and gt['valid'][t,j] else (150,150,150),-1)
                panels.append(panel)
            frame=np.concatenate(panels,axis=1);video.write(frame)
            if t==len(rgb)-1:cv2.imwrite(str(out/'comparison_last_frame.jpg'),frame)
        video.release()
        fig=go.Figure()
        traces={'GT':gt['xyz'],'TAPIP3D estimated':methods['tapip3d_estimated']['coords_world'],'TAPIP3D reference':methods['tapip3d_reference']['coords_world'],
                'AllTracker estimated lift':np.load(out/'alltracker_estimated_lifted.npz')['coords_world'],
                'AllTracker reference lift':np.load(out/'alltracker_reference_lifted.npz')['coords_world']}
        for (name,xyz),color in zip(traces.items(),['green','orange','red','blue','purple']):
            pts=[]
            for j in ids[:16]:pts.extend(xyz[:,j].tolist()+[[None,None,None]])
            fig.add_trace(go.Scatter3d(x=[p[0] for p in pts],y=[p[1] for p in pts],z=[p[2] for p in pts],mode='lines',name=name,line=dict(color=color,width=3)))
        fig.update_layout(title=f'{meta["clip_id"]}: 16 displayed trajectories; world coordinates in dataset units',scene=dict(aspectmode='data'))
        fig.write_html(out/'trajectories_3d.html',include_plotlyjs=True)
        (out/'overlay_manifest.json').write_text(json.dumps(dict(displayed_query_indices=ids.tolist(),scored_queries=gt['uv'].shape[1],frames=len(rgb),fps=meta['fps'],gt_source='dataset tracks; no interpolation',prediction_display='all finite in-image predictions, independent of predicted visibility'),indent=2))
        print('Rendered',out,flush=True)
    report=json.loads((ROOT/'results/common_metrics.json').read_text())
    for clip in report['clips']:
        target=ROOT/'results/3d_audit/six_clip_lifting'/clip/'comparison_3d.html'
        if target.exists() and not args.force:continue
        fig=go.Figure()
        for method,color in [('vggt_tapip3d_progressive','orange'),('vggt_tapip3d_continuous','red'),('alltracker','blue'),('cotracker3_online','purple')]:
            if method in ['alltracker','cotracker3_online']:run=target.parent/method
            else:run=ROOT/next(m for m in report['methods'] if m['id']==method)['details'][clip]['run']
            data=np.load(run/'predictions.npz');xyz=data['coords_world']
            for j,point_id in enumerate(data['point_ids']):
                fig.add_trace(go.Scatter3d(x=xyz[:,j,0],y=xyz[:,j,1],z=xyz[:,j,2],mode='lines',name=f'{method}: {point_id}',legendgroup=method,line=dict(color=color,width=3)))
        fig.update_layout(title=f'{clip}: estimated 3D, uncalibrated VGGT units; no 3D GT; hidden points unvalidated',scene=dict(aspectmode='data'))
        fig.write_html(target,include_plotlyjs=True)
        print('Rendered',target,flush=True)


if __name__=='__main__':main()
