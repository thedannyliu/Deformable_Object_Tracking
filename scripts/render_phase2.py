"""Review videos and scientific plots from frozen phase-two predictions."""
import json
from pathlib import Path
import cv2
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import plotly.graph_objects as go
ROOT=Path(__file__).resolve().parents[1];DOC=ROOT/'docs/experiments/2026-09-16-phase2';BASE=ROOT/'results/3d_audit_phase2'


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


def main():
    BASE.mkdir(parents=True,exist_ok=True)
    dot=json.loads((DOC/'dot_results.json').read_text());scenes=sorted({r['scene'] for r in dot})
    for scene in scenes:
        root=BASE/'dot'/scene;ref=np.load(root/'reference.npz');rgb=np.load(root/'rgb.npy',mmap_mode='r')
        for stride in [1,2,3,6]:
            out=root/f'stride{stride}';ids=np.arange(0,120,stride)
            methods=['official','no_corner_replacement','alltracker','cotracker3_online','tapip3d','static']
            if not all((out/f'{m}_evaluated.npz').exists() for m in methods):continue
            data={m:np.load(out/f'{m}_evaluated.npz') for m in methods}
            if not (out/'comparison.mp4').exists():
                writer=cv2.VideoWriter(str(out/'comparison.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),15/stride,(1536,848));assert writer.isOpened()
                for t,s in enumerate(ids):
                    panels=[panel(np.array(rgb[s]),ref['gt_uv'][s],data[m]['tracks'][t],ref['visible'][s],m,int(s+1)) for m in methods]
                    frame=np.concatenate([np.concatenate(panels[:3],1),np.concatenate(panels[3:],1)],0);writer.write(frame)
                writer.release();cv2.imwrite(str(out/'last_frame.jpg'),frame)
            if not (out/'trajectories.html').exists():
                fig=go.Figure()
                for name,xyz in [('material GT',ref['gt_world'][ids])]+[(m,data[m]['coords_world']) for m in methods]:
                    pts=[]
                    for j in [0,5,7,14,21,28,30,35]:pts.extend(xyz[:,j].tolist()+[[None,None,None]])
                    fig.add_trace(go.Scatter3d(x=[p[0] for p in pts],y=[p[1] for p in pts],z=[p[2] for p in pts],mode='lines',name=name,visible='legendonly' if name in ['static','no_corner_replacement'] else True))
                fig.update_layout(title=f'{scene}, stride {stride}: 8 material trajectories, PLY units; reference-derived geometry',scene=dict(aspectmode='data'));fig.write_html(out/'trajectories.html',include_plotlyjs=True)
        out=root/'stride1';extra=['official','no_corner_replacement','no_contour_erosion','no_contour_erosion_no_corner_replacement']
        if all((out/f'{m}_evaluated.npz').exists() for m in extra) and not (out/'corner_ablation.mp4').exists():
            data={m:np.load(out/f'{m}_evaluated.npz')['tracks'] for m in extra};writer=cv2.VideoWriter(str(out/'corner_ablation.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),15,(1024,848));assert writer.isOpened()
            for t,im in enumerate(rgb):
                panels=[panel(np.array(im),ref['gt_uv'][t],data[m][t],ref['visible'][t],m,t+1) for m in extra];frame=np.concatenate([np.concatenate(panels[:2],1),np.concatenate(panels[2:],1)],0);writer.write(frame)
            writer.release();cv2.imwrite(str(out/'corner_ablation_last.jpg'),frame)
    # P0 overlays show all queried points; full evaluation is unchanged.
    for path in sorted((BASE/'depth').glob('*/*/metrics_native_init.json')):
        out=path.parent
        if (out/'comparison.mp4').exists():continue
        old=ROOT/'results/3d_audit/lsfodyssey'/out.parent.name/out.name;gt=np.load(old/'clip/gt.npz');rgb=np.load(old/'clip/rgb.npy',mmap_mode='r')
        choices={'Original ref / resized init':old/'tapip3d_reference','Ref bilinear / GT init':out/'bilinear','Ref nearest / GT init':out/'nearest','Ref edge-aware / GT init':out/'boundary_aware','Ref nearest / native init':out/'nearest_native_init','Ref edge-aware / native init':out/'boundary_aware_native_init'}
        preds={k:np.load(p/'predictions.npz')['tracks'] for k,p in choices.items()}
        display=np.unique(np.linspace(0,gt['uv'].shape[1]-1,32).astype(int))
        writer=cv2.VideoWriter(str(out/'comparison.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),12,(1536,848));assert writer.isOpened()
        for t,im in enumerate(rgb):
            panels=[panel(np.array(im),gt['uv'][t,display],v[t,display],(gt['visible']&gt['valid'])[t,display],name,t) for name,v in preds.items()]
            frame=np.concatenate([np.concatenate(panels[:3],1),np.concatenate(panels[3:],1)],0);writer.write(frame)
        writer.release();cv2.imwrite(str(out/'last_frame.jpg'),frame)
    # Source-scene curves; no pooling of raw PLY units across scenes.
    fig,axes=plt.subplots(1,len(scenes),figsize=(6*len(scenes),4),squeeze=False)
    for ax,scene in zip(axes[0],scenes):
        for method in ['official','no_corner_replacement','alltracker','cotracker3_online','tapip3d','static']:
            rows=sorted([r for r in dot if r['scene']==scene and r['method']==method],key=lambda r:r['stride'])
            ax.plot([r['stride'] for r in rows],[r['results']['common_visible']['epe_mean'] for r in rows],'-o',label=method)
        ax.set(title=scene,xlabel='Frame stride',ylabel='Visible material EPE (PLY units)',yscale='log',xticks=[1,2,3,6]);ax.grid(alpha=.25)
    axes[0,0].legend(fontsize=7);fig.suptitle('Same 19 source timestamps; reference-derived geometry');fig.tight_layout();fig.savefig(BASE/'material_frequency.png',dpi=160);plt.close(fig)
    extra=['official','no_corner_replacement','no_contour_erosion','no_contour_erosion_no_corner_replacement']
    fig,axes=plt.subplots(2,len(scenes),figsize=(6*len(scenes),8),squeeze=False)
    for col,scene in enumerate(scenes):
        rows={r['method']:r for r in dot if r['scene']==scene and r['stride']==1}
        present=[m for m in extra if m in rows]
        labels={'official':'Official','no_corner_replacement':'No corner replacement','no_contour_erosion':'No contour erosion','no_contour_erosion_no_corner_replacement':'Both disabled'}
        for ax,subset,title in zip(axes[:,col],['corners','all_nodes'],['Corner points','All material points']):
            ax.bar(np.arange(len(present)),[rows[m]['results'][subset]['epe_mean'] for m in present])
            ax.set(xticks=np.arange(len(present)),xticklabels=[labels[m] for m in present],ylabel='Material EPE (PLY units)',title=scene+': '+title);ax.tick_params(axis='x',labelrotation=20)
    fig.suptitle('Same initial points; P2b is post hoc; corner gains can hide overall degradation');fig.tight_layout();fig.savefig(BASE/'corner_mechanism.png',dpi=160);plt.close(fig)
    summary=json.loads((DOC/'depth_summary.json').read_text());mapping={r['method']:r for r in summary}
    sets=[['bilinear','nearest','boundary_aware','estimated'],['original_bilinear_self_init','nearest_native_init','boundary_aware_native_init']]
    fig,axes=plt.subplots(1,2,figsize=(12,4))
    for ax,names,title in zip(axes,sets,['Common GT 3D initialization (diagnostic)','Initialization from INPUT depth only']):
        names=[n for n in names if n in mapping];ax.bar(np.arange(len(names)),[mapping[n]['delta_avg'] for n in names]);ax.set(xticks=np.arange(len(names)),xticklabels=names,ylim=(0,1),ylabel='Mean per-clip 2D delta avg',title=title);ax.tick_params(axis='x',labelrotation=20)
    fig.suptitle('LSFOdyssey development pilot; supplied cameras/depth');fig.tight_layout();fig.savefig(BASE/'depth_intervention.png',dpi=160);plt.close(fig)
    links=['<!doctype html><meta charset="utf-8"><title>Phase-two audit</title><style>body{font:16px system-ui;max-width:1100px;margin:30px auto}img{width:100%}li{margin:8px}</style><h1>Phase-two geometry and material tracking audit</h1><p>No training. DOT geometry is reference-derived. Video FPS is playback only. Green: visible material GT; red: predictions; gray: hidden points. P0 videos display 32 queries; all queries are scored.</p>']
    for name in ['depth_intervention.png','corner_mechanism.png','material_frequency.png']:links.append(f'<img src="{name}">')
    links.append('<h2>DOT material reference comparisons</h2><ul>')
    for p in sorted((BASE/'dot').glob('*/stride*/comparison.mp4')):links.append(f'<li>{p.parent.parent.name}/{p.parent.name}: <a href="{p.relative_to(BASE)}">GT overlay</a> | <a href="{(p.parent/"trajectories.html").relative_to(BASE)}">3D trajectories</a></li>')
    for p in sorted((BASE/'dot').glob('*/stride1/corner_ablation.mp4')):links.append(f'<li><a href="{p.relative_to(BASE)}">{p.parent.parent.name}: corner/contour 2×2 ablation</a></li>')
    links.append('</ul><h2>Depth interventions</h2><ul>')
    for p in sorted((BASE/'depth').glob('*/*/comparison.mp4')):links.append(f'<li><a href="{p.relative_to(BASE)}">{p.parent.parent.name}/{p.parent.name}</a></li>')
    links.append('</ul>');(BASE/'index.html').write_text('\n'.join(links))


if __name__=='__main__':main()
