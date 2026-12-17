from tracking_benchmark import repository_relative_path
from tracking_benchmark.dispatch import module_for_script
"""Serialized GPU batch with source/config fingerprints, immutable attempts and timing."""
import argparse,json,os,subprocess,sys,time
from pathlib import Path
from tracking_benchmark.core.event_diagnostics import ROOT,sha,write_json,read_json

MODELS=['tapnextpp','trackon2','cotracker3_online','alltracker']

def campaign(plan,output):
    output=output.resolve();plan=plan.resolve()
    output.mkdir(parents=True,exist_ok=True);jobs=[];plan_hash=sha(plan)
    manifest=read_json(plan)
    for spec in manifest['clips']:
        clip=ROOT/spec['path']
        deadline=time.monotonic()+900
        while not (clip/'metadata.json').exists() and time.monotonic()<deadline:time.sleep(2)
        if not (clip/'metadata.json').exists():
            jobs.append(dict(clip=clip.name,status='data_unavailable',source_group=spec['source_group']));write_json(output/'campaign.json',dict(plan=str(plan),plan_sha256=plan_hash,jobs=jobs));continue
        for model in manifest.get('models',MODELS):
            queries=ROOT/spec['queries'] if 'queries' in spec else clip/'queries.json'
            folder=output/clip.name/model;job=dict(clip=clip.name,dataset=spec['dataset'],source_group=spec['source_group'],split=spec['split'],model=model,plan_sha256=plan_hash)
            if (folder/'run.json').exists() and (folder/'predictions.npz').exists():
                record=read_json(folder/'run.json');assert record['query_sha256']==sha(queries);job.update(status='cached',output=str(repository_relative_path(folder, ROOT)),run_sha256=sha(folder/'run.json'),predictions_sha256=sha(folder/'predictions.npz'));jobs.append(job);continue
            if folder.exists():
                n=1
                while folder.with_name(model+f'_attempt{n}').exists():n+=1
                folder=folder.with_name(model+f'_attempt{n}')
            script='run_trackonr_baseline.py' if model in ['trackonr','trackon2_dinov3'] else 'run_relocalization_baseline.py' if model in ['tapnextpp','trackon2'] else 'run_rgb_tracker.py'
            cmd=[sys.executable,'-m',module_for_script(script),'--model',model,'--clip',str(clip),'--queries',str(queries),'--output',str(folder)]
            log=output/(clip.name+'_'+folder.name+'.log');env=os.environ.copy();env['PYTHONPATH']=os.pathsep.join([str(p) for p in [ROOT/'results/relocalization_deps',ROOT/'results/public_gt_deps'] if p.is_dir()]+([env['PYTHONPATH']] if env.get('PYTHONPATH') else []));env.setdefault('SLURM_CPUS_PER_TASK','4');env.setdefault('OMP_NUM_THREADS','4');env.setdefault('OPENBLAS_NUM_THREADS','4')
            t=time.monotonic();job.update(status='running',command=cmd,output=str(repository_relative_path(folder, ROOT)),log=str(repository_relative_path(log, ROOT)));jobs.append(job);write_json(output/'campaign.json',dict(plan=str(plan),plan_sha256=plan_hash,jobs=jobs))
            with log.open('w') as f:r=subprocess.run(cmd,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,env=env)
            job.update(exit_code=r.returncode,process_end_to_end_seconds=time.monotonic()-t,status='completed' if r.returncode==0 else 'failed')
            if r.returncode==0:
                job.update(run_sha256=sha(folder/'run.json'),predictions_sha256=sha(folder/'predictions.npz'))
            write_json(output/'campaign.json',dict(plan=str(plan),plan_sha256=plan_hash,jobs=jobs));print(spec['dataset'],clip.name,model,job['status'],round(job['process_end_to_end_seconds'],2),flush=True)
    return jobs

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--plan',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();campaign(a.plan,a.output)
