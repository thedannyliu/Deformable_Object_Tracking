"""Finish the authorized queued batch: score, render, contrast and promote evidence."""
import argparse,subprocess,sys,time
from pathlib import Path
from event_diagnostics import ROOT,read_json,write_json


def wait_complete(path,target):
    while True:
        if path.exists():
            c=read_json(path);done=sum(j['status'] in ['completed','cached','failed'] for j in c['jobs'])
            if done>=target and not any(j['status']=='running' for j in c['jobs']):return c
        time.sleep(10)

def run(root):
    root=root.resolve();steps=[]
    baseline=wait_complete(root/'scale/campaign.json',288)
    if any(j['status']=='failed' for j in baseline['jobs']):raise RuntimeError('Baseline failures require audit/retry before final promotion')
    commands=[['public_gt_ensemble_diagnostic.py','--campaign',root/'scale/campaign.json','--output',root/'diagnostics'],['evaluate_public_gt.py','--campaigns',root/'smoke_v2/campaign.json',root/'scale/campaign.json','--output',root/'final_review','--overlays']]
    # Finish full source overlays while queued control inference uses the GPU.
    for cmd in commands:
        with (root/(cmd[0]+'.log')).open('w') as f:r=subprocess.run([sys.executable,str(ROOT/'scripts'/cmd[0]),*map(str,cmd[1:])],stdout=f,stderr=subprocess.STDOUT,cwd=ROOT)
        steps.append(dict(command=list(map(str,cmd)),exit_code=r.returncode));write_json(root/'finalization.json',steps)
        if r.returncode:raise RuntimeError('Finalization failed: '+cmd[0])
    controls=wait_complete(root/'controls/campaign.json',188)
    if any(j['status']=='failed' for j in controls['jobs']):raise RuntimeError('Control failures require audit/retry before final promotion')
    commands=[['evaluate_public_gt.py','--campaigns',root/'smoke_v2/campaign.json',root/'scale/campaign.json',root/'controls/campaign.json','--output',root/'final_review','--overlays'],['evaluate_public_gt_pairs.py','--scale-campaign',root/'scale/campaign.json','--control-campaign',root/'controls/campaign.json','--plan',root/'controls_plan.json','--output',root/'final_review']]
    for cmd in commands:
        with (root/(cmd[0]+'_final.log')).open('w') as f:r=subprocess.run([sys.executable,str(ROOT/'scripts'/cmd[0]),*map(str,cmd[1:])],stdout=f,stderr=subprocess.STDOUT,cwd=ROOT)
        steps.append(dict(command=list(map(str,cmd)),exit_code=r.returncode));write_json(root/'finalization.json',steps)
        if r.returncode:raise RuntimeError('Finalization failed: '+cmd[0])
    import shutil
    shutil.copy2(root/'diagnostics/ensemble_candidate_ceiling.json',root/'final_review/ensemble_candidate_ceiling.json')
    cmd=['promote_public_gt_results.py','--report',root/'final_review','--docs',ROOT/'docs/experiments/2026-10-13-public-gt','--root',root]
    with (root/'promotion.log').open('w') as f:r=subprocess.run([sys.executable,str(ROOT/'scripts'/cmd[0]),*map(str,cmd[1:])],stdout=f,stderr=subprocess.STDOUT,cwd=ROOT)
    steps.append(dict(command=list(map(str,cmd)),exit_code=r.returncode));write_json(root/'finalization.json',steps)
    if r.returncode:raise RuntimeError('Evidence promotion failed')
    print('PUBLIC GT PIPELINE COMPLETE',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);run(p.parse_args().root)
