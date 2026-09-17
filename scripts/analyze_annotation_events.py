"""Sparse annotation state transitions; descriptive, no inferred event timing."""
import csv,json
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];DOC=ROOT/'docs/experiments/2026-09-17-review';report=json.loads((ROOT/'results/common_metrics.json').read_text());manifest=json.loads((ROOT/'results/tracker_comparison_jobs.json').read_text());out=[]
for clip,spec in report['clips'].items():
    rows=list(csv.DictReader(open(ROOT/spec['reference'])));by={};events=[]
    for row in rows:
        if row['role']=='object':by.setdefault(row['point_id'],[]).append(row)
    for pid,rr in by.items():
        rr.sort(key=lambda r:int(r['frame_id']));previous=None
        for row in rr:
            if row['state']=='ambiguous':previous=None;continue
            if row['visibility_labeled'].lower()!='true':previous=None;continue
            if row['state']=='visible' and row['position_labeled'].lower()=='true' and int(row['frame_id'])>int(row['query_frame_id']):
                kind='after_hidden_annotation' if previous and previous['state'] in ['occluded','out_of_frame'] else 'other_visible'
                events.append((int(row['frame_id']),pid,float(row['x']),float(row['y']),kind,int(row['frame_id'])-int(previous['frame_id']) if previous else None))
            previous=row
    wh=json.loads((ROOT/spec['prepared']/'metadata.json').read_text())['working_wh'];counts={k:sum(e[4]==k for e in events) for k in ['after_hidden_annotation','other_visible']};methods=[]
    runs={m['id']:ROOT/m['runs'][clip]['path'] for m in manifest['methods'] if clip in m['runs'] and m['id'] in ['vggt_tapip3d_progressive','vggt_tapip3d_continuous','alltracker','cotracker3_online','bootstapir']}
    cp=ROOT/f'results/review_20260917/{clip}/cowtracker'
    if (cp/'run.json').exists():runs['cowtracker']=cp
    for method,run in runs.items():
        pred=np.load(run/'predictions.npz');ids={str(p):i for i,p in enumerate(pred['point_ids'])};subsets={}
        for kind in counts:
            ee=[np.linalg.norm((pred['tracks'][t,ids[pid]]-[x,y])*np.array([256/wh[0],256/wh[1]])) for t,pid,x,y,tag,gap in events if tag==kind];ee=np.asarray(ee);ee[~np.isfinite(ee)]=np.inf
            subsets[kind]=dict(count=len(ee),delta_avg=float(np.mean([(ee<tau).mean() for tau in [1,2,4,8,16]])) if len(ee) else None)
        methods.append(dict(method=method,subsets=subsets))
    out.append(dict(clip=clip,counts=counts,transition_annotation_gaps=[e[-1] for e in events if e[4]=='after_hidden_annotation'],methods=methods))
(DOC/'annotation_events.json').write_text(json.dumps(dict(scope='first labeled visible sample immediately following an unambiguous hidden annotation; sparse labels do not identify actual recovery latency; not a causal occlusion effect',clips=out),indent=2))
for row in out:print(row['clip'],row['counts'])
