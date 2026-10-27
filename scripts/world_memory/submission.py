"""Quota-aware deferred submission of the registered secondary experiment graph."""
from pathlib import Path
import shlex
import subprocess
import time

from .core import ROOT,code_version,read_json,sha256,specification_hash,write_json


class JobSubmitter:
    def __init__(self,code,output):
        self.code=Path(code).resolve();self.output=Path(output)
        self.output.mkdir(parents=True,exist_ok=True)
        self.registry=self.output/'jobs.json'
        self.jobs=read_json(self.registry) if self.registry.exists() else []
        self.version=read_json(self.code/'snapshot.json')

    @staticmethod
    def pending_dependencies(ids):
        if not ids:return []
        result=subprocess.run(['sacct','-n','-X','-P','-j',','.join(ids),'--format=JobIDRaw,State,ExitCode'],
                              text=True,capture_output=True,check=True)
        states={}
        for line in result.stdout.splitlines():
            fields=line.split('|')
            if len(fields)>=3:states[fields[0]]=(fields[1].split()[0],fields[2])
        pending=[]
        for job in ids:
            state,exit_code=states.get(job,('UNKNOWN',''))
            if state=='COMPLETED' and exit_code=='0:0':continue
            if state in ['FAILED','CANCELLED','TIMEOUT','OUT_OF_MEMORY','NODE_FAIL']:
                raise RuntimeError(f'Upstream job {job} is {state}; do not submit its descendants')
            pending.append(job)
        return pending

    def submit(self,name,args,*,gpu=None,hours=4,dependencies=(),cpu=False,tracker=False,dependency_type='afterok',cpu_cores=8,memory_gb=32):
        wrapper='run_cpu.sbatch' if cpu else 'run_tracker.sbatch' if tracker else 'run.sbatch'
        wrapper_path=ROOT/'scripts/world_memory'/wrapper
        partition=None if cpu else ('ice-gpu' if gpu in ['h100','h200'] else 'coc-gpu')
        request=dict(name=name,args=[str(x) for x in args],gpu=gpu,hours=hours,cpu=cpu,tracker=tracker,
                     partition=partition,
                     dependencies=[str(x) for x in dependencies],
                     dependency_type=dependency_type,cpu_cores=cpu_cores,memory_gb=memory_gb,wrapper_sha256=sha256(wrapper_path),
                     frozen_code=str(self.code),code=self.version)
        signature=specification_hash(request)
        previous=next((item for item in self.jobs if item['name']==name),None)
        if previous:
            if previous['request_sha256']!=signature:raise ValueError(f'Registered submission changed: {name}')
            return previous['job']
        started=time.monotonic()
        while True:
            deps=self.pending_dependencies(list(dependencies)) if dependency_type=='afterok' else list(dependencies)
            command=['sbatch','--parsable',f'--job-name={name}',f'--time={hours:02d}:00:00']
            if partition:command.append(f'--partition={partition}')
            if deps:command.append('--dependency='+dependency_type+':'+':'.join(deps))
            command.extend([f'--cpus-per-task={cpu_cores}',f'--mem={memory_gb}G'] if cpu else [f'--gres=gpu:{gpu}:1'])
            command.extend([str(ROOT/'scripts/world_memory'/wrapper),str(self.code),*request['args']])
            result=subprocess.run(command,cwd=ROOT,text=True,capture_output=True)
            if result.returncode==0:
                job=result.stdout.strip().split(';')[0]
                if not job.isdecimal():raise RuntimeError('Unexpected sbatch response')
                item=dict(name=name,job=job,request=request,request_sha256=signature,command=command,
                          literal_command=shlex.join(command),dependencies=deps,submitted_unix=time.time())
                self.jobs.append(item);write_json(self.registry,self.jobs)
                with (self.output/'commands.sh').open('a') as log:log.write(f'# {name}: job{job}, sbatch exit0\n{shlex.join(command)}\n\n')
                print('SUBMITTED',name,job,flush=True)
                return job
            write_json(self.output/'last_submission_failure.json',dict(name=name,command=command,exit_code=result.returncode,
                       stderr=result.stderr,elapsed_seconds=time.monotonic()-started))
            error=result.stderr.lower()
            if 'submitjob' not in error or 'limit' not in error:raise RuntimeError(result.stderr.strip())
            if time.monotonic()-started>5400:raise TimeoutError('Submission quota remained full; accepted jobs and commands preserved')
            print('WAITING FOR SUBMISSION QUOTA',name,flush=True);time.sleep(30)


def submit_secondary(primary_config,output):
    import fcntl
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    with (output/'submission.lock').open('a+') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise RuntimeError('This secondary dispatcher is already running') from None
        return _submit_secondary(primary_config,output)


