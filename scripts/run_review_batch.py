"""Run predeclared additional model inputs; resume only completed outputs."""
import argparse,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--model',required=True);p.add_argument('--suite',choices=['dot','six'],required=True);a=p.parse_args()
inputs=[]
if a.suite=='dot':
    for scene in ['C01','C05']:
        for stride in [1,2,3,6]:
            base=ROOT/f'results/3d_audit_phase2/dot/{scene}/stride{stride}'
            inputs.append((base/'clip',base/'clip/queries.json',base/a.model))
else:
    for clip in ['aloha_high_ep000_5to10','youtube_cloth','youtube_wipe_table','rigid_yellow_block','rigid_patterned_tray','rigid_rubiks_cube']:
        directory=next((ROOT/'data').glob(f'*/{clip}/metadata.json')).parent
        prior=next((ROOT/'results').glob(f'{clip}_alltracker_*/queries.json'))
        inputs.append((directory,prior,ROOT/f'results/review_20260917/{clip}/{a.model}'))
for clip,qs,out in inputs:
    if (out/'run.json').exists():continue
    subprocess.run([sys.executable,str(ROOT/'scripts/run_review_tracker.py'),'--model',a.model,'--clip',str(clip),'--queries',str(qs),'--output',str(out)],cwd=ROOT,check=True)
