"""Promote compact source-level evidence and plots; raw videos/working logs stay local."""
import argparse,csv,json,shutil
from pathlib import Path
import numpy as np
from event_diagnostics import ROOT,read_json,write_json,sha


def promote(report_root,doc_root,scale_root,controls_root=None):
    doc_root.mkdir(parents=True,exist_ok=True);report=read_json(report_root/'report.json')
    compact=[]
    for r in report['rows']:
        compact.append({k:v for k,v in r.items() if k!='run_provenance'})
    write_json(doc_root/'results.json',dict(scope=report['scope'],rows=compact,summary=report['summary'],paired_initialization=report['paired_initialization'],source_campaign_hashes=report['source_campaign_hashes']))
    with (doc_root/'per_source_metrics.csv').open('w',newline='') as f:
        fields=['dataset','source_group','split','model','control','position_count','pck4','correct_visible4','stationary_pck4','large_displacement_count','large_displacement_pck4','delta_avg','AJ','missing_rate','process_seconds','reappearance_events','AJ_RD','AJ_RD_points','AJ_RD_record_events']
        w=csv.DictWriter(f,fieldnames=fields,lineterminator='\n');w.writeheader()
        for r in report['rows']:
            m=r['metrics'];rd=m.get('AJ_RD',{});w.writerow(dict(dataset=r['dataset'],source_group=r['source_group'],split=r['split'],model=r['model'],control=r['control'],position_count=m['position_count'],pck4=m['pck']['4'],correct_visible4=m['correct_visible4'],stationary_pck4=m['stationary_pck4'],large_displacement_count=m['large_displacement_count'],large_displacement_pck4=m['large_displacement_pck4'],delta_avg=m['delta_avg'],AJ=m['average_jaccard'],missing_rate=m['missing_rate'],process_seconds=r['process_end_to_end_seconds'],reappearance_events=len(r['events']),AJ_RD=(rd.get('values') or {}).get('AJ_RD'),AJ_RD_points=rd.get('point_count'),AJ_RD_record_events=rd.get('eligible_record_events')))
    provenance=[dict(clip=r['clip'],model=r['model'],control=r['control'],run=r['run'],run_provenance=r['run_provenance']) for r in report['rows']];write_json(doc_root/'run_provenance.json',provenance)
    for name in ['runtime_scale_decision.json','scale_plan.json','source_selection.json','controls_plan.json','trackonr_access.json','dinov3_access_ready.json']:
        p=scale_root/name
        if p.exists():shutil.copy2(p,doc_root/name)
    lines=['# Public-GT material tracking results','','Measured results for custom frame-zero query subsets. DOT is reconstructed mesh reference/geometric self-visibility; VR is a new cloth-only fixed-camera render; material-ray-v2 supersedes the original pixel-proxy reference when present; RoboTAP is released human-assisted2D tracks. Dataset scores are separate. No ranking against official full benchmarks.','','## Completion and timing','']
    for name in ['smoke_v2','scale','controls','vr_ray_v2','vr_ray_v2_controls']:
        p=scale_root/name/'campaign.json'
        if p.exists():
            c=read_json(p);counts={s:sum(x['status']==s for x in c['jobs']) for s in ['completed','cached','failed','running','data_unavailable']};lines.append(f'- {name}: {counts}.')
    lines+=['','Times are child-process end-to-end (imports/model loading, preprocessing/inference, saving/checksums); overlays excluded. Native synchronized core time is available for AllTracker/CoTracker3; native settings/temporal access differ. GPU inference is serialized. CPU acquisition/rendering may overlap host timing. Cold-start first TAPNext++/Track-On2 processes are separated from warm forecasts.','','## Held-out group macro PCK@4','','| Dataset | Model | Groups | PCK4 mean / 95% bootstrap CI | Correct+visible4 | Large-displacement PCK4 |','|---|---|---:|---|---|---|']
    def fmt(b):return 'not applicable' if b is None else f"{b['mean']:.1%} (n=1; CI not estimable)" if b['ci95'] is None else f"{b['mean']:.1%} [{b['ci95'][0]:.1%}, {b['ci95'][1]:.1%}] (n={b['groups']})"
    for s in report['summary']:lines.append(f"| {s['dataset']} | {s['model']} | {s['pck4']['groups']} | {fmt(s['pck4'])} | {fmt(s['correct_visible4'])} | {fmt(s['large_displacement_pck4'])} |")
    lines+=['','Groups are motion/trial units; garment independence is unknown for DOT and objects can recur across Robo trials. VR uses distinct garment IDs. Confidence intervals are descriptive source bootstrap, not proof of general significance; no frame/point pseudo-replication. All tests are relative to source-reference validity.','','## Initialization perturbation','','Exact vs prescribed x-offset8 normalized pixels retains ORIGINAL material-point GT. Queries in exact condition are generated from same-frame GT. This demonstrates initialization sensitivity and failures despite correct inputs, but cannot determine whether the original six human queries were wrong.','','| Dataset | Model | Paired groups | Exact minus offset PCK4 / CI |','|---|---|---:|---|']
    for s in report['paired_initialization']:lines.append(f"| {s['dataset']} | {s['model']} | {s['effect']['groups']} | {fmt(s['effect'])} |")
    lines+=['','Paired primary-effect JSON additionally contains the predeclared maximum12-comparison family-adjusted99.583% bootstrap bounds (10000resamples). Descriptive95% intervals alone are not a familywise significance claim. Oracle reappearance and motion controls are separated.']
    for name in ['oracle_pairs.json','ensemble_candidate_ceiling.json']:
        p=report_root/name
        if p.exists():shutil.copy2(p,doc_root/name);lines.append(f'\n[{name}]({name}) — separately privileged diagnosis; not deployable-method score.')
    lines+=['','## Re-detection and visual review','','Official AJ_RD from pinned TAPNext++ code is evaluated only on fully known visibility/finite GT point timelines. Unknown bands are never mapped hidden. Eligible-event durations and source denominators accompany scores; no-events means unavailable, not zero. Exported-frame units differ from capture FPS.','','[Local overlay review](../../../{review_path}). GTgreen, predictionmagenta (hollow=predictedhidden), ambiguous GTyellow. Full source IDs/queries/hashes in local quality_manifest and versioned source manifest. User exports public_gt_qualitative_review.json; save under results/public_gt_20261013/. Qualitative notes do not silently change GT.','','Pending: licensed DINOv3 ViT-S+ for Track-On-R student and matching DINOv3 Track-On2. User has requested access and will notify. Official verifier uses a CoTracker3 CNN and is independently queued; see VERIFIER_RESULTS.md only once actual inference completes. No pending model result is claimed. DINOv3 Track-On2 must be matched to Track-On-R when claiming training effects.','','Evidence: [source metrics](per_source_metrics.csv), [results](results.json), [run provenance](run_provenance.json), [protocol](PROTOCOL.md).']
    review_path=str((report_root/'review.html').resolve().relative_to(ROOT));lines=[x.replace('{review_path}',review_path) for x in lines]
    (doc_root/'RESULTS.md').write_text('\n'.join(lines)+'\n')
    plot(report,doc_root)

def plot(report,out):
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    datasets=sorted({x['dataset'] for x in report['summary']});fig,axs=plt.subplots(1,max(len(datasets),1),figsize=(5*max(len(datasets),1),4),squeeze=False)
    for ax,d in zip(axs[0],datasets):
        rows=[x for x in report['summary'] if x['dataset']==d]
        for i,r in enumerate(rows):
            b=r['pck4'];ax.errorbar(i,b['mean']*100,yerr=[[max(0,(b['mean']-b['ci95'][0])*100)],[max(0,(b['ci95'][1]-b['mean'])*100)]],fmt='o',capsize=4)
        ax.set_xticks(range(len(rows)),[x['model'] for x in rows],rotation=35,ha='right');ax.set_ylim(0,105);ax.set_title(d);ax.set_ylabel('PCK@4 (%)');ax.grid(alpha=.2)
    fig.suptitle('Custom query subsets; source-level bootstrap 95% CI');fig.tight_layout();fig.savefig(out/'heldout_pck4.png',dpi=160);plt.close(fig)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--report',type=Path,required=True);p.add_argument('--docs',type=Path,required=True);p.add_argument('--root',type=Path,required=True);a=p.parse_args();promote(a.report,a.docs,a.root)
