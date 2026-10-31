"""Two compact tables from completed, common-cohort VR predictions; no inference feedback."""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import time
import numpy as np
from tracking_benchmark.evaluation.metrics import evaluate
from tracking_benchmark.evaluation.vr_official_metrics import score as official_score, provenance as official_provenance, official_function
from tracking_benchmark.campaigns.vr_fair_worker import ROOT, MODELS, sha, write

CATEGORIES=['Tshirt','Trousers','Top','Skirt']
LABELS={'cotracker3_online':'CoTracker3 online','alltracker':'AllTracker','tapnextpp':'TAPNext++',
        'trackonr':'Track-On-R','bootstapir':'BootsTAPIR','taptrv3':'TAPTRv3 R18'}
TEMPORAL={'cotracker3_online':'window lookahead','alltracker':'window lookahead',
          'tapnextpp':'causal','trackonr':'causal','bootstapir':'offline','taptrv3':'causal'}


def reappearance_windows(visible,known,inside,minimum_hidden=3,window=5):
    """Known in-frame self-occlusion only; unknown/out-of-frame breaks event eligibility."""
    result=[]
    for j in range(visible.shape[1]):
        hidden=0
        for t in range(len(visible)):
            if not known[t,j] or not inside[t,j]: hidden=0;continue
            if not visible[t,j]: hidden+=1;continue
            if hidden>=minimum_hidden and t+window<=len(visible):
                mask=visible[t:t+window,j]&known[t:t+window,j]&inside[t:t+window,j]
                if mask.all():result.append((j,t,t+window))
            hidden=0
    return result


def score_arrays(gt,pred,queries,wh):
    tracks=np.asarray(pred['tracks']);ref=np.asarray(gt['tracks']);W,H=wh
    assert tracks.shape==ref.shape
    m=evaluate(ref,gt['visible'],tracks,pred['visible'],queries[:,0],W,H,
               gt['position_labeled'],gt['visibility_labeled'])
    upstream=official_score(gt,pred,queries,wh)
    pairs=[('delta_avg','average_pts_within_thresh'),('average_jaccard','average_jaccard'),
           ('occlusion_accuracy','occlusion_accuracy')]
    for local,official in pairs:
        if m[local] is not None:
            np.testing.assert_allclose(m[local],upstream[official],atol=1e-12,rtol=1e-10)
        m[local]=upstream[official]
    for threshold in [1,2,4,8,16]:
        k=str(threshold)
        if m['pck'][k] is not None:
            np.testing.assert_allclose(m['pck'][k],upstream['pts_within_'+k],atol=1e-12,rtol=1e-10)
        m['pck'][k]=upstream['pts_within_'+k]
        m['jaccard'][k]=upstream['jaccard_'+k]
    m['official_tapvid']=upstream
    after=np.arange(len(ref))[:,None]>queries[None,:,0]
    valid=after&gt['visible']&gt['visibility_labeled']&gt['position_labeled']
    finite=np.isfinite(tracks).all(-1)
    error=np.linalg.norm((tracks-ref)*[256/W,256/H],axis=-1);error[~finite]=np.inf
    initial=ref[queries[:,0].astype(int),np.arange(len(queries))]
    displacement=np.linalg.norm((ref-initial)*[256/W,256/H],axis=-1)
    moving=valid&(displacement>=16)
    inside=np.isfinite(ref).all(-1)&(ref[...,0]>=0)&(ref[...,0]<W)&(ref[...,1]>=0)&(ref[...,1]<H)
    events=reappearance_windows(gt['visible'],gt['visibility_labeled'],inside)
    post=np.zeros_like(valid)
    for j,start,end in events:post[start:end,j]=True
    post &= valid
    good=(error<4);cv=good&pred['visible']
    def fraction(x,mask):return float(x[mask].mean()) if mask.any() else None
    m.update(correct_visible4=fraction(cv,valid),moving_pck4=fraction(good,moving),
             moving_count=int(moving.sum()),reappearance_pck4=fraction(good,post),
             reappearance_correct_visible4=fraction(cv,post),reappearance_count=int(post.sum()),
             reappearance_events=len(events),known_visibility_fraction=float(gt['visibility_labeled'].mean()))
    hold=np.repeat(queries[None,:,1:],len(ref),axis=0)
    stationary=evaluate(ref,gt['visible'],hold,np.ones_like(gt['visible']),queries[:,0],W,H,
                        gt['position_labeled'],gt['visibility_labeled'])
    stationary_good=np.linalg.norm((hold-ref)*[256/W,256/H],axis=-1)<4
    m.update(stationary_delta_avg=stationary['delta_avg'],stationary_pck4=stationary['pck']['4'],
             stationary_moving_pck4=fraction(stationary_good,moving),
             stationary_reappearance_pck4=fraction(stationary_good,post))
    return m


