"""Initial geometric foreground footprint association; no tracker queries are changed."""
import argparse,io,zipfile
from pathlib import Path
import cv2,numpy as np
from event_diagnostics import ROOT,read_json,write_json,sha
from public_gt_data import raster,read_ply
from evaluate_public_gt import bootstrap


def initial_mask(clip):
    meta=read_json(clip/'metadata.json');quality=read_json(clip/'quality.json');W,H=meta['working_wh']
    if meta['dataset']=='DOT':
        z=zipfile.ZipFile(ROOT/meta['source_path']);scene=meta['source_group'];t=meta['source_frame_ids'][0];v,faces=read_ply(z.read(f'{scene}/template/frame{t:06d}_cam001.ply'));k=np.array(quality['intrinsics'])
    elif meta['dataset'].startswith('VR-Folding-rendered'):
        import zarr
        root=ROOT/meta['source_path'];selection=read_json(root/'selection.json');group=meta['source_group'];name=selection['samples'][group][0];z=zarr.open(root/'extracted/vr_folding_dataset.zarr'/group.split('_')[1],mode='r');mesh=z['samples'][name]['mesh'];v=mesh['cloth_verts'][:];faces=mesh['cloth_faces_tri'][:];center=np.array(meta['renderer']['center']);v=np.c_[v[:,0]-center[0],v[:,2]-center[2],1-(v[:,1]-center[1])];k=np.array(meta['renderer']['intrinsics'])
    else:return None
    depth,_,_=raster(v,faces,k,[W,H]);return np.isfinite(depth)

def diagnose(plan,campaign,output):
    p=read_json(plan);c=read_json(campaign);jobs={(x['clip'],x['model']):x for x in c['jobs'] if x['status']=='completed'};points=[];contrasts=[]
    for spec in p['clips']:
        if spec['split']!='heldout' or spec['dataset']=='RoboTAP':continue
        clip=ROOT/spec['path'];mask=initial_mask(clip)
        if mask is None:continue
        meta=read_json(clip/'metadata.json');W,H=meta['working_wh'];gt=np.load(clip/'gt.npz');distance=cv2.distanceTransform(mask.astype(np.uint8),cv2.DIST_L2,5);qs=read_json(clip/'queries.json');occupancy=[]
        for q in qs:
            # Approximate centered8x8 footprint on a256normalized image, not actual transformer attention.
            sx=max(1,round(8*W/256));sy=max(1,round(8*H/256));patch=cv2.getRectSubPix(mask.astype(np.float32),(sx,sy),(float(q['x']),float(q['y'])));xy=np.clip(np.rint([q['x'],q['y']]).astype(int),[0,0],[W-1,H-1]);occupancy.append(float(patch.mean()));points.append(dict(dataset=meta['dataset'],source_group=meta['source_group'],point_id=q['point_id'],foreground_fraction=occupancy[-1],edge_distance_normalized=float(distance[xy[1],xy[0]])*256/max(W,H),scope='geometric initial mesh foreground; no external-occluder certification; footprint proxy only'))
        low=np.array(occupancy)<.5
        for model in p['models']:
            job=jobs.get((clip.name,model))
            if not job:continue
            pred=np.load(ROOT/job['output']/'predictions.npz');err=np.linalg.norm((pred['tracks']-gt['tracks'])*[256/W,256/H],axis=-1);finite=np.isfinite(pred['tracks']).all(-1);err[~finite]=np.inf;valid=gt['visible']&gt['visibility_labeled'];valid[0]=False
            motion=np.linalg.norm((gt['tracks']-gt['tracks'][0])*[256/W,256/H],axis=-1);valid&=motion>=16
            stats={}
            for label,columns in [('background_majority',low),('foreground_majority',~low)]:
                selected=valid & columns[None];stats[label]=dict(valid_count=int(selected.sum()),pck4=float((err<4)[selected].mean()) if selected.any() else None)
            if all(x['pck4'] is not None for x in stats.values()):contrasts.append(dict(dataset=meta['dataset'],source_group=meta['source_group'],model=model,stats=stats,foreground_minus_background=stats['foreground_majority']['pck4']-stats['background_majority']['pck4']))
    summaries=[]
    for d in sorted({x['dataset'] for x in contrasts}):
        for m in p['models']:
            r=[x['foreground_minus_background'] for x in contrasts if x['dataset']==d and x['model']==m]
            if r:summaries.append(dict(dataset=d,model=m,association=bootstrap(r)))
    output.mkdir(parents=True,exist_ok=True);write_json(output/'initial_foreground_diagnostic.json',dict(scope='post-hoc feature-initialization hypothesis diagnosis; geometric footprint proxy, observational association, not causal intervention or actual attention attribution; fixed input queries remain unchanged',points=points,source_contrasts=contrasts,summary=summaries,adapter_sha256=sha(__file__)))
    print('INIT FOOTPRINT',len(points),len(contrasts),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--plan',type=Path,required=True);p.add_argument('--campaign',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();diagnose(a.plan,a.campaign,a.output)
