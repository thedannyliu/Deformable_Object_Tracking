"""Development gates, timing-only fresh source decision and paired H200 campaign."""
import argparse, os, shutil, time
from datetime import datetime
from pathlib import Path
import numpy as np
from event_diagnostics import ROOT, read_json, write_json, sha
from run_public_gt_campaign import campaign
from evaluate_material_cue_controls import evaluate_campaign, MODELS


def completed(path, count=None):
    if not path.exists(): return False
    jobs = read_json(path)['jobs']
    if any(j['status'] in ('failed', 'data_unavailable') for j in jobs): raise RuntimeError(f'Failed development gate: {path}')
    return (count is None or len(jobs) == count) and bool(jobs) and all(j['status'] in ('completed', 'cached') for j in jobs)


def specification(path, split):
    m = read_json(path / 'metadata.json')
    return dict(path=str(path.relative_to(ROOT)), dataset=m['dataset'], source_group=m['source_group'], split=split)


def development_with_reuse(root):
    original = root / 'development/campaign.json'; base = read_json(original); plan = read_json(base['plan']); clips = list(plan['clips']); jobs = list(base['jobs'])
    historical = []
    public = ROOT / 'results/public_gt_20261013'
    for p in [public/'vr_ray_v2/campaign.json', public/'dinov3_matching/smoke/campaign.json', public/'dinov3_matching/scale/campaign.json']:
        if p.exists(): historical.extend(read_json(p)['jobs'])
    for path in sorted((ROOT / 'data/material_cue_controls_v1/development').glob('uniform_*/metadata.json')):
        clip=path.parent; meta=read_json(path)
        if meta['cue_condition'] != 'uniform': continue
        parent=Path(meta['cue_parent']); clips.append(specification(clip, 'development'))
        assert sha(clip/'rgb.npy') == sha(parent/'rgb.npy') and sha(clip/'gt.npz') == sha(parent/'gt.npz')
        for model in MODELS:
            matches=[j for j in historical if j['clip']==parent.name and j['model']==model and j['status'] in ('completed','cached')]
            if len(matches)!=1: raise RuntimeError(f'Expected one existing uniform run: {parent.name}/{model}')
            raw=matches[0]; folder=ROOT/raw['output']; record=read_json(folder/'run.json')
            assert record['query_sha256']==sha(parent/'queries.json')
            p=np.load(folder/'predictions.npz'); q=np.array([[r['frame_id'],r['x'],r['y']] for r in read_json(clip/'queries.json')])
            np.testing.assert_allclose(p['queries'],q,atol=1e-4,rtol=0)
            jobs.append(dict(raw,clip=clip.name,status='cached',reuse_reason='exact RGB/GT byte hashes and numeric query/IDs matched; original run/provenance not rewritten',original_clip=parent.name))
    plan_path=root/'development_matched_plan.json';write_json(plan_path,dict(clips=clips,models=MODELS,protocol='material-cue-update-v1'))
    path=root/'development_matched_campaign.json';write_json(path,dict(plan=str(plan_path),jobs=jobs,parent_campaign_sha256=sha(original)))
    return path


