"""Queue corrected VR reference after existing GPU jobs; keep v1 artifacts stable."""
import argparse,os,subprocess,sys,time
from pathlib import Path
from event_diagnostics import ROOT,read_json,write_json,sha
from run_public_gt_campaign import campaign
from prepare_public_gt_controls import prepare as prepare_controls


def complete(path,target):
    while True:
        if path.exists():
            try:c=read_json(path)
            except ValueError:time.sleep(1);continue
            if sum(j['status'] in ['completed','cached','failed'] for j in c['jobs'])>=target and not any(j['status']=='running' for j in c['jobs']):return
        time.sleep(5)

def run(root):
    root=root.resolve();sel=read_json(ROOT/'data/vr_folding/subset_v2/selection.json');clips=[]
    for j,g in enumerate(sel['groups']):
        source=ROOT/'data/public_gt_v2'/('vr_material_v2_'+g)
        while not (source/'metadata.json').exists():time.sleep(3)
        p=ROOT/'data/public_gt_v2'/('vr_ray_material_v2_'+g);p.mkdir(parents=True,exist_ok=True)
        if not (p/'metadata.json').exists():
            for name in ['rgb.npy','gt.npz']:(p/name).symlink_to((source/name).resolve())
            meta=read_json(source/'metadata.json');meta.update(clip_id=p.name,input_alias_provenance=str(source))
            qs=read_json(source/'queries.json')
            for q in qs:q['clip_id']=p.name
            write_json(p/'queries.json',qs);quality=read_json(source/'quality.json');quality['query_sha256']=sha(p/'queries.json');write_json(p/'quality.json',quality);write_json(p/'metadata.json',meta)
        clips.append(dict(path=str(p.relative_to(ROOT)),dataset='VR-Folding-rendered-material-ray-v2',source_group=g,split='development' if j<2 else 'heldout'))
    plan=root/'vr_ray_material_v2_plan.json';write_json(plan,dict(protocol='public-material-gt-vr-ray-v2',models=['tapnextpp','trackon2','cotracker3_online','alltracker'],clips=clips,scope='GT visibility correction and all available exported frames for same10assets; not new independent sources or tuned method'))
    cplan=root/'vr_ray_material_v2_controls_plan.json';prepare_controls(plan,cplan)
    complete(root/'controls/campaign.json',188)
    campaign(plan,root/'vr_ray_v2')
    campaign(cplan,root/'vr_ray_v2_controls')
    env=os.environ.copy();env['PYTHONPATH']=str(ROOT/'results/public_gt_deps')+os.pathsep+str(ROOT/'results/relocalization_deps')
    cmds=[['evaluate_public_gt.py','--campaigns',root/'vr_ray_v2/campaign.json',root/'vr_ray_v2_controls/campaign.json','--output',root/'vr_review','--overlays'],['evaluate_public_gt_pairs.py','--scale-campaign',root/'vr_ray_v2/campaign.json','--control-campaign',root/'vr_ray_v2_controls/campaign.json','--plan',cplan,'--output',root/'vr_review'],['public_gt_ensemble_diagnostic.py','--campaign',root/'vr_ray_v2/campaign.json','--output',root/'vr_review']]
    for cmd in cmds:
        with (root/(cmd[0]+'_vr_v2_final.log')).open('w') as f:r=subprocess.run([sys.executable,str(ROOT/'scripts'/cmd[0]),*map(str,cmd[1:])],stdout=f,stderr=subprocess.STDOUT,env=env)
        if r.returncode:raise RuntimeError(str(cmd))
    print('VR RAY V2 PIPELINE COMPLETE',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);run(p.parse_args().root)