def stratified(values,seed=0,n=2000):
    """Equal category, then asset weight; resample assets, never paired render conditions."""
    grouped=defaultdict(list)
    for category,value in values:
        if value is not None and np.isfinite(value):grouped[category].append(float(value))
    if not grouped:return None
    cats=[c for c in CATEGORIES if c in grouped]
    estimate=float(np.mean([np.mean(grouped[c]) for c in cats]))
    rng=np.random.default_rng(seed);samples=np.zeros(n)
    for c in cats:
        x=np.array(grouped[c]);samples+=x[rng.integers(0,len(x),(n,len(x)))].mean(1)/len(cats)
    return dict(mean=estimate,ci95=np.quantile(samples,[.025,.975]).tolist(),assets=sum(map(len,grouped.values())),
                category_counts={c:len(grouped[c]) for c in cats},scope='equal category macro, asset-stratified descriptive bootstrap',seed=seed,resamples=n)


def collect(root):
    rows=[];failures=[]
    for path in sorted((root/'job_results').glob('*/*.json')):
        job=json.loads(path.read_text())
        if job['status']!='completed':failures.append(job);continue
        if job['split']!='evaluation':continue
        cache=root/'scores_official_v1'/job['model']/path.name
        if cache.exists():row=json.loads(cache.read_text())
        else:
            clip=ROOT/job['path'];folder=ROOT/job['output'];meta=json.loads((clip/'metadata.json').read_text())
            assert sha(clip/'gt.npz')==job['gt_sha256'] and sha(clip/'queries.json')==job['query_sha256']
            gt=np.load(clip/'gt.npz');pred=np.load(folder/'predictions.npz')
            assert list(map(str,pred['point_ids']))==list(map(str,gt['point_ids']))
            qs=json.loads((clip/'queries.json').read_text());q=np.array([[v['frame_id'],v['x'],v['y']] for v in qs])
            np.testing.assert_allclose(pred['queries'],q,atol=1e-4,rtol=0)
            official_queries=official_function('sample_queries_first')(~gt['visible'].T,
                              gt['tracks'].transpose(1,0,2),np.empty((0,)))['query_points'][0]
            np.testing.assert_allclose(official_queries,q[:,[0,2,1]],atol=1e-4,rtol=0)
            row=dict(model=job['model'],group=job['source_group'],category=job['category'],condition=job['condition'],
                     metrics=score_arrays(gt,pred,q,meta['working_wh']),process_seconds=job['process_seconds'],
                     gt_sha256=job['gt_sha256'],query_sha256=job['query_sha256'],
                     predictions_sha256=sha(folder/'predictions.npz'),output=job['output'],path=job['path'])
            row['official_first_query_check']='passed; preserved original input queries'
            write(cache,row)
        rows.append(row)
    return rows,failures


