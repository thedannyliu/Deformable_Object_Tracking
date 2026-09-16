"""Register and submit the completed rigid clips, persisting each job immediately."""
import json,subprocess,shutil
from pathlib import Path
root=Path(__file__).resolve().parents[1]
p=root/'results/tracker_comparison_jobs.json';m=json.loads(p.read_text())
archive=root/'results/comparison_20260907_3clips';archive.mkdir(exist_ok=True)
for name in ['tracker_comparison_jobs.json','common_metrics.json','common_metrics.csv','common_metrics.html','common_pck.png']:
 src=root/'results'/name
 if src.exists() and not (archive/name).exists():shutil.copy2(src,archive/name)
clips=['rigid_yellow_block','rigid_patterned_tray','rigid_rubiks_cube'];methods={x['id']:x for x in m['methods']}
for clip in clips:
 m['clips'][clip]={'prepared':f'data/rigid_prepared/{clip}','reference':f'annotations/completed/{clip}_annotator_A.csv','queries':f'annotations/completed/{clip}_queries.json'}
 for model in ['cotracker3_online','bootstapir','alltracker','vggt_tapip3d_progressive']:
  if clip in methods[model]['runs']:continue
  cmd=['sbatch','--parsable','scripts/run_vggt_tapip3d.sbatch',clip,'annotator_A'] if model.startswith('vggt') else ['sbatch','--parsable','scripts/run_rgb_tracker.sbatch',model,clip]
  job=int(subprocess.check_output(cmd,cwd=root,text=True).strip().split(';')[0]);tag='vggt_tapip3d' if model.startswith('vggt') else model
  methods[model]['runs'][clip]={'path':f'results/{clip}_{tag}_{job}','job_id':job}
  if model.startswith('vggt'):methods['vggt_tapip3d_continuous']['runs'][clip]={'path':f'results/{clip}_vggt_tapip3d_continuous_{job}','job_id':job}
  p.write_text(json.dumps(m,indent=2));print(clip,model,job,flush=True)
