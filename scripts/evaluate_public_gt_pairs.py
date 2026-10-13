"""Matched-window oracle comparison with identical material IDs and query budgets."""
import argparse
from pathlib import Path
import numpy as np
from event_diagnostics import ROOT,read_json,write_json,sha
from metrics import evaluate
from evaluate_public_gt import bootstrap


def pairs(scale_campaign,control_campaign,plan,output):
    spec=read_json(plan);jobs=[]
    for p in (scale_campaign,control_campaign):
        c=read_json(p)
        for j in c['jobs']:
            if j['status'] in ['completed','cached']:jobs.append(j)
    lookup={(j['clip'],j['model']):j for j in jobs};rows=[]
    for pair in spec['oracle_pairs']:
        if 'oracle_anchor' not in pair:continue
        clip=ROOT/pair['oracle'];baseline=ROOT/pair['matched_baseline'];meta=read_json(clip/'metadata.json');gt=np.load(clip/'gt.npz');anchor=pair['oracle_anchor'];W,H=meta['working_wh']
        for model in spec['models']:
            b=lookup.get((baseline.name,model));o=lookup.get((clip.name,model))
            if b is None or o is None:continue
            bp=np.load(ROOT/b['output']/'predictions.npz');op=np.load(ROOT/o['output']/'predictions.npz');ids=list(map(str,gt['point_ids']))
            assert list(map(str,bp['point_ids']))==ids==list(map(str,op['point_ids']))
            # The pair must share the original query budget. GT anchor provides only oracle location/state reset.
            assert len(bp['queries'])==len(op['queries'])
            conditions={}
            for label,pred in [('original',bp),('oracle',op)]:
                metric=evaluate(gt['tracks'],gt['visible'],pred['tracks'],pred['visible'],np.full(len(ids),anchor),W,H,gt['position_labeled'],gt['visibility_labeled'])
                conditions[label]=dict(full_after_anchor=metric)
                for horizon in (5,15,30):
                    if anchor+horizon>=len(gt['tracks']):continue
                    end=anchor+1+horizon;metric=evaluate(gt['tracks'][:end],gt['visible'][:end],pred['tracks'][:end],pred['visible'][:end],np.full(len(ids),anchor),W,H,gt['position_labeled'][:end],gt['visibility_labeled'][:end]);conditions[label][str(horizon)]=metric
            hold=np.repeat(op['queries'][None,:,1:],len(gt['tracks']),axis=0);conditions['stationary']=evaluate(gt['tracks'],gt['visible'],hold,np.ones_like(gt['visible']),np.full(len(ids),anchor),W,H,gt['position_labeled'],gt['visibility_labeled'])
            rows.append(dict(dataset=meta['dataset'],source_group=meta['source_group'],clip=pair['clip'],model=model,anchor=anchor,event_kind=pair['event_kind'],point_ids=ids,conditions=conditions,original_sha256=sha(ROOT/b['output']/'predictions.npz'),oracle_sha256=sha(ROOT/o['output']/'predictions.npz'),gt_sha256=sha(clip/'gt.npz')))
    summaries=[]
    for dataset in sorted({x['dataset'] for x in rows}):
        for model in spec['models']:
          for event_kind in ['reappearance','motion_control']:
            rs=[x for x in rows if x['dataset']==dataset and x['model']==model and x['event_kind']==event_kind];values=[x['conditions']['oracle']['full_after_anchor']['pck']['4']-x['conditions']['original']['full_after_anchor']['pck']['4'] for x in rs if x['conditions']['oracle']['full_after_anchor']['pck']['4'] is not None]
            if values:summaries.append(dict(dataset=dataset,model=model,event_kind=event_kind,contrast='oracle minus matched original-query PCK4, complete post-anchor',effect=bootstrap(values,n=10000,family=12),groups=[x['source_group'] for x in rs]))
    output.mkdir(parents=True,exist_ok=True);write_json(output/'oracle_pairs.json',dict(scope='privileged GT restart; original and oracle query sets and post-anchor denominators matched; no mechanism attribution',rows=rows,summary=summaries));print('ORACLE PAIRS',len(rows),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--scale-campaign',type=Path,required=True);p.add_argument('--control-campaign',type=Path,required=True);p.add_argument('--plan',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();pairs(a.scale_campaign,a.control_campaign,a.plan,a.output)
