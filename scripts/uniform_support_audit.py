"""Matched 64-query support control; uses no future reference annotations."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np

def main():
 p=argparse.ArgumentParser();p.add_argument('--queries',required=True);p.add_argument('--clip',required=True);p.add_argument('--output',required=True);p.add_argument('--joint-run');a=p.parse_args();out=Path(a.output);out.mkdir(parents=True,exist_ok=True);human=json.load(open(a.queries));meta=json.load(open(Path(a.clip)/'metadata.json'));W,H=meta['working_wh'];qf=human[0]['frame_id'];assert all(q['frame_id']==qf for q in human)
 if a.joint_run is None:
  auto=[{'point_id':f'g{i*8+j:03d}','frame_id':qf,'x':(j+.5)*W/8-.5,'y':(i+.5)*H/8-.5,'role':'object','description':'uniform support; semantic role unverified','clip_id':meta['clip_id'],'protocol_id':meta['protocol_id'],'source_sha256':meta['source_sha256']} for i in range(8) for j in range(8)]
  (out/'queries.json').write_text(json.dumps(human+auto,indent=2));return
 joint=Path(a.joint_run);pred=np.load(joint/'predictions.npz');T,total=pred['tracks'].shape[:2];N=len(human);assert total==N+64;assert list(pred['point_ids'][:N])==[q['point_id'] for q in human];data={}
 for key in pred.files:
  value=pred[key]
  if value.ndim>=2 and value.shape[:2]==(T,total):value=value[:,:N]
  elif value.ndim and len(value)==total:value=value[:N]
  data[key]=value
 np.savez_compressed(out/'predictions.npz',**data);m=json.load(open(joint/'run.json'));m.update(model='Uniform support + VGGT/TAPIP3D',query_count=N,query_mode='Fixed human probes plus 64 uniform 8x8 cell-center queries; only human probes scored',query_sha256=hashlib.sha256(Path(a.queries).read_bytes()).hexdigest(),joint_run=str(joint.resolve()),automatic_query_count=64,scope='Matched query-budget control for DINO support ablation; same geometry, seed, query order and human probes')
 (out/'run.json').write_text(json.dumps(m,indent=2));(out/'queries.json').write_text(json.dumps(human,indent=2))
if __name__=='__main__':main()
