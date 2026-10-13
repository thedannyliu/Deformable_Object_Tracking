"""Serialize verifier after current GPU queue; scale from timing, not scores."""
import argparse, os, subprocess, sys, time
from pathlib import Path
from event_diagnostics import ROOT, read_json, write_json, sha
from finalize_primary_public_gt import wait_campaign, merge_campaigns
from evaluate_public_gt import report, bootstrap

MODELS=['tapnextpp','trackon2','cotracker3_online','alltracker']


def execute(spec, lookup, root):
    clip=ROOT/spec['path']; folder=root/'runs'/clip.name/'verifier_custom4'
    folder.parent.mkdir(parents=True,exist_ok=True)
    if folder.exists():
        n=1
        while folder.with_name(folder.name+f'_attempt{n}').exists():n+=1
        folder=folder.with_name(folder.name+f'_attempt{n}')
    candidates=[lookup[clip.name,m] for m in MODELS]
    manifest=root/'candidates'/f'{clip.name}.json'
    manifest.parent.mkdir(parents=True,exist_ok=True)
    write_json(manifest,dict(candidates=candidates,scope='unchanged frozen four-track pool; GT is not supplied to verifier'))
    cmd=[sys.executable,str(ROOT/'scripts/run_public_gt_verifier.py'),'--clip',str(clip),'--candidates',str(manifest),'--output',str(folder),'--cnn-chunk','16']
    job=dict(clip=clip.name,model='verifier_custom4',source_group=spec['source_group'],dataset=spec['dataset'],split=spec['split'],command=cmd,output=str(folder.relative_to(ROOT)))
    env=os.environ.copy();env.update(PYTHONPATH=str(ROOT/'results/relocalization_deps')+os.pathsep+str(ROOT/'results/public_gt_deps'),OMP_NUM_THREADS='4',OPENBLAS_NUM_THREADS='4',SLURM_CPUS_PER_TASK='4')
    log=root/f'{clip.name}_{folder.name}.log';tic=time.monotonic()
    with log.open('w') as f:r=subprocess.run(cmd,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,env=env)
    job.update(exit_code=r.returncode,status='completed' if r.returncode==0 else 'failed',process_end_to_end_seconds=time.monotonic()-tic,log=str(log.relative_to(ROOT)))
    if r.returncode==0:job.update(predictions_sha256=sha(folder/'predictions.npz'),run_sha256=sha(folder/'run.json'))
    print('VERIFIER',clip.name,round(job['process_end_to_end_seconds'],2),flush=True)
    return job