def report(root,docs):
    rows,failures=collect(root)
    mapping={(r['group'],r['condition'],r['model']):r for r in rows}
    groups=sorted({r['group'] for r in rows if all((r['group'],c,m) in mapping for c in ['uniform','texture'] for m in MODELS)})
    bycat={c:sorted(g for g in groups if g.split('_')[1]==c) for c in CATEGORIES}
    # Balanced common cohort only; outcome-independent frozen source order determines prefixes.
    frozen=root/'frozen_evaluation_plan.json'
    expected=None
    if frozen.exists():
        plan=json.loads(frozen.read_text());expected=plan['evaluation_assets']
        order={r['group']:i for i,r in enumerate(plan['assets'])}
        for c in bycat:bycat[c].sort(key=lambda g:order[g])
    minimum=min(map(len,bycat.values()))
    cohort=[g for c in CATEGORIES for g in bycat[c][:minimum]]
    if not cohort:
        write(root/'report_status.json',dict(status='waiting_for_balanced_six_model_common_cohort',
              completed_evaluation_runs=len(rows),complete_assets_by_category={k:len(v) for k,v in bycat.items()},failures=len(failures)))
        return None
    # Require all preceding frozen assets for a reported prefix; a slow early asset cannot be skipped.
    if frozen.exists():
        for c in CATEGORIES:
            prefix=[r['group'] for r in plan['assets'] if r['category']==c and r['split']=='evaluation'][:minimum]
            if prefix!=bycat[c][:minimum]:return None
    summaries=[]
    for model in MODELS:
        result=dict(model=model,temporal_access=TEMPORAL[model],conditions={})
        for condition in ['uniform','texture']:
            selected=[mapping[g,condition,model] for g in cohort]
            metrics={k:stratified([(r['category'],r['metrics'].get(k)) for r in selected]) for k in
                     ['delta_avg','average_jaccard','correct_visible4','moving_pck4','reappearance_pck4',
                      'reappearance_correct_visible4','occlusion_accuracy','missing_rate','epe_256_finite']}
            metrics['pck4']=stratified([(r['category'],r['metrics']['pck']['4']) for r in selected])
            metrics['reappearance_events']=sum(r['metrics']['reappearance_events'] for r in selected)
            metrics['reappearance_position_samples']=sum(r['metrics']['reappearance_count'] for r in selected)
            result['conditions'][condition]=metrics
        result['texture_delta']=stratified([(mapping[g,'uniform',model]['category'],
              mapping[g,'texture',model]['metrics']['delta_avg']-mapping[g,'uniform',model]['metrics']['delta_avg']) for g in cohort])
        summaries.append(result)
    completed=expected==len(cohort) and not failures
    data=dict(status='completed' if completed else 'partial_balanced_common_cohort',cohort=cohort,assets=len(cohort),
              assets_per_category=minimum,expected_evaluation_assets=expected,summary=summaries,
              completed_evaluation_runs=len(rows),failed_attempts=failures,updated_unix=time.time(),
              source_metrics_csv='per_asset_metrics.csv',report_adapter_sha256=sha(__file__),
              official_metric_provenance=official_provenance())
    write(root/'report.json',data);docs.mkdir(parents=True,exist_ok=True);write(docs/'results.json',data)
    def display(x,ci=False):
        if x is None:return 'N/A'
        v=f"{100*x['mean']:.2f}"
        if ci:v+=f" [{100*x['ci95'][0]:.2f}, {100*x['ci95'][1]:.2f}]"
        return v
    text=['# VR-Folding: Six-Model Results','','Status: **'+data['status']+'**. '+str(len(cohort))+
          ' evaluation assets ('+str(minimum)+' per garment category), paired uniform/textured renders. Same 16 queries and source frames for all six systems. Synthetic cloth-only RGB; no hands.',
          '', f"Scored-source coverage: {len(cohort)}/3887 ({100*len(cohort)/3887:.2f}%) of motion groups found in the cached release inventory; {len(cohort)}/3896 ({100*len(cohort)/3896:.2f}%) against the paper's reported folding-sequence count. Four separate development assets are excluded from scores. This custom RGB subset is not the official test split; paired appearances do not double source coverage.",
          '', '## Table 1. Overall tracking and appearance effect', '',
          'Official TAP-Vid function: AJ = Average Jaccard; delta average = mean PCK at 1/2/4/8/16 normalized pixels; OA = occlusion accuracy. Values are percentages. Complete labels use original trajectory arrays; unknown labels use an explicitly documented validity adapter. These are custom VR-Folding RGB inputs, not the official GarmentTracking 3D protocol.', '',
          '| System | Temporal access | Uniform AJ | Uniform delta avg | Uniform OA | Textured AJ | Textured delta avg | Textured OA |',
          '|---|---|---:|---:|---:|---:|---:|---:|']
    for s in summaries:
        cells=[display(s['conditions'][c][k]) for c in ['uniform','texture'] for k in ['average_jaccard','delta_avg','occlusion_accuracy']]
        text.append('| '+LABELS[s['model']]+' | '+s['temporal_access']+' | '+' | '.join(cells)+' |')
    stationary=stratified([(mapping[g,'uniform',MODELS[0]]['category'],
                            mapping[g,'uniform',MODELS[0]]['metrics']['stationary_delta_avg']) for g in cohort])
    text.append(f"| Stationary position control | no tracking | — | {display(stationary)} | — | — | {display(stationary)} | — |")
    data['stationary_delta_avg']=stationary
    write(root/'report.json',data);write(docs/'results.json',data)
    text+=['','## Table 2. Large motion and reappearance','','Cells show **uniform / textured**, percentages. Large motion: >=16 normalized pixels from initialization. Reappearance: first five known-visible exports after >=3 known-hidden, in-frame exports. Position and correct+visible are separate.', '',
           '| System | Large-motion PCK@4 | Reappearance PCK@4 | Reappearance correct+visible@4 | Texture delta effect [95% CI] |',
           '|---|---:|---:|---:|---:|']
    for s in summaries:
        cells=[' / '.join(display(s['conditions'][c][k]) for c in ['uniform','texture']) for k in
               ['moving_pck4','reappearance_pck4','reappearance_correct_visible4']]
        cells.append(display(s['texture_delta'],True))
        text.append('| '+LABELS[s['model']]+' | '+' | '.join(cells)+' |')
    first=summaries[0]['conditions']['uniform']
    text+=['',f"Reappearance coverage: {first['reappearance_events']} events, {first['reappearance_position_samples']} scored point-frame samples; "
           f"{0 if first['reappearance_pck4'] is None else first['reappearance_pck4']['assets']} eligible assets. N/A means no eligible reference, not zero accuracy.",
           '', 'All statistics weight categories equally, then assets. GT-visible positions are scored even when the prediction is hidden; missing predictions fail. Temporal access and native internal settings differ; do not interpret this table as a controlled memory-mechanism or speed ranking.',
           '', '[Protocol](PROTOCOL.md) · [Per-asset metrics](per_asset_metrics.csv) · [Machine-readable results](results.json)', '']
    (docs/'RESULTS.md').write_text('\n'.join(text))
    selected=[r for r in rows if r['group'] in cohort]
    fields=['model','group','category','condition','delta_avg','pck4','moving_pck4','reappearance_pck4',
            'reappearance_correct_visible4','occlusion_accuracy','missing_rate','position_count','moving_count',
            'reappearance_events','gt_sha256','query_sha256','predictions_sha256']
    with (docs/'per_asset_metrics.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=fields,lineterminator='\n');w.writeheader()
        for r in selected:
            v={k:r[k] for k in fields if k in r};v.update({k:r['metrics'].get(k) for k in fields if k in r['metrics']});v['pck4']=r['metrics']['pck']['4'];w.writerow(v)
    write(root/'report_status.json',{k:data[k] for k in ['status','assets','assets_per_category','expected_evaluation_assets','completed_evaluation_runs','updated_unix']})
    return data


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True)
    p.add_argument('--docs',type=Path,required=True);p.add_argument('--watch-seconds',type=int,default=0)
    a=p.parse_args();deadline=time.monotonic()+a.watch_seconds
    while True:
        r=report(a.root,a.docs)
        if not a.watch_seconds or (r and r['status']=='completed') or time.monotonic()>=deadline:break
        time.sleep(30)
