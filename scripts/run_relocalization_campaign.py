"""Sequential bounded six-clip baseline campaign, preserving every attempt."""
import argparse,subprocess,sys,os
from pathlib import Path
from event_diagnostics import ROOT,read_json,write_json,sha
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--model',required=True);p.add_argument('--output',required=True,type=Path);a=p.parse_args();manifest=read_json(ROOT/'results/tracker_comparison_jobs.json');a.output.mkdir(parents=True,exist_ok=False);jobs=[]
 for clip,s in manifest['clips'].items():
  cmd=[sys.executable,str(ROOT/'scripts/run_relocalization_baseline.py'),'--model',a.model,'--clip',str(ROOT/s['prepared']),'--queries',str(ROOT/s['queries']),'--output',str((a.output/clip).resolve())];job=dict(clip=clip,command=cmd,status='running');jobs.append(job);write_json(a.output/'campaign.json',dict(model=a.model,job_id=os.environ.get('SLURM_JOB_ID'),adapter_sha256=sha(ROOT/'scripts/run_relocalization_baseline.py'),jobs=jobs))
  with (a.output/f'{clip}.log').open('x') as log:r=subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
  job.update(status='completed' if r.returncode==0 else 'failed',exit_code=r.returncode);write_json(a.output/'campaign.json',dict(model=a.model,job_id=os.environ.get('SLURM_JOB_ID'),adapter_sha256=sha(ROOT/'scripts/run_relocalization_baseline.py'),jobs=jobs));print(clip,job['status'],flush=True)
  if r.returncode:raise RuntimeError('Baseline failed; inspect log')