def run(root, budget):
    root=root.resolve();root.mkdir(parents=True,exist_ok=True)
    while not completed(root/'development/campaign.json',12):time.sleep(5)
    dev=development_with_reuse(root)
    # Runtime fitting only. No fresh model score read before fixed sample count.
    rates={}; cold=[]; devjobs=read_json(root/'development/campaign.json')['jobs']
    for model in MODELS:
        all_jobs=[j for j in devjobs if j['model']==model]
        # Fixed timing-only warmup rule: first successful invocation per model is
        # startup/warmup, all subsequent development invocations fit steady cost.
        # Keep its measured cost; never exclude an invocation by its score.
        assert len(all_jobs)>=3
        cold.append(dict(model=model,process_seconds=all_jobs[0]['process_end_to_end_seconds'],run=all_jobs[0]['output']))
        xs=all_jobs[1:]; records=[read_json(ROOT/j['output']/'run.json') for j in xs]
        # TAPNext++ older adapter reports model-wall including load, not an isolated
        # forward loop. Use that inclusive wall conservatively and name the scope.
        measured=[r.get('forward_seconds',r['wall_seconds']) for r in records]
        rates[model]=dict(overhead=max(max(0,j['process_end_to_end_seconds']-v) for j,v in zip(xs,measured)), per_frame=max(v/r['frames_run'] for v,r in zip(measured,records)), measured_scope='synchronized forward loop' if all('forward_seconds' in r for r in records) else 'inclusive model wall, including model load; conservative per-frame forecast')
    while not (root/'fresh_preparation_complete.json').exists():time.sleep(5)
    allocation=read_json(root/'allocation.json')
    seconds_left=datetime.fromisoformat(allocation['end_time_local']).timestamp()-time.time()
    effective_budget=min(budget,max(0,seconds_left-1200))
    sources=read_json(root/'fresh_source_plan.json')['clips']; selected=[];cost=0
    # Category round-robin, deterministic prefix of reference-valid frozen list.
    queues={c:[s for s in sources if s['category']==c] for c in sorted({s['category'] for s in sources})}; ordered=[]
    while any(queues.values()):
        for c in queues:
            if queues[c]:ordered.append(queues[c].pop(0))
    for s in ordered:
        frames=read_json(ROOT/s['reference']/'metadata.json')['frames']
        estimate=2*sum(4*r['overhead']+8*frames*r['per_frame'] for r in rates.values())
        if cost+estimate>effective_budget:break
        selected.append(s);cost+=estimate
    if not selected:raise RuntimeError('No complete paired source fits timing budget')
    clips=[]
    for s in selected:
        for path in sorted((ROOT/'data/material_cue_controls_v1/fresh').glob('*_'+s['group']+'/metadata.json')):clips.append(specification(path.parent,'fresh_confirmation'))
    assert len(clips)==4*len(selected)
    plan=root/'fresh_gpu_plan.json';write_json(plan,dict(clips=clips,models=MODELS,protocol='material-cue-update-v1',frozen_source_plan_sha256=sha(root/'fresh_source_plan.json'),source_selection='development timing only, before any fresh inference',input_asset_count=len(selected)))
    write_json(root/'runtime_decision.json',dict(rates=rates,cold_start_warmup=cold,requested_budget_seconds=budget,effective_budget_seconds=effective_budget,remaining_allocation_seconds=seconds_left,overlay_reserve_seconds=1200,forecast_with_2x_margin_seconds=cost,selected_assets=len(selected),available_assets=len(sources),excluded_for_time=[s['group'] for s in ordered[len(selected):]],job_id=os.environ.get('SLURM_JOB_ID'),host=os.uname().nodename,development_hardware='H200; cached uniform controls remain H100 provenance',scope='counts fixed from runtime and allocation budget, never fresh outcomes; first invocation per model warmup reported separately, all subsequent invocations fit max cost'))
    print('FRESH PLAN FROZEN',len(selected),'assets',len(clips)*2,'jobs',round(cost),'seconds conservative',flush=True)
    # Development diagnostics may be inspected only after fresh count/config frozen.
    evaluate_campaign(dev,root/'development_review',overlays=True)
    jobs=campaign(plan,root/'fresh')
    if any(j['status'] not in ('completed','cached') for j in jobs):raise RuntimeError('Fresh paired campaign incomplete; retain attempts')
    result=evaluate_campaign(root/'fresh/campaign.json',root/'fresh_review',overlays=True)
    docs=ROOT/'docs/experiments/2026-10-13-material-cues';docs.mkdir(parents=True,exist_ok=True)
    for path,name in [(root/'fresh_review/report.json','results.json'),(root/'runtime_decision.json','runtime_decision.json'),(root/'fresh_source_plan.json','fresh_source_plan.json'),(root/'reference_quality.json','reference_quality.json'),(plan,'fresh_gpu_plan.json'),(root/'fresh/campaign.json','campaign.json'),(root/'development_review/report.json','development_results.json')]:shutil.copy2(path,docs/name)
    lines=['# Paired material cue and repeated-update results','','Same original timestamps, material IDs, camera, lighting, GT and initial queries. Procedural material texture and repeated identical images are controlled synthetic inputs. Independent unit: asset-motion. Two released causal trackers; no training.','','| Primary candidate-union contrast | Eligible sources | Difference (pp) | Family-adjusted 97.5% CI (pp) |','|---|---:|---:|---|']
    for c in result['contrasts']:
        if not c['primary']:continue
        e=c['effect']
        if e is None:lines.append(f"| {c['comparison']} | 0 | n/a | n/a |");continue
        ci=e.get('familywise_ci');ci='n/a' if ci is None else f'[{100*ci[0]:.2f}, {100*ci[1]:.2f}]'
        lines.append(f"| {c['comparison']} | {e['groups']} | {100*e['mean']:.2f} | {ci} |")
    lines+=['','Candidate union uses GT for scoring and is not a deployable selector. Correct+visible and per-model outcomes are separate. Repeats change compute and memory time span without adding physical observations; this is not an isolated FPS intervention. Artificial texture gains do not establish real-world transfer. Raw attempts and overlays remain local.','','[Overlay review](../../../results/material_cue_controls_20261013/fresh_review/review.html). See results.json for per-source denominators and secondary outcomes.']
    (docs/'RESULTS.md').write_text('\n'.join(lines)+'\n')
    write_json(root/'completion.json',dict(status='completed',fresh_assets=len(selected),fresh_jobs=len(jobs),development_new_jobs=12,report_sha256=sha(root/'fresh_review/report.json')))
    print('MATERIAL CUE PIPELINE COMPLETE',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--budget-seconds',type=int,default=14400);a=p.parse_args()
    try:run(a.root,a.budget_seconds)
    except Exception:
        write_json(a.root/'completion.json',dict(status='failed',scope='Inspect immutable attempts; submitted/completed partial jobs are not a completed paired result'))
        raise
