import json,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1];p=root/'results/tracker_comparison_jobs.json';m=json.loads(p.read_text());base=next(x for x in m['methods'] if x['id']=='vggt_tapip3d_progressive')
dino=next((x for x in m['methods'] if x['id']=='dino_support'),None)
if dino is None:
 dino={'id':'dino_support','label':'DINO support + VGGT/TAPIP3D (paired probes)','runs':{}};m['methods'].append(dino)
for clip,spec in m['clips'].items():
 if clip in dino['runs']:continue
 run=root/base['runs'][clip]['path'];meta=json.load(open(run/'run.json'));geometry=meta['geometry_cache'];assert (Path(geometry)/'geometry.npz').exists()
 job=int(subprocess.check_output(['sbatch','--parsable','scripts/run_dino_audit.sbatch',clip,spec['prepared'],geometry],cwd=root,text=True).strip().split(';')[0])
 dino['runs'][clip]={'path':f'results/{clip}_dino_support_{job}','job_id':job,'selection':f'results/{clip}_dino_selection_{job}','automatic_run':f'results/{clip}_dino_auto_{job}','joint_run':f'results/{clip}_dino_joint_{job}'}
 p.write_text(json.dumps(m,indent=2));print(clip,job,flush=True)