def _submit_secondary(primary_config,output):
    output=Path(output);code=Path(__file__).resolve().parents[2]
    primary=read_json(ROOT/'results/world_memory/primary_report_v3/COMPLETION.json')
    if primary['status']!='passed':raise RuntimeError('Primary independent audit is not complete')
    for kind in ['rigid','rope']:
        if read_json(ROOT/'results/world_memory/cost_diagnostics_v1'/kind/'report.json')['status']!='passed':
            raise RuntimeError('Primary E6 matched-device cost profiling is incomplete')
    acquisition=read_json(ROOT/'results/world_memory/secondary/transfer_acquisition/acquisition.json')
    if acquisition['status']!='completed':raise RuntimeError('Secondary artifact acquisition is incomplete')
    for record in acquisition['records']:
        if sha256(ROOT/record['destination'])!=record['sha256']:raise ValueError('Acquired artifact changed')
    config=code/'cloth_pipeline.json'
    cloth_manifest=ROOT/read_json(config)['cohorts']['cloth']['dataset_manifest']
    if read_json(cloth_manifest)['generator_sha256']!=sha256(code/'scripts/world_memory/cloth.py'):
        raise ValueError('Cloth manifest and frozen generator differ')
    submitter=JobSubmitter(code,output)
    try:
        for kind in ['rigid','rope']:
            for seed in range(3):
                submitter.submit(f'wm-cf-extra-{kind}-s{seed}',
                    ['counterfactual-supplement','--config',primary_config,'--output',ROOT/'results/world_memory/e5_supplement_v1',
                     '--kind',kind,'--training-seed',seed],gpu='h100' if seed==1 else 'h200',hours=4)
        submitter.submit('wm-rigid-pose',['rigid-pose','--config',primary_config,
                         '--output',ROOT/'results/world_memory/rigid_pose_v1'],cpu=True,hours=4)
        submitter.submit('wm-visual-review',['visual-review','--config',primary_config,
                         '--output',ROOT/'results/world_memory/visual_review_v1'],cpu=True,hours=2)
        submitter.submit('wm-trajectory-metrics',['trajectory-metrics','--config',primary_config,
                         '--output',ROOT/'results/world_memory/trajectory_diagnostics_v1'],cpu=True,hours=4)
        for kind in ['rigid','rope']:
            submitter.submit(f'wm-ratios-{kind}-r2',['ratio-experiment','--config',primary_config,'--output',ROOT/'results/world_memory/secondary/ratios','--kind',kind],gpu='l40s')
            submitter.submit(f'wm-tracker-{kind}-r2',['tracker-pipeline','--config',primary_config,'--output',ROOT/'results/world_memory/secondary/tracker','--kind',kind],gpu='a40',tracker=True)
        for model in ['bimanual_rope_cam1','single_grasp_cam0','bimanual_sweep_cam0']:
            submitter.submit(f'wm-transfer-{model}-r2',['transfer','--model',model,'--output',ROOT/'results/world_memory/secondary/transfer'],gpu='l40s',hours=2)
        data=[]
        for shard in range(4):
            data.append(submitter.submit(f'wm-cloth-data-{shard}-r2',['cloth-generate','--manifest',cloth_manifest,'--shard',shard,'--shards',4],gpu='l40s' if shard%2==0 else 'a40'))
        ae=submitter.submit('wm-cloth-ae-r2',['cloth-prepare-ae','--config',config],gpu='l40s',hours=2,dependencies=data)
        features=submitter.submit('wm-cloth-features-r2',['cloth-prepare-features','--config',config],cpu=True,dependencies=[ae])
        for seed in range(3):
            train=submitter.submit(f'wm-cloth-train-s{seed}-r2',['train-pair','--manifest',ROOT/'results/world_memory/cloth_formal_v3/dynamics/manifest.json','--kind','cloth','--seed',seed],gpu='l40s',hours=2,dependencies=[features])
            development=submitter.submit(f'wm-cloth-dev-s{seed}-r2',['formal-pair','--config',config,'--kind','cloth','--seed',seed,'--phase','E4-development'],gpu='l40s',hours=2,dependencies=[train])
            test=submitter.submit(f'wm-cloth-test-s{seed}-r2',['formal-pair','--config',config,'--kind','cloth','--seed',seed,'--phase','E4-test'],gpu='l40s',dependencies=[development])
            for method in ['ff','gru','slots']:
                submitter.submit(f'wm-cloth-{method}-s{seed}-r2',['formal-pair','--config',config,'--kind','cloth','--seed',seed,'--phase',f'E6-{method}'],gpu='l40s',dependencies=[test])
        registry=submitter.registry
        experiment_registry=output/'experiment_jobs.json'
        write_json(experiment_registry,list(submitter.jobs))
        watch=submitter.submit('wm-secondary-watch',['watch-jobs','--registry',experiment_registry,'--output',output/'watch'],cpu=True,hours=16,cpu_cores=1,memory_gb=4)
        submitter.submit('wm-secondary-collect',['collect-secondary','--primary-config',primary_config,'--cloth-config',config,
                         '--output',ROOT/'results/world_memory/secondary_report_v1','--promote'],cpu=True,hours=4,dependencies=[watch],dependency_type='afterany')
        write_json(output/'dispatch.json',dict(status='submitted_not_completed',jobs=len(submitter.jobs),registry=str(registry),
                   primary_config_sha256=sha256(primary_config),cloth_config_sha256=sha256(config),code=code_version()))
    except Exception as error:
        write_json(output/'dispatch_failure.json',dict(status='failed',error=str(error),accepted_jobs=len(submitter.jobs),code=code_version()));raise
