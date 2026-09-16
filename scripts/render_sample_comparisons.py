"""Render common-node sensor predictions and summarize matched source timestamps."""
import json
from pathlib import Path
import cv2
import numpy as np
from geometry_bridge import project

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'results/3d_audit/sample_baselines'
DOC=ROOT/'docs/experiments/2026-09-16'


def main():
    timing=[];common_rows=[]
    for kind in ['fabric','cloth']:
        completed=sorted((OUT/kind).glob('*/shape_comparison.json'))
        loaded=[]
        for path in completed:
            out=path.parent;meta=json.loads((out/'clip/metadata.json').read_text())
            rows=json.loads((out/'shape_per_frame.json').read_text());loaded.append((meta,rows))
            for model in ['alltracker','cotracker3_online','tapip3d']:
                run=json.loads((out/model/'run.json').read_text())
                seconds=run.get('core_forward_seconds',run.get('seconds'))
                if seconds is not None:
                    timing.append(dict(object=kind,input_fps=meta['fps'],method=model,frames=meta['frames'],seconds=seconds,
                        frames_per_core_second=meta['frames']/seconds,gpu=run['gpu'],
                        scope=run.get('core_timing_scope','synchronized TAPIP3D inference; excludes loading and input preparation'),
                        repeats=1,first_update_included=True))
            if (out/'comparison_2d.mp4').exists():continue
            rgb=np.load(out/'clip/rgb.npy',mmap_mode='r');graph=np.load(out/'clip/graph.npz');nodes=graph['nodes']
            geom=np.load(out/'clip/geometry.npz');k=np.repeat(geom['native_K'][None],len(rgb),0);e=np.repeat(np.eye(4)[None],len(rgb),0)
            uv,_=project(graph['official_mm'][:,nodes]*.001,k,e)
            methods={'TrackDeform3D (mask/topology/EE)':uv}
            for name in ['alltracker','cotracker3_online','tapip3d']:
                methods[name]=np.load(out/name/'predictions.npz')['tracks']
            W,H=meta['working_wh'];scale=np.array([512/W,288/H]);edges=graph['edges'];index={int(node):i for i,node in enumerate(nodes)}
            edges=[(index[int(a)],index[int(b)]) for a,b in edges if int(a) in index and int(b) in index]
            video=cv2.VideoWriter(str(out/'comparison_2d.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),meta['fps'],(1024,664))
            assert video.isOpened()
            for t,image in enumerate(rgb):
                panels=[]
                for name,tracks in methods.items():
                    panel=np.zeros((332,512,3),np.uint8);panel[44:]=cv2.resize(np.array(image)[...,::-1],(512,288))
                    cv2.putText(panel,name,(7,17),cv2.FONT_HERSHEY_SIMPLEX,.45,(255,255,255),1)
                    cv2.putText(panel,f'Source frame {meta["source_frame_ids"][t]} | NO trajectory GT',(7,35),cv2.FONT_HERSHEY_SIMPLEX,.4,(255,255,255),1)
                    pts=tracks[t]*scale+[0,44]
                    good=np.isfinite(pts).all(-1)&(pts[:,0]>=0)&(pts[:,0]<512)&(pts[:,1]>=44)&(pts[:,1]<332)
                    for a,b in edges:
                        if good[a] and good[b]:cv2.line(panel,tuple(np.rint(pts[a]).astype(int)),tuple(np.rint(pts[b]).astype(int)),(255,160,0),1)
                    for j,xy in enumerate(pts):
                        if good[j]:cv2.circle(panel,tuple(np.rint(xy).astype(int)),2,(0,255,255),-1)
                    panels.append(panel)
                frame=np.concatenate([np.concatenate(panels[:2],1),np.concatenate(panels[2:],1)],0);video.write(frame)
                if t==len(rgb)-1:cv2.imwrite(str(out/'comparison_last_frame.jpg'),frame)
            video.release()
        if len(loaded)!=4:continue
        common=set.intersection(*(set(meta['source_frame_ids'][1:]) for meta,_ in loaded))
        for meta,rows in loaded:
            for method,values in rows.items():
                selected=[r for r in values if meta['source_frame_ids'][r['frame']] in common]
                common_rows.append(dict(object=kind,input_fps=meta['fps'],method=method,common_timestamps=len(common),
                    **{key:float(np.mean([r[key] for r in selected if r[key] is not None])) for key in ['finite_fraction','edge_fraction','edge_rmse_mm','point_to_surface_mm']}))
    (DOC/'sample_baseline_timings.json').write_text(json.dumps(timing,indent=2))
    (DOC/'sample_baseline_common_frames.json').write_text(json.dumps(common_rows,indent=2))
    if common_rows:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        fig,axes=plt.subplots(2,2,figsize=(11,8))
        for col,kind in enumerate(['fabric','cloth']):
            for method in sorted({r['method'] for r in common_rows}):
                selected=sorted([r for r in common_rows if r['object']==kind and r['method']==method],key=lambda r:r['input_fps'])
                for row,key in enumerate(['edge_rmse_mm','point_to_surface_mm']):
                    axes[row,col].plot([r['input_fps'] for r in selected],[r[key] for r in selected],'-o',label=method)
                    axes[row,col].set(xlabel='Input FPS',ylabel=key,title=kind);axes[row,col].grid(alpha=.25)
        axes[0,0].legend(fontsize=8)
        fig.suptitle('Matched source timestamps: sensor shape consistency, not material accuracy')
        fig.tight_layout();fig.savefig(OUT/'frequency_shape_comparison.png',dpi=160);plt.close(fig)


if __name__=='__main__':main()
