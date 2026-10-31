"""Score one independently annotated/adjudicated CSV against saved predictions."""
import argparse,csv,json,hashlib
from pathlib import Path
import numpy as np
from tracking_benchmark.evaluation.metrics import evaluate

def main():
 p=argparse.ArgumentParser();p.add_argument('--reference',required=True);p.add_argument('--run',required=True);p.add_argument('--output',required=True);a=p.parse_args()
 run=Path(a.run);meta=json.loads((run/'run.json').read_text());pred=np.load(run/'predictions.npz');T,N,_=pred['tracks'].shape
 gt=np.full((T,N,2),np.nan);gv=np.zeros((T,N),bool);pl=gv.copy();vl=gv.copy();ids={str(s):i for i,s in enumerate(pred['point_ids'])};seen=set();annotators=set()
 with open(a.reference) as f:
  for row in csv.DictReader(f):
   assert row['clip_id']==meta['input_metadata']['clip_id'],'wrong clip reference'
   assert row['point_id'] in ids,'unknown reference point'
   t=int(row['frame_id']);j=ids[row['point_id']];assert 0<=t<T and (t,j) not in seen,'duplicate or invalid annotation'
   if row.get('query_frame_id') is not None:
    assert np.allclose([float(row['query_frame_id']),float(row['query_x']),float(row['query_y'])],pred['queries'][j],rtol=0,atol=1e-4),'reference uses a different query initialization'
   if row.get('protocol_id'):
    assert row['protocol_id']==meta['input_metadata'].get('protocol_id'),'reference clip protocol differs from prediction input'
   seen.add((t,j));annotators.add(row['annotator']);assert row['state'] in ['visible','occluded','out_of_frame','ambiguous']
   if row['role']!='object' or row['state']=='ambiguous':continue
   gv[t,j]=row['state']=='visible';pl[t,j]=row['position_labeled'].lower()=='true';vl[t,j]=row['visibility_labeled'].lower()=='true'
   if pl[t,j]:
    assert gv[t,j];gt[t,j]=[float(row['x']),float(row['y'])]
 assert len(annotators)==1,'score each annotator separately or an adjudicated file, never pool duplicate judgments'
 w,h=meta['input_wh'];metrics=evaluate(gt,gv,pred['tracks'],pred['visible'],pred['queries'][:,0],w,h,pl,vl)
 metrics.update({'reference':a.reference,'reference_sha256':hashlib.sha256(Path(a.reference).read_bytes()).hexdigest(),'run':a.run,'annotator':list(annotators)[0],'reference_rows':len(seen),'scope':'sparse object-only audit; not official full benchmark score'})
 Path(a.output).write_text(json.dumps(metrics,indent=2));print(json.dumps(metrics,indent=2))
if __name__=='__main__':main()
