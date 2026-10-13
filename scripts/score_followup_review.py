"""Score confirmed dense follow-up windows against frozen full-horizon outputs."""
import argparse
from collections import Counter
import csv
from pathlib import Path
import numpy as np
from event_diagnostics import read_json, write_json, sha, ROOT, position_metrics
from build_followup_review import validate
from run_event_oracle import score


def run(pack_path,review_path,campaign_path,output):
    pack,review,c=map(read_json,(pack_path,review_path,campaign_path))
    windows=validate(pack,review)
    if not windows:raise ValueError('No confirmed follow-up window')
    if c.get('horizon')!='clip_end' or c['pack_id']!=pack['parent_pack_id'] or c['review_sha256']!=pack['parent_review_sha256']:
        raise ValueError('Campaign ancestry mismatch')
    oldpack=read_json(c['pack_path'])
    e=next(e for e in oldpack['events'] if e['clip']==pack['clip'] and e['point_id']==pack['point_id'])
    for filename,key in [('rgb.npy','rgb_sha256'),('frame_mapping.csv','frame_mapping_sha256'),('metadata.json','metadata_sha256')]:
        if sha(ROOT/e['prepared']/filename)!=pack[key]:raise ValueError('Prepared data changed')
    # Check the saved prediction fingerprints before revalidating campaign provenance.
    frozen=read_json(campaign_path.parent/'comparison.json')
    for job in c['jobs']:
        record=next(r for r in frozen['results'] if r['event_id']==job['event_id'] and r['model']==job['model'])
        if sha(Path(job['output'])/'predictions.npz')!=record['oracle_predictions_sha256']:raise ValueError('Oracle predictions changed')
    score(campaign_path)
    if output.exists():raise ValueError('Preserve earlier scoring: choose new output')
    output.mkdir(parents=True)
    results=[];details=[];anchor=pack['previous_labels'][0]
    for job in c['jobs']:
        if job['event_id']!=e['event_id']:continue
        if job['anchor']!=anchor['frame_id']:raise ValueError('Anchor mismatch')
        conditions={}
        for name,folder in [('baseline',ROOT/job['baseline']),('oracle_clip_end',Path(job['output']))]:
            with np.load(folder/'predictions.npz') as z:
                k=list(map(str,z['point_ids'])).index(pack['point_id'])
                if len(z['tracks'])!=pack['context_end']+1:raise ValueError('Incomplete timeline')
                conditions[name]=(z['tracks'][:,k],z['visible'][:,k])
        conditions['anchor_hold']=(np.tile([anchor['x'],anchor['y']],(pack['context_end']+1,1)),np.ones(pack['context_end']+1,bool))
        for w in windows:
            counts=dict(Counter(r['state'] for r in w['labels']))
            for name,(xy,vis) in conditions.items():
                m=position_metrics(xy,vis,w['labels'],pack['working_wh'])
                jointly_correct=0;correct=0
                for r in w['labels']:
                    t=r['frame_id'];err=None
                    if r['state']=='visible':
                        err=float(np.linalg.norm((xy[t]-[r['x'],r['y']])*256/np.array(pack['working_wh'])))
                        correct+=int(np.isfinite(err) and err<4);jointly_correct+=int(np.isfinite(err) and err<4 and vis[t])
                    details.append(dict(window=w['id'],model=job['model'],condition=name,frame_id=t,source_frame_id=r['source_frame_id'],state=r['state'],gt_x=r['x'],gt_y=r['y'],pred_x=float(xy[t,0]),pred_y=float(xy[t,1]),pred_visible=bool(vis[t]),error_256=err))
                m.update(correct_at4_count=correct,correct_and_visible_at4_count=jointly_correct)
                assert m['position_count']==counts.get('visible',0)
                assert m['visibility_count']==len(w['labels'])-counts.get('ambiguous',0)
                results.append(dict(window=w['id'],model=job['model'],condition=name,states=counts,metrics=m))
    report=dict(scope='Human-reviewed later wiping windows, same point, through-thickness identity; one privileged reset at frame120, no additional reset.',
                pack_sha256=sha(pack_path),review_sha256=sha(review_path),campaign_sha256=sha(campaign_path),
                prediction_fingerprints=frozen['results'],confirmed_windows=[w['id'] for w in windows],
                pending_windows=[w['id'] for w in pack['windows'] if w['id'] not in {x['id'] for x in windows}],
                limitations=['Single development clip/point/reviewer; not independent trials per frame.',
                             'Unreviewed windows and ambiguous frames excluded; no interpolation.',
                             'Baseline and oracle histories/query sets differ; this does not isolate a failure mechanism.',
                             'Reviewer received previous summaries; this is not an independent fully blinded replication.'],results=results)
    write_json(output/'comparison.json',report)
    with (output/'per_frame.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(details[0]),lineterminator="\n");writer.writeheader();writer.writerows(details)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(len(windows),2,figsize=(13,4*len(windows)),squeeze=False,constrained_layout=True)
    for row,w in enumerate(windows):
        for ax,model in zip(axes[row],('alltracker','cotracker3_online')):
            for name,color in [('baseline','#d55e00'),('oracle_clip_end','#0072b2'),('anchor_hold','#009e73')]:
                d=[x for x in details if x['window']==w['id'] and x['model']==model and x['condition']==name and x['state']=='visible']
                ax.scatter([x['frame_id'] for x in d],[x['error_256'] for x in d],s=14,color=color,label=name)
                hidden=[x for x in d if not x['pred_visible']];ax.scatter([x['frame_id'] for x in hidden],[x['error_256'] for x in hidden],marker='x',color=color,s=35)
            for r in w['labels']:
                if r['state']!='visible':ax.axvspan(r['frame_id']-.5,r['frame_id']+.5,color='gray' if r['state']=='ambiguous' else '#e9c46a',alpha=.22)
            ax.axhline(4,color='gray',linestyle=':');ax.set_title(model+' / '+w['id']);ax.set_xlabel('Prepared frame');ax.set_ylabel('Error (256-normalized px)');ax.legend(fontsize=8)
    fig.suptitle('Reviewed visible samples only; x=predicted hidden; gray=ambiguous, yellow=GT hidden')
    fig.savefig(output/'comparison.png',dpi=150);plt.close(fig)
    for r in results:print(r['model'],r['condition'],r['metrics'])
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['pack','review','campaign','output']:p.add_argument('--'+name,required=True,type=Path)
    a=p.parse_args();run(a.pack,a.review,a.campaign,a.output)
