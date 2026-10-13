"""Merge disjoint main references, retaining original campaigns as provenance."""
import argparse, shutil, subprocess, sys, time
from pathlib import Path
from event_diagnostics import ROOT, read_json, write_json, sha
from evaluate_public_gt import report
from evaluate_public_gt_pairs import pairs
from public_gt_ensemble_diagnostic import report as ensemble
from public_gt_initialization_diagnostic import diagnose
from public_gt_reference_sensitivity import compare
from promote_public_gt_results import promote


def merge_campaigns(inputs, output):
    """Replace only old VR-v1 sources; never count two versions of one asset."""
    clips = {}; jobs = []; parents = {}; models = None
    for path in inputs:
        campaign = read_json(path); plan = read_json(campaign['plan'])
        model_set=plan.get('models',['tapnextpp','trackon2','cotracker3_online','alltracker'])
        if models is not None and models != model_set: raise ValueError('Unmatched model sets')
        models=model_set
        selected = {Path(s['path']).name: s for s in plan['clips']
                    if s['dataset'] != 'VR-Folding-rendered'}
        for name, spec in selected.items():
            if name in clips: raise ValueError('Repeated source alias: '+name)
            clips[name] = spec
        for j in campaign['jobs']:
            if j['clip'] not in selected: continue
            job = dict(j, parent_campaign=str(path), parent_campaign_sha256=sha(path))
            job.setdefault('output', str((path.parent/j['clip']/j['model']).relative_to(ROOT)))
            jobs.append(job)
        parents[str(path)] = sha(path)
    output.mkdir(parents=True, exist_ok=True)
    plan_path = output/'plan.json'
    write_json(plan_path, dict(protocol='public-material-gt-primary-v2',
        models=models, clips=list(clips.values()), scope='DOT + RoboTAP original frozen sources; same VR assets replaced by full material-ray-v2; no duplicate-version sample inflation'))
    campaign_path = output/'campaign.json'
    write_json(campaign_path, dict(plan=str(plan_path), plan_sha256=sha(plan_path),
        jobs=jobs, parent_campaign_hashes=parents, inference='unchanged outputs; this is a scored-source manifest merge, not new inference'))
    return campaign_path


def wait_campaign(path):
    while True:
        if path.exists():
            try:
                c = read_json(path); p = read_json(c['plan'])
            except ValueError:
                time.sleep(1); continue
            target = len(p['clips'])*len(p.get('models', ['tapnextpp','trackon2','cotracker3_online','alltracker']))
            if len(c['jobs']) == target and not any(j['status'] == 'running' for j in c['jobs']):
                if any(j['status'] not in ('completed','cached') for j in c['jobs']):
                    raise RuntimeError('Incomplete inference; preserve failures and review '+str(path))
                return
        time.sleep(5)


def finalize(root):
    root = root.resolve()
    for name in ['scale','controls','vr_ray_v2','vr_ray_v2_controls']:
        wait_campaign(root/name/'campaign.json')
    base = merge_campaigns([root/'scale/campaign.json',root/'vr_ray_v2/campaign.json'], root/'primary_baselines')
    controls = merge_campaigns([root/'controls/campaign.json',root/'vr_ray_v2_controls/campaign.json'], root/'primary_controls')
    cp = read_json(root/'controls_plan.json'); vp = read_json(root/'vr_ray_material_v2_controls_plan.json')
    old_vr = {Path(s['path']).name for s in read_json(root/'scale_plan.json')['clips'] if s['dataset']=='VR-Folding-rendered'}
    pair_plan = root/'primary_controls_plan.json'
    write_json(pair_plan, dict(protocol='public-material-gt-primary-v2', models=cp['models'],
        oracle_pairs=[p for p in cp['oracle_pairs'] if p['clip'] not in old_vr]+vp['oracle_pairs'],
        clips=read_json(root/'primary_controls/plan.json')['clips']))
    output = root/'primary_review'
    report([base,controls], output)
    pairs(base, controls, pair_plan, output)
    ensemble(base, output)
    diagnose(root/'primary_baselines/plan.json', base, output)
    compare(root/'scale/campaign.json', root/'vr_ray_material_v2_plan.json', output)
    # Let the original pipeline finish its own historical promotion before main-v2 replaces it.
    while True:
        p=root/'finalization.json'
        if p.exists():
            steps=read_json(p)
            if steps and steps[-1]['command'][0]=='promote_public_gt_results.py':
                if steps[-1]['exit_code']:raise RuntimeError('Historical promotion failed')
                break
        time.sleep(5)
    while not (root/'vr_review/report.json').exists():time.sleep(5)
    # Reuse identical cached MP4s; corrected aliases have unique IDs and separate GT.
    for campaign in [base, controls]:
        rows=read_json(campaign)['jobs']
        for j in rows:
            source_name=Path(j['parent_campaign']).parent.name
            source_roots=[root/'final_review',root/'vr_review']
            for cache in source_roots:
                source=cache/'overlays'/source_name/j['clip']/j['model']
                target=output/'overlays'/campaign.parent.name/j['clip']/j['model']
                if (source/'overlay.mp4').exists():
                    target.parent.mkdir(parents=True,exist_ok=True)
                    if not target.exists():target.symlink_to(source.resolve(),target_is_directory=True)
                    break
    report([base,controls], output, overlays=True)
    docs=ROOT/'docs/experiments/2026-10-13-public-gt'
    promote(output, docs, root)
    for src,name in [(base,'primary_baseline_campaign.json'),(controls,'primary_control_campaign.json'),
                     (root/'primary_baselines/plan.json','primary_baseline_plan.json'),
                     (pair_plan,'primary_controls_plan.json'),
                     (root/'vr_ray_material_v2_plan.json','vr_material_v2_plan.json')]:
        shutil.copy2(src,docs/name)
    for name in ['initial_foreground_diagnostic.json','reference_sensitivity.json']:
        shutil.copy2(output/name,docs/name)
    write_json(root/'primary_finalization.json',dict(status='completed',
        primary_report_sha256=sha(output/'report.json'), baseline_campaign_sha256=sha(base),
        controls_campaign_sha256=sha(controls), rows=len(read_json(output/'report.json')['rows']),
        reference='VR-material-ray-v2 replaces VR-v1 in primary source macros; artifacts from old references remain intact'))
    print('PRIMARY PUBLIC GT COMPLETE',flush=True)


if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True)
    finalize(p.parse_args().root)
