"""Privileged restart at a reviewed follow-up window start, not exact reappearance."""
import argparse,os,subprocess,sys
from pathlib import Path
import numpy as np
from event_diagnostics import ROOT,read_json,write_json,sha,position_metrics
from build_followup_review import validate
from run_event_oracle import score as verify_parent


def inputs(c):
    for path,digest in c['inputs'].items():
        if sha(path)!=digest:raise ValueError('Changed input: '+path)
    p,r=read_json(c['pack']),read_json(c['review'])
    w=next(w for w in validate(p,r) if w['id']==c['window'])
    if w['labels'][0]['state']!='visible':raise ValueError('Restart must be visible')
    verify_parent(Path(c['parent_campaign']))
    return p,w


def prepare(output):
    pack=ROOT/'results/material_identity_followup_20261012/pack.json'
    review=ROOT/'results/material_identity_followup_20261012/followup_review (2).json'
    parent=ROOT/'results/material_identity_oracle_full_v1/campaign.json'
    p,r,pc=map(read_json,(pack,review,parent))
    w=next(w for w in validate(p,r) if w['id']=='wipe_reappearance_282_306')
    if p['parent_review_sha256']!=pc['review_sha256'] or p['parent_pack_id']!=pc['pack_id']:raise ValueError('Parent mismatch')
    if w['labels'][0]['state']!='visible' or w['labels'][0]['frame_id']!=282:raise ValueError('Expected reviewed visible frame282')
    verify_parent(parent)
    oldpack=read_json(pc['pack_path']);e=next(e for e in oldpack['events'] if e['event_id']=='youtube_wipe_table_e1')
    files=[pack,review,parent,ROOT/'scripts/run_rgb_tracker.py',Path(__file__).resolve()]
    prepared=ROOT/e['prepared']
    for name,key in [('rgb.npy','rgb_sha256'),('metadata.json','metadata_sha256'),('frame_mapping.csv','frame_mapping_sha256')]:
        if sha(prepared/name)!=p[key]:raise ValueError('Prepared data changed')
        files.append(prepared/name)
    if output.exists():raise ValueError('Preserve output; use fresh directory')
    output.mkdir(parents=True);jobs=[]
    for j in pc['jobs']:
        if j['event_id']!=e['event_id']:continue
        folder=output/j['model'];folder.mkdir();q=dict(e['query'],frame_id=282,x=w['labels'][0]['x'],y=w['labels'][0]['y'])
        query=folder/'queries.json';write_json(query,[q]);files.append(query)
        early=Path(j['output']);baseline=ROOT/j['baseline']
        for root in (early,baseline):files.extend([root/'predictions.npz',root/'run.json'])
        jobs.append(dict(model=j['model'],point_id=p['point_id'],early=str(early),baseline=str(baseline),output=str((folder/'run').resolve()),status='prepared',command=[sys.executable,str(ROOT/'scripts/run_rgb_tracker.py'),'--model',j['model'],'--clip',str(prepared),'--queries',str(query.resolve()),'--output',str((folder/'run').resolve()),'--max-frames',str(p['context_end']+1)]))
    c=dict(scope='Privileged fresh restart at reviewed frame282; not exact first reappearance, automatic recovery or continued model state.',pack=str(pack),review=str(review),parent_campaign=str(parent),window=w['id'],anchor=282,scored_frames=list(range(283,307)),inputs={str(f.resolve()):sha(f) for f in files},jobs=jobs)
    write_json(output/'campaign.json',c)


def execute(path):
    c=read_json(path);inputs(c)
    if not os.environ.get('SLURM_JOB_ID'):raise ValueError('Slurm GPU allocation required')
    if any(j['status']!='prepared' for j in c['jobs']):raise ValueError('Preserve prior attempts')
    for j in c['jobs']:
        j.update(status='running',slurm_job_id=os.environ['SLURM_JOB_ID']);write_json(path,c)
        with (Path(j['output']).parent/'inference.log').open('x') as f:result=subprocess.run(j['command'],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
        j.update(status='completed' if result.returncode==0 else 'failed',exit_code=result.returncode);write_json(path,c)
        if result.returncode:raise RuntimeError('Inference failed; see log')
        m=Path(j['output'])/'run.json';meta=read_json(m);meta.update(oracle=True,scope=c['scope'],review_sha256=sha(c['review']),query_mode='Privileged GT fresh restart at reviewed frame282, not certified first reappearance');write_json(m,meta)


def score(path):
    c=read_json(path);p,w=inputs(c);labels=w['labels'][1:];rows=[]
    if [r['frame_id'] for r in labels]!=c['scored_frames']:raise ValueError('Scoring timeline changed')
    for j in c['jobs']:
        if j['status']!='completed':raise ValueError('Incomplete job')
        ref=read_json(Path(j['early'])/'run.json');values={};hashes={}
        for name,folder in [('baseline',Path(j['baseline'])),('restart120',Path(j['early'])),('restart282',Path(j['output']))]:
            meta=read_json(folder/'run.json')
            for key in ('checkpoint_sha256','repo_commit','precision','internal_hw','visibility_threshold','seed'):
                if meta.get(key)!=ref.get(key):raise ValueError('Model mismatch: '+key)
            with np.load(folder/'predictions.npz') as z:
                k=list(map(str,z['point_ids'])).index(j['point_id'])
                if len(z['tracks'])!=p['context_end']+1:raise ValueError('Not full horizon')
                if name=='restart282':
                    q=w['labels'][0]
                    if not np.allclose(z['queries'][k],[282,q['x'],q['y']],atol=1e-4,rtol=0):raise ValueError('Wrong query')
                    if not np.isnan(z['tracks'][:282]).all() or z['visible'][:282].any():raise ValueError('Prequery not masked')
                values[name]=position_metrics(z['tracks'][:,k],z['visible'][:,k],labels,p['working_wh'])
            hashes[name]=sha(folder/'predictions.npz')
        q=w['labels'][0];values['hold282']=position_metrics(np.tile([q['x'],q['y']],(p['context_end']+1,1)),np.ones(p['context_end']+1,bool),labels,p['working_wh'])
        rows.append(dict(model=j['model'],metrics=values,prediction_sha256=hashes))
    report=dict(scope=c['scope'],anchor_excluded=True,scored_frames=c['scored_frames'],review_sha256=sha(c['review']),results=rows)
    write_json(path.parent/'comparison.json',report)
    print(report)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path);parser.add_argument('--campaign',type=Path);parser.add_argument('--execute',action='store_true');parser.add_argument('--score',action='store_true');a=parser.parse_args()
    if a.output:prepare(a.output)
    if a.execute:execute(a.campaign)
    if a.score:score(a.campaign)
