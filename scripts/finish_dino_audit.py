"""Separate fixed human probes from automatic tracks; never score different points as GT."""
import argparse,hashlib,json
from pathlib import Path
import av,cv2,numpy as np
from scipy.spatial.distance import pdist
from geometry_bridge import project,resize_matrix,transform_uv

def main():
 p=argparse.ArgumentParser();p.add_argument('--clip',required=True);p.add_argument('--selection',required=True);p.add_argument('--auto-run',required=True);p.add_argument('--joint-run',required=True);p.add_argument('--human-queries',required=True);p.add_argument('--output',required=True);a=p.parse_args()
 out=Path(a.output);out.mkdir(parents=True,exist_ok=True);joint=Path(a.joint_run);auto=Path(a.auto_run);human=json.load(open(a.human_queries));N=len(human)
 with np.load(joint/'predictions.npz') as src:
  T,total=src['tracks'].shape[:2];assert list(src['point_ids'][:N])==[q['point_id'] for q in human]
  data={}
  for key in src.files:
   value=src[key]
   if value.ndim>=2 and value.shape[:2]==(T,total):value=value[:,:N]
   elif value.ndim and len(value)==total:value=value[:N]
   data[key]=value
  np.savez_compressed(out/'predictions.npz',**data)
 meta=json.load(open(joint/'run.json'));meta.update(model='DINO support + VGGT/TAPIP3D',query_count=N,query_mode='Fixed human probes jointly tracked with 64 DINOv2 automatic queries; only human probes scored',query_sha256=hashlib.sha256(Path(a.human_queries).read_bytes()).hexdigest(),joint_run=str(joint.resolve()),automatic_query_count=total-N,selection=json.load(open(Path(a.selection)/'selection.json')),scope='Controlled DINO support ablation; NOT automatic-query GT accuracy and NOT official TraceExtract')
 (out/'run.json').write_text(json.dumps(meta,indent=2));(out/'queries.json').write_text(json.dumps(human,indent=2))
 # Automatic run: visual review and model-derived motion diagnostics only.
 pred=np.load(auto/'predictions.npz');am=json.load(open(auto/'run.json'));gm=am['geometry_cache'];geom=np.load(Path(gm)/'geometry.npz');qf=int(pred['queries'][0,0]);coords=pred['coords_world'];W,H=meta['input_wh'];tw,th=am['geometry_protocol']['tracker_wh']
 refk=np.repeat(geom['intrinsics'][qf:qf+1],T,axis=0);refe=np.repeat(geom['extrinsics'][qf:qf+1],T,axis=0);uv,z=project(coords,refk,refe);uv=transform_uv(uv,np.linalg.inv(resize_matrix([W,H],[tw,th])))
 diameter=[]
 for j in range(coords.shape[1]):
  valid=pred['visible'][:,j]&np.isfinite(uv[:,j]).all(1)&np.isfinite(z[:,j])&(z[:,j]>0)
  xyz=np.c_[uv[valid,j],.1*z[valid,j]];diameter.append(float(pdist(xyz).max()) if len(xyz)>1 else None)
 moving=np.array([d is not None and d>40 for d in diameter]);np.savez_compressed(auto/'motion_filter.npz',moving=moving,diameter=np.array([np.nan if d is None else d for d in diameter]))
 diag={'auto_points':len(moving),'marked_moving':int(moving.sum()),'eligible_with_2_visible_predictions':sum(d is not None for d in diameter),'diameter':diameter,'threshold':40,'units':'reference-camera working-image pixels with 0.1 x uncalibrated VGGT depth','status':'model-derived diagnostic; no automatic-point human GT; NOT accuracy','retention_fraction':float(moving.mean()),'movement_rule':'max pairwise distance across predicted-visible times; threshold 40; invalid/insufficient tracks not marked moving','scope':'paper-inspired rule; working resolution and depth scale explicitly uncalibrated'}
 (auto/'auto_diagnostics.json').write_text(json.dumps(diag,indent=2));rgb=np.load(Path(a.clip)/'rgb.npy',mmap_mode='r');colors=np.random.default_rng(0).integers(50,255,(len(moving),3));preview=auto/'automatic_overlay_15fps.mp4'
 # Read GT only here for independent overlay, without assigning auto points to GT identities.
 import csv
 clipid=meta['input_metadata']['clip_id'];root=Path(__file__).resolve().parents[1];rows=list(csv.DictReader(open(root/'annotations/completed'/f'{clipid}_annotator_A.csv')));lookup={}
 for r in rows:
  if r['state']=='visible':lookup.setdefault(int(r['frame_id']),[]).append(r)
 with av.open(str(preview),'w') as video:
  stream=video.add_stream('libx264',rate=15);stream.width=W;stream.height=H+64;stream.pix_fmt='yuv420p';stream.options={'crf':'22','preset':'fast'}
  for t,frame in enumerate(rgb):
   im=np.array(frame)
   if t>=qf:
    for j in range(len(moving)):
     xy=pred['tracks'][t,j]
     if pred['visible'][t,j] and np.isfinite(xy).all() and 0<=xy[0]<W and 0<=xy[1]<H:
      pt=tuple(np.rint(xy).astype(int));cv2.circle(im,pt,3,tuple(map(int,colors[j])), -1 if moving[j] else 1)
   for r in lookup.get(t,[]):cv2.circle(im,(round(float(r['x'])),round(float(r['y']))),7,(20,255,100),2)
   bar=np.zeros((64,W,3),np.uint8)
   for y,txt in [(19,f'DINO auto + VGGT/TAPIP3D | frame {t}/{T-1} | 15fps review'),(39,'Colored dots: AUTO points. Green rings: separate HUMAN points, no correspondence.'),(58,'Filled: model-marked moving. Outline: other. No automatic-point GT accuracy.')]:cv2.putText(bar,txt,(6,y),cv2.FONT_HERSHEY_SIMPLEX,.39,(255,255,255),1)
   for packet in stream.encode(av.VideoFrame.from_ndarray(np.concatenate([im,bar]),format='rgb24')):video.mux(packet)
  for packet in stream.encode():video.mux(packet)
 print('DINO FINISH',clipid,diag['marked_moving'],len(moving),flush=True)
if __name__=='__main__':main()
