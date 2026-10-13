"""Evaluation-only: shared sparse/dense references, never feeds GT to inference."""
import argparse
from pathlib import Path
import numpy as np
from event_diagnostics import ROOT,read_json,write_json,sha,reference_rows,position_metrics
from build_followup_review import validate


def evaluate(base,methods=('tapnextpp','trackon2')):
    manifest=read_json(ROOT/'results/tracker_comparison_jobs.json');records=[]
    for method in methods:
        for clip,s in manifest['clips'].items():
            folder=base/method/clip
            if not (folder/'run.json').exists():continue
            qs=read_json(ROOT/s['queries']);raw=reference_rows(ROOT/s['reference']);meta=read_json(ROOT/s['prepared']/'metadata.json');run=read_json(folder/'run.json')
            assert run['query_sha256']==sha(ROOT/s['queries'])
            with np.load(folder/'predictions.npz') as z:
                expected=np.array([[q['frame_id'],q['x'],q['y']] for q in qs]);np.testing.assert_allclose(z['queries'],expected,atol=1e-4,rtol=0)
                assert z['tracks'].shape==(meta['frames'],len(qs),2)
                for q in qs:
                    k=list(map(str,z['point_ids'])).index(q['point_id']);rows=[]
                    for r in raw:
                        if r['point_id']!=q['point_id'] or int(r['frame_id'])<=q['frame_id']:continue
                        state=r['state']
                        if r['visibility_labeled'].lower()!='true' or (state=='visible' and r['position_labeled'].lower()!='true'):state='ambiguous'
                        rows.append(dict(frame_id=int(r['frame_id']),state=state,x=float(r['x']) if state=='visible' else None,y=float(r['y']) if state=='visible' else None))
                    records.append(dict(method=method,clip=clip,point=q['point_id'],evidence='original sparse v0',metrics=position_metrics(z['tracks'][:,k],z['visible'][:,k],rows,meta['working_wh'])))
    fp=ROOT/'results/material_identity_followup_20261012';review=read_json(fp/'followup_review (2).json');pack=read_json(fp/'pack.json');windows=validate(pack,review)
    runs={m:base/m/'youtube_wipe_table' for m in methods}
    for m in ('no_reset','fixed','history','support'):runs['auto_'+m]=base/('auto_'+m+('_v2' if m!='no_reset' else ''))
    for m in manifest['methods']:
        if m['id'] in ('alltracker','cotracker3_online','bootstapir','vggt_tapip3d_continuous'):runs[m['id']]=ROOT/m['runs']['youtube_wipe_table']['path']
    dense=[]
    for method,folder in runs.items():
        if not (folder/'run.json').exists():continue
        with np.load(folder/'predictions.npz') as z:
            k=list(map(str,z['point_ids'])).index(pack['point_id'])
            for w in windows:
                metrics=position_metrics(z['tracks'][:,k],z['visible'][:,k],w['labels'],pack['working_wh'])
                good=0
                for r in w['labels']:
                    t=r['frame_id']
                    if r['state']=='visible' and z['visible'][t,k] and np.linalg.norm((z['tracks'][t,k]-[r['x'],r['y']])*256/np.array(pack['working_wh']))<4:good+=1
                metrics['correct_and_visible_at4_count']=good
                dense.append(dict(method=method,window=w['id'],metrics=metrics,prediction_sha256=sha(folder/'predictions.npz')))
    diagnostics=[]
    # Prescribed-time localization diagnostic; GT only measures candidate errors.
    labels={r['frame_id']:r for w in windows for r in w['labels']}
    for variant in ('fixed','history','support'):
        folder=base/('auto_'+variant+'_v2')
        if not (folder/'run.json').exists():continue
        logs=read_json(folder/'proposals.json');t=282;r=labels[t];log=next(x for x in logs if x['frame_id']==t)
        errors=[float(np.linalg.norm((np.array([p['x'],p['y']])-[r['x'],r['y']])*256/np.array(pack['working_wh']))) for p in log['candidates']]
        diagnostics.append(dict(variant=variant,frame=t,scope='prescribed-time localization, no GT candidate selection',top1_error256=errors[0],top5_min_error256=min(errors),recall5_at4=min(errors)<4,accepted=log['accepted'],memory_frames=log['memory_frames']))
    candidate_audit=[]
    for variant in ('fixed','history','support'):
        folder=base/('auto_'+variant+'_v2')
        if not (folder/'run.json').exists():continue
        logs={x['frame_id']:x for x in read_json(folder/'proposals.json')}
        for w in windows:
            rows=[r for r in w['labels'] if r['state']=='visible'];top1=top5=accepted=correct_accepted=0
            for r in rows:
                log=logs[r['frame_id']]
                errors=[float(np.linalg.norm((np.array([p['x'],p['y']])-[r['x'],r['y']])*256/np.array(pack['working_wh']))) for p in log['candidates']]
                top1+=int(errors[0]<4);top5+=int(min(errors)<4);accepted+=int(log['accepted']);correct_accepted+=int(log['accepted'] and errors[0]<4)
            candidate_audit.append(dict(variant=variant,window=w['id'],visible_count=len(rows),top1_correct=top1,top5_contains_correct=top5,accepted_count=accepted,accepted_correct_count=correct_accepted))
    initial=[]
    pilot=ROOT/'results/material_identity_pilot_20261012'
    initial_review=read_json(pilot/'event_review.json');event_pack=read_json(pilot/'events.json')
    assert initial_review['pack_id']==event_pack['pack_id']
    events={e['event_id']:e for e in event_pack['events']}
    for reviewed in initial_review['events']:
        if not reviewed['confirmed']:continue
        event=events[reviewed['event_id']];rows=[x for x in reviewed['labels'] if reviewed['anchor']<x['frame_id']<=reviewed['anchor']+16]
        for method in methods:
            folder=base/method/event['clip']
            if not (folder/'run.json').exists():continue
            with np.load(folder/'predictions.npz') as z:
                k=list(map(str,z['point_ids'])).index(event['point_id'])
                initial.append(dict(method=method,event_id=reviewed['event_id'],metrics=position_metrics(z['tracks'][:,k],z['visible'][:,k],rows,event['working_wh'])))
    report=dict(initial16=initial,initial_review_sha256=sha(pilot/'event_review.json'),candidate_audit=candidate_audit,scope='Development evidence, no held-out inference; native settings differ; automatic variants have one original query',sparse=records,dense=dense,prescribed_time=diagnostics,review_sha256=sha(fp/'followup_review (2).json'))
    write_json(base/'evaluation.json',report)
    for r in dense:print(r['method'],r['window'],r['metrics']['pck']['4'],r['metrics']['false_hidden_count'])
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--methods',nargs='+',default=['tapnextpp','trackon2']);a=p.parse_args();evaluate(a.root,a.methods)
