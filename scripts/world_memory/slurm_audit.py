"""Require actual completed accounting rows for recorded project Slurm work."""
import subprocess


def completed_accounting(record):
    job = str(record['slurm_job_id']); step = str(record['slurm_step_id'])
    if not job.isdigit() or not (step.isdigit() or step in ['batch', '-5']):
        raise ValueError('Unsupported recorded Slurm job/step identity')
    # This cluster's direct sbatch executions recorded step -5. Resolve only
    # when both actual parent and .batch accounting prove completion; retain
    # the original declaration in the returned evidence.
    batch = step in ['batch', '-5']
    target = f'{job}.batch' if batch else f'{job}.{step}'
    command = ['sacct', '-n', '-P', '-j', job, '--format=JobID,State,ExitCode,Elapsed']
    result = subprocess.run(command, text=True, capture_output=True, check=True)
    rows = [line.split('|') for line in result.stdout.splitlines() if line.strip()]
    for required in ([job, target] if batch else [target]):
        matches = [row for row in rows if row[0] == required]
        if len(matches) != 1 or matches[0][1:3] != ['COMPLETED', '0:0']:
            raise RuntimeError(f'No unique successful completion for {required}')
    return dict(declared_job_id=job, declared_step_id=step, resolved_target=target,
                command=command, stdout=result.stdout)
