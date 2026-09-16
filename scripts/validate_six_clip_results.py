"""Validate registered evaluation artifacts, DINO probe identity and video timelines."""
import concurrent.futures,csv,hashlib,json
from pathlib import Path
import av,numpy as np
ROOT=Path(__file__).resolve().parents[1]
def sh(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def video_check(item):
 path,expected,fps=item
 with av.open(str(path)) as v:
  actual=sum(1 for _ in v.decode(video=0));rate=float(v.streams.video[0].average_rate)
 assert actual==expected,(path,actual,expected);assert abs(rate-fps)<1e-6,(path,rate,fps)
 return {'path':str(path.relative_to(ROOT)),'frames':actual,'fps':rate}
def main():
 manifest=json.load(open(ROOT/'results/tracker_comparison_jobs.json'));report=json.load(open(ROOT/'results/common_metrics.json'));registered=[];videos=[];unchanged=[]
 for clip,spec in manifest['clips'].items():
  meta=json.load(open(ROOT/spec['prepared']/'metadata.json'));qs=json.load(open(ROOT/spec['queries']));backup=json.load(open(ROOT/'annotations/completed'/f'{clip}_annotator_A_backup.json'));assert backup['state']['queries']==qs
  validation=json.load(open(ROOT/'results/reference_validation'/f'{clip}_annotator_A.json'));assert sh(ROOT/spec['reference'])==validation['reference_sha256'];assert sh(ROOT/meta['source_path'])==meta['source_sha256'];unchanged.append(clip)
 for method in manifest['methods']:
  if method['id']=='cotracker3_offline':continue
  for clip,spec in method['runs'].items():
   run=ROOT/spec['path'];m=json.load(open(run/'run.json'));ov=json.load(open(run/'overlay_manifest.json'));inp=m['input_metadata'];T=inp['frames'];pred=np.load(run/'predictions.npz');query=pred['queries'];qt=int(query[0,0]);assert (query[:,0]==qt).all();assert pred['tracks'].shape[0]==T
   if qt:assert np.isnan(pred['tracks'][:qt]).all() and not pred['visible'][:qt].any()
   videos.append((run/'reference_overlay.mp4',T,inp['fps']));videos.append((run/'reference_labeled_overlay.mp4',len(ov['labeled_source_frames']),2))
   if method['id'] in ['dino_support','uniform_support']:
    joint=np.load(ROOT/spec['joint_run']/'predictions.npz');N=len(query);assert np.array_equal(pred['tracks'],joint['tracks'][:,:N],equal_nan=True);assert np.array_equal(pred['visible'],joint['visible'][:,:N]);assert np.array_equal(query,joint['queries'][:N]);assert m['automatic_query_count']==64
    if method['id']=='dino_support':
     sel=json.load(open(ROOT/spec['selection']/'selection.json'));autoq=json.load(open(ROOT/spec['selection']/'auto_queries.json'));assert len(autoq)==64 and {q['frame_id'] for q in autoq}=={qt}
    baseline=next(x for x in manifest['methods'] if x['id']=='vggt_tapip3d_progressive')['runs'][clip];bm=json.load(open(ROOT/baseline['path']/'run.json'));assert Path(m['geometry_cache']).resolve()==Path(bm['geometry_cache']).resolve()
    if method['id']=='dino_support':
     # The automatic-only output must not masquerade as a scored reference run.
     assert not (ROOT/spec['automatic_run']/'reference_metrics.json').exists()
     videos.append((ROOT/spec['automatic_run']/'automatic_overlay_15fps.mp4',T,15))
   registered.append({'clip':clip,'method':method['id'],'query_start':qt,'frames':T,'scored_position_samples':json.load(open(run/'reference_metrics.json'))['position_count']})
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as p:checked=list(p.map(video_check,videos))
 assert len(registered)==42 and len(checked)==90
 result={'registered_scored_runs':42,'video_files_decoded':90,'reference_inputs_unchanged':unchanged,'dino_probe_predictions_exact_joint_subset':True,'dino_geometry_same_as_baseline':True,'auto_points_never_scored_against_unmatched_gt':True,'runs':registered,'videos':checked}
 (ROOT/'results/six_clip_validation.json').write_text(json.dumps(result,indent=2));print({k:v for k,v in result.items() if k not in ['runs','videos']})
if __name__=='__main__':main()
