"""Matched DINOv3 Track-On2/R smoke, six-clip replay and timing-only expansion."""
import argparse, os, shutil, subprocess, sys, time
from pathlib import Path
from event_diagnostics import ROOT, read_json, write_json, sha
from run_public_gt_campaign import campaign
from finalize_primary_public_gt import wait_campaign, merge_campaigns
from evaluate_public_gt import report, bootstrap

MODELS=['trackon2_dinov3','trackonr']


def check_jobs(jobs):
    if any(j['status'] not in ('completed','cached') for j in jobs):
        raise RuntimeError('Matched DINOv3 attempt failed; retain logs and diagnose, not a result')


def run(root,budget):
    root=root.resolve();out=root/'dinov3_matching';out.mkdir(parents=True,exist_ok=True)
    assert (root/'dinov3_access_ready.json').exists()
    sources=[s for s in read_json(root/'scale_plan.json')['clips'] if s['dataset']!='VR-Folding-rendered']+read_json(root/'vr_ray_material_v2_plan.json')['clips']
    datasets=sorted({s['dataset'] for s in sources})
    smoke=[next(s for s in sources if s['dataset']==d and s['split'] in ('development','smoke_development')) for d in datasets]
    write_json(out/'predeclared_sources.json',dict(clips=sources,smoke=smoke,models=MODELS,budget_seconds=budget,scope='same source/query/reference and DINOv3 backbone; source counts determined from development timing only, no metric-outcome selection'))
    smoke_plan=out/'smoke_plan.json';write_json(smoke_plan,dict(clips=smoke,models=MODELS,protocol='public-material-gt-dinov3-matched-v1'))
    wait_campaign(root/'vr_ray_v2_controls/campaign.json')
    jobs=campaign(smoke_plan,out/'smoke');check_jobs(jobs)
    registry=read_json(ROOT/'results/tracker_comparison_jobs.json')['clips']
    own_plan=out/'six_clip_plan.json'
    own=[dict(path=s['prepared'],queries=s['queries'],source_group=name,dataset='six human development clips',split='development') for name,s in registry.items()]
    write_json(own_plan,dict(clips=own,models=MODELS,protocol='original-six-human-queries-dinov3-matched-v1'))
    check_jobs(campaign(own_plan,out/'six_clips'))
    # Existing sparse/dense scorer expects model/clip layout. Aliases preserve raw run paths.
    own_root=out/'six_clips'
    for model in MODELS:
        for name in registry:
            alias=own_root/model/name;alias.parent.mkdir(parents=True,exist_ok=True)
            if not alias.exists():alias.symlink_to((own_root/name/model).resolve(),target_is_directory=True)
    with (out/'six_clip_evaluation.log').open('w') as f:
        result=subprocess.run([sys.executable,str(ROOT/'scripts/evaluate_relocalization.py'),'--root',str(own_root),'--methods',*MODELS],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
    if result.returncode:raise RuntimeError('Six-clip scorer failed; preserve log')
    write_json(out/'smoke_ready.json',dict(status='completed',public_smoke_jobs=6,six_clip_jobs=12,scope='models now GPU validated; allow serialized verifier phase next'))
    # Learn elapsed time before any test metric is used for source selection.
    fits={}
    for model in MODELS:
        overhead=[];rates=[]
        for job in jobs:
            if job['model']!=model:continue
            r=read_json(ROOT/job['output']/'run.json');overhead.append(max(0,job['process_end_to_end_seconds']-r['forward_seconds']));rates.append(r['forward_seconds']/r['frames_run'])
        fits[model]=dict(process_intercept_seconds=max(overhead),forward_seconds_per_frame=max(rates))
    remaining=[s for s in sources if s not in smoke];queues={d:[s for s in remaining if s['dataset']==d] for d in datasets};ordered=[]
    while any(queues.values()):
        for d in datasets:
            if queues[d]:ordered.append(queues[d].pop(0))
    selected=[];estimated=0.
    for s in ordered:
        frames=len(read_json(ROOT/s['path']/'metadata.json')['source_frame_ids'])
        cost=2*sum(f['process_intercept_seconds']+f['forward_seconds_per_frame']*frames for f in fits.values())
        if estimated+cost<=budget:selected.append(s);estimated+=cost
    plan=out/'scale_plan.json';write_json(plan,dict(clips=selected,models=MODELS,protocol='public-material-gt-dinov3-matched-v1',scope='development timing-only count decision; same-reference same-backbone comparisons'))
    write_json(out/'runtime_decision.json',dict(fits=fits,twofold_margin=True,budget_seconds=budget,forecast_scale_seconds=estimated,selected_source_count=len(selected)+len(smoke),available_source_count=len(sources),excluded_source_groups=[s['source_group'] for s in ordered if s not in selected],smoke_process_seconds=sum(j['process_end_to_end_seconds'] for j in jobs),scope='separate synchronized frame loop from process/load overhead; conservative maxima across3development sources, no test-score tuning'))
    while not (root/'verifier_custom4/completion.json').exists():time.sleep(5)
    check_jobs(campaign(plan,out/'scale'))
    # Compare exactly the same chosen sources to existing DINOv2/other teacher systems.
    parent=merge_campaigns([root/'scale/campaign.json',root/'vr_ray_v2/campaign.json'],out/'baseline_sources')
    chosen=smoke+selected;names={Path(s['path']).name for s in chosen};matched_plan=out/'matched_baseline_plan.json'
    write_json(matched_plan,dict(clips=chosen,models=['tapnextpp','trackon2','cotracker3_online','alltracker'],protocol='public-material-gt-dinov3-matched-v1'))
    b=read_json(parent);matched=out/'matched_baseline_campaign.json';write_json(matched,dict(plan=str(matched_plan),jobs=[j for j in b['jobs'] if j['clip'] in names],parent_campaign_sha256=sha(parent)))
    review=out/'review';report([matched,out/'smoke/campaign.json',out/'scale/campaign.json'],review)
    data=read_json(review/'report.json');effects=[]
    for d in datasets:
        rows=[r for r in data['rows'] if r['dataset']==d and r['split']=='heldout'];by={(r['source_group'],r['model']):r for r in rows};groups=sorted({r['source_group'] for r in rows})
        if not groups:continue
        for a,b in [('trackonr','trackon2_dinov3'),('trackon2_dinov3','trackon2')]:
            values=[by[g,a]['metrics']['pck']['4']-by[g,b]['metrics']['pck']['4'] for g in groups]
            effects.append(dict(dataset=d,comparison=a+' minus '+b,effect=bootstrap(values),groups=groups))
    write_json(review/'matched_effects.json',dict(scope='Exploratory paired source bootstrap. R-vs-DINOv3-2 is backbone/architecture/config matched; DINOv3-2-vs-DINOv2-2 compares released systems and does not isolate encoder alone because training/checkpoints differ.',rows=effects))
    # Existing main overlays can be reused; new matched-model outputs need fresh overlays.
    for j in read_json(parent)['jobs']:
        if j['clip'] not in names:continue
        src=root/'primary_review/overlays/primary_baselines'/j['clip']/j['model'];target=review/'overlays'/out.name/j['clip']/j['model']
        if (src/'overlay.mp4').exists():
            target.parent.mkdir(parents=True,exist_ok=True)
            if not target.exists():target.symlink_to(src.resolve(),target_is_directory=True)
    report([matched,out/'smoke/campaign.json',out/'scale/campaign.json'],review,overlays=True)
    docs=ROOT/'docs/experiments/2026-10-13-public-gt'
    for source,name in [(review/'report.json','dinov3_matched_results.json'),(review/'matched_effects.json','dinov3_matched_effects.json'),(out/'runtime_decision.json','dinov3_runtime_decision.json'),(own_root/'evaluation.json','dinov3_six_clip_evaluation.json'),(root/'dinov3_access_ready.json','dinov3_backbone_provenance.json')]:shutil.copy2(source,docs/name)
    lines=['# Matched DINOv3 Track-On2 and Track-On-R','','Released models use the same pinned ViT-S+ backbone, native config/query budget and reference attention. No GT after initial query, no quantization or training. R-vs-DINOv3-2 compares different released task-training checkpoints; older DINOv2-vs-DINOv3 systems also differ in training, so that comparison is not an encoder-only ablation.','','| Dataset | Model | Held-out sources | PCK4 | Correct+visible4 |','|---|---|---:|---:|---:|']
    for s in data['summary']:lines.append(f"| {s['dataset']} | {s['model']} | {s['pck4']['groups']} | {s['pck4']['mean']:.1%} | {s['correct_visible4']['mean']:.1%} |")
    lines+=['','Counts frozen from development runtime, not outcomes. Source-matched95% paired descriptive intervals in matched_effects; no primary-family confirmatory claim. The six human clips remain development, sparse/dense references separated. Temporal access remains causal memory72 for the two new models.','','[Overlay review](../../../results/public_gt_20261013/dinov3_matching/review/review.html). [Six-clip measured results](dinov3_six_clip_evaluation.json).']
    (docs/'DINOV3_MATCHED_RESULTS.md').write_text('\n'.join(lines)+'\n')
    write_json(out/'completion.json',dict(status='completed',public_jobs=2*len(chosen),six_clip_jobs=12,report_sha256=sha(review/'report.json')))
    print('MATCHED DINOv3 PIPELINE COMPLETE',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--budget-seconds',type=int,default=7200);a=p.parse_args()
    try:run(a.root,a.budget_seconds)
    except Exception:
        write_json(a.root/'dinov3_matching/smoke_ready.json',dict(status='failed',scope='release verifier queue; inspect preserved matching-campaign logs'))
        write_json(a.root/'dinov3_matching/completion.json',dict(status='failed',scope='no completed result claimed'))
        raise