def run(root,budget):
    root=root.resolve();out=root/'verifier_custom4';out.mkdir(parents=True,exist_ok=True)
    source_specs=[s for s in read_json(root/'scale_plan.json')['clips'] if s['dataset']!='VR-Folding-rendered']+read_json(root/'vr_ray_material_v2_plan.json')['clips']
    datasets=sorted({s['dataset'] for s in source_specs})
    smoke=[next(s for s in source_specs if s['dataset']==d and s['split'] in ('development','smoke_development')) for d in datasets]
    write_json(out/'predeclared_sources.json',dict(clips=source_specs,smoke=smoke,budget_process_seconds=budget,forecast_margin=2,scope='source order and development smoke fixed before verifier outcomes; size chosen from smoke timing only, no outcome-driven selection'))
    wait_campaign(root/'vr_ray_v2_controls/campaign.json')
    if (root/'dinov3_matching/requested.json').exists():
        while not (root/'dinov3_matching/smoke_ready.json').exists():time.sleep(5)
    base=merge_campaigns([root/'scale/campaign.json',root/'vr_ray_v2/campaign.json'],out/'baseline_sources')
    lookup={(j['clip'],j['model']):j for j in read_json(base)['jobs']}
    jobs=[];ratios={};chosen=list(smoke)
    plan=out/'plan.json'
    def save():
        write_json(plan,dict(models=['verifier_custom4'],clips=chosen,protocol='public-material-gt-verifier-custom4-v1'))
        write_json(out/'campaign.json',dict(plan=str(plan),plan_sha256=sha(plan),jobs=jobs,baseline_campaign_sha256=sha(base)))
    save()
    for s in smoke:
        j=execute(s,lookup,out);jobs.append(j);save()
        if j['exit_code']:raise RuntimeError('Verifier smoke failed; recorded '+j['log'])
        frames=len(read_json(ROOT/s['path']/'metadata.json')['source_frame_ids'])
        ratios[s['dataset']]=j['process_end_to_end_seconds']/frames
    remaining=[s for s in source_specs if s not in smoke]
    # Source balance is deterministic. Fit forecast from timings; no metric is read.
    queues={d:[s for s in remaining if s['dataset']==d] for d in datasets}
    ordered=[]
    while any(queues.values()):
        for d in datasets:
            if queues[d]:ordered.append(queues[d].pop(0))
    used=sum(j['process_end_to_end_seconds'] for j in jobs);selected=[]
    for s in ordered:
        frames=len(read_json(ROOT/s['path']/'metadata.json')['source_frame_ids'])
        estimate=ratios[s['dataset']]*frames*2
        if used+estimate<=budget:selected.append(s);used+=estimate
    chosen+=selected;save()
    write_json(out/'runtime_decision.json',dict(budget_seconds=budget,development_process_seconds_per_frame=ratios,forecast_with_twofold_margin_seconds=used,selected_source_count=len(chosen),available_source_count=len(source_specs),excluded_source_groups=[s['source_group'] for s in ordered if s not in selected],selection='deterministic source-balanced order and timing budget only; not based on scores'))
    for s in selected:
        j=execute(s,lookup,out);jobs.append(j);save()
        if j['exit_code']:raise RuntimeError('Verifier failed; recorded '+j['log'])
    # Baseline comparisons use exactly the selected source set, never full vs subset macros.
    names={Path(s['path']).name for s in chosen};bc=read_json(base);bp=out/'matched_baseline_plan.json'
    write_json(bp,dict(models=MODELS,clips=chosen,protocol='public-material-gt-verifier-custom4-v1'))
    matched=out/'matched_baseline_campaign.json'
    write_json(matched,dict(plan=str(bp),plan_sha256=sha(bp),jobs=[j for j in bc['jobs'] if j['clip'] in names],parent_campaign_sha256=sha(base)))
    review=out/'review';report([matched,out/'campaign.json'],review)
    data=read_json(review/'report.json');contrasts=[]
    for d in datasets:
        rows=[r for r in data['rows'] if r['dataset']==d and r['split']=='heldout']
        by={(r['source_group'],r['model']):r for r in rows}
        for baseline in MODELS:
            groups=sorted({r['source_group'] for r in rows})
            values=[by[g,'verifier_custom4']['metrics']['pck']['4']-by[g,baseline]['metrics']['pck']['4'] for g in groups]
            if values:contrasts.append(dict(dataset=d,baseline=baseline,verifier_minus_baseline_pck4=bootstrap(values),source_groups=groups))
    write_json(review/'verifier_paired_effects.json',dict(scope='Additional exploratory comparisons with source-matched custom4 teacher pool; 95% descriptive paired bootstrap, no primary familywise significance claim',rows=contrasts))
    # Reuse primary baseline overlays if already complete; render only unavailable media.
    for j in bc['jobs']:
        if j['clip'] not in names:continue
        src=root/'primary_review/overlays/primary_baselines'/j['clip']/j['model']
        target=review/'overlays'/out.name/j['clip']/j['model']
        if (src/'overlay.mp4').exists():
            target.parent.mkdir(parents=True,exist_ok=True)
            if not target.exists():target.symlink_to(src.resolve(),target_is_directory=True)
    report([matched,out/'campaign.json'],review,overlays=True)
    import shutil
    docs=ROOT/'docs/experiments/2026-10-13-public-gt';docs.mkdir(parents=True,exist_ok=True)
    for src,name in [(review/'report.json','verifier_results.json'),(review/'verifier_paired_effects.json','verifier_paired_effects.json'),(out/'runtime_decision.json','verifier_runtime_decision.json'),(out/'predeclared_sources.json','verifier_source_plan.json')]:shutil.copy2(src,docs/name)
    lines=['# Released verifier on a custom four-tracker pool','','Official verifier checkpoint with complete strict tensor validation. CNN features require no DINOv3. Cached teachers: TAPNext++, DINOv2 Track-On2, CoTracker3 online, AllTracker. This is an offline full-sequence selector; majority visibility is separate from the selected coordinate. It is not the official six-teacher leaderboard or Track-On-R student. No GT is used by inference.','','| Dataset | Model | Held-out groups | PCK4 | Correct+visible4 |','|---|---|---:|---:|---:|']
    for s in data['summary']:lines.append(f"| {s['dataset']} | {s['model']} | {s['pck4']['groups']} | {s['pck4']['mean']:.1%} | {s['correct_visible4']['mean']:.1%} |")
    lines+=['','Descriptive source bootstrap and paired effects are in the JSON artifacts. VR eight assets remains exploratory. Teacher inference cost must be added to verifier cost; cached-teacher inference is not free at deployment. FP32 reference attention is not a compiled-kernel throughput claim.','','[Overlay review](../../../results/public_gt_20261013/verifier_custom4/review/review.html).']
    (docs/'VERIFIER_RESULTS.md').write_text('\n'.join(lines)+'\n')
    write_json(out/'completion.json',dict(status='completed',jobs=len(jobs),report_sha256=sha(review/'report.json')))
    print('VERIFIER PIPELINE COMPLETE',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--budget-seconds',type=int,default=7200)
    a=p.parse_args()
    try:run(a.root,a.budget_seconds)
    except Exception:
        write_json(a.root/'verifier_custom4/completion.json',dict(status='failed',scope='inspect preserved campaign/logs; no completed result claimed'))
        raise
