"""Validate user CSV against its backup and source mapping; recover exact queries if absent."""
import argparse,csv,hashlib,json
from collections import Counter
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser();p.add_argument('--clip',required=True);p.add_argument('--annotator',default='annotator_A');a=p.parse_args()
 assert Path(a.clip).name==a.clip and Path(a.annotator).name==a.annotator,'IDs must not contain paths'
 candidates=[ROOT/'data'/base/a.clip for base in ['reference_pilot','youtube_prepared','rigid_prepared']]
 found=[f for f in candidates if (f/'metadata.json').is_file()];assert len(found)==1,'unknown or duplicate clip'
 folder=found[0];exports=ROOT/'annotations/completed';meta=json.loads((folder/'metadata.json').read_text())
 csvfile=exports/f'{a.clip}_{a.annotator}.csv';backupfile=exports/f'{a.clip}_{a.annotator}_backup.json'
 rows=list(csv.DictReader(csvfile.open()));backup=json.loads(backupfile.read_text());state=backup['state'];qs=state['queries'];mapping=list(csv.DictReader((folder/'frame_mapping.csv').open()));seen=set()
 assert backup['clip_id']==a.clip and backup['annotator']==a.annotator and backup['protocol_id']==meta['protocol_id'] and state['locked']
 qmap={q['point_id']:q for q in qs};assert len(qmap)==len(qs)
 for q in qs:
  assert q['clip_id']==a.clip and q['source_sha256']==meta['source_sha256'] and q['protocol_id']==meta['protocol_id']
  assert isinstance(q['frame_id'],int) and 0<=q['frame_id']<meta['frames'] and 0<=q['x']<meta['working_wh'][0] and 0<=q['y']<meta['working_wh'][1]
 for r in rows:
  t=int(r['frame_id']);q=qmap[r['point_id']];key=f"{q['point_id']}:{t}";assert key not in seen;seen.add(key)
  assert r['clip_id']==a.clip and r['annotator']==a.annotator and r['protocol_id']==meta['protocol_id'] and t>q['frame_id'] and t<len(mapping)
  assert np.allclose([float(r['query_frame_id']),float(r['query_x']),float(r['query_y'])],[q['frame_id'],q['x'],q['y']],rtol=0,atol=1e-8)
  assert int(r['source_frame_id'])==int(mapping[t]['source_frame_id']) and abs(float(r['source_time_sec'])-float(mapping[t]['source_time_sec']))<1e-6
  assert r['state'] in ['visible','occluded','out_of_frame','ambiguous'] and (r['position_labeled']=='true')==(r['state']=='visible') and (r['visibility_labeled']=='true')==(r['state']!='ambiguous')
  if r['state']=='visible':assert np.isfinite([float(r['x']),float(r['y'])]).all() and 0<=float(r['x'])<meta['working_wh'][0] and 0<=float(r['y'])<meta['working_wh'][1]
  else:assert r['x']==r['y']==''
  b=state['records'][key]
  for k,v in r.items():
   assert k in b
   if isinstance(b[k],bool):assert v==str(b[k]).lower()
   elif isinstance(b[k],(int,float)):assert abs(float(v)-b[k])<1e-8
   else:assert v==str(b[k])
 assert set(state['records'])==seen
 qfile=exports/f'{a.clip}_queries.json';recovered=not qfile.exists()
 if recovered:qfile.write_text(json.dumps(qs,indent=2,ensure_ascii=False))
 else:assert json.loads(qfile.read_text())==qs
 per_point=[]
 for q in qs:
  expected=set(range(q['frame_id']+meta['sparse_stride_frames'],meta['frames'],meta['sparse_stride_frames']))|{meta['frames']-1}
  actual={int(r['frame_id']) for r in rows if r['point_id']==q['point_id']};per_point.append({'point_id':q['point_id'],'rows':len(actual),'expected_sparse_rows':len(expected),'missing_sparse_frames':sorted(expected-actual),'extra_dense_frames':sorted(actual-expected)})
 report={'clip_id':a.clip,'annotator':a.annotator,'reference_status':'human reference v0; not independently adjudicated','structural_validation':'passed; no claim of material identity correctness','rows':len(rows),'states':dict(Counter(r['state'] for r in rows)),'per_point':per_point,'queries_recovered_from_backup':recovered,'reference_sha256':hashlib.sha256(csvfile.read_bytes()).hexdigest(),'backup_sha256':hashlib.sha256(backupfile.read_bytes()).hexdigest(),'query_sha256':hashlib.sha256(qfile.read_bytes()).hexdigest()}
 out=ROOT/'results/reference_validation';out.mkdir(exist_ok=True);(out/f'{a.clip}_{a.annotator}.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=='__main__':main()
