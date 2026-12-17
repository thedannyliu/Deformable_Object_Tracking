"""Save the four matched interim checkpoints and score them on available GPUs."""
import os
from pathlib import Path
import subprocess
import sys
import time

import torch

from native_alltracker_eval import INTERIM, NATIVE


def output(*cmd):
    while True:
        try:
            return subprocess.check_output(cmd, text=True, timeout=20).strip()
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            if cmd[0] != 'squeue':
                raise
            print('Slurm queue query unavailable; retrying in 10 s', flush=True)
            time.sleep(10)


def capture(domain, step):
    folder = NATIVE / domain
    target = folder / f'step_{step}.pt'
    if target.exists():
        return True
    latest = folder / 'latest.pt'
    probe = folder / f'.inspect-{os.getpid()}-{step}.pt'
    try:
        os.link(latest, probe)
    except FileNotFoundError:
        return False
    try:
        state = torch.load(probe, map_location='cpu', weights_only=True, mmap=True)
        if state['step'] == step:
            assert state['domain'] == domain and state['mode'] == 'native'
            try:
                os.link(probe, target)
            except FileExistsError:
                pass
            return True
        if state['step'] > step and not target.exists():
            raise RuntimeError(f'Missing {domain} checkpoint at step {step}')
        return False
    finally:
        probe.unlink(missing_ok=True)


def idle_allocation(running, occupied):
    # These live allocations have upcoming work even during their pipeline transitions.
    reservations = {'7579406': ['7499250','7547904'], '7579159': ['7543555'], '7579706': ['7554655']}
    busy = occupied | {gpu for job, gpus in reservations.items() if job in running for gpu in gpus}
    for allocation, (name, resources) in running.items():
        if allocation in busy or not name.startswith('sys/dashboard/') or 'gpu:' not in resources:
            continue
        probe = ['srun', '--jobid='+allocation, '--overlap', '--immediate=3', '-N1', '-n1', '-c1',
                 '--mem=256M', '/usr/bin/nvidia-smi', '--query-gpu=memory.used,utilization.gpu',
                 '--format=csv,noheader,nounits']
        try:
            lines = output(*probe).splitlines()
            mem, usage = map(int, lines[-1].split(','))
        except (ValueError, IndexError, subprocess.SubprocessError):
            continue
        if mem < 128 and usage == 0:
            return allocation
    return None


def submit(domain, step):
    name = f'ni-{domain}-{step}'
    existing = output('squeue','--me','-h','-n',name,'-o','%i')
    if existing:
        return existing.splitlines()[0]
    return output('sbatch','--parsable','--time=01:00:00','--job-name='+name,
                  'scripts/native_kubric.sbatch','eval-domain',domain,str(step)).split(';')[0]


def main():
    pending = set(INTERIM) | {('kubric', 992)}
    live = {}
    queued = {}
    attempts = {}
    while pending:
        running = {i:(name,res) for i,name,res in
                   (s.split('|') for s in output('squeue','--me','-h','-t','R','-o','%i|%j|%b').splitlines())}
        for task in sorted(pending.copy()):
            domain, step = task
            dst = NATIVE / (f'score_{step}' if domain == 'vr' else f'score_kubric_{step}')
            if (dst/'summary.md').is_file():
                if task in queued:
                    subprocess.run(['scancel','--state=PENDING',queued[task]],check=False)
                pending.remove(task)
                print('Completed',domain,step,flush=True)
                continue
            if task in live:
                if live[task][0].poll() is None:
                    continue
                del live[task]
            if not capture(domain, step):
                continue
            name = 'nk-e992' if step == 992 else f'ni-{domain}-{step}'
            if step == 992 and task not in queued:
                ids = output('squeue','--me','-h','-n',name,'-o','%i').splitlines()
                if ids:
                    queued[task] = ids[0]
            if task in queued:
                if queued[task] in running:
                    continue
                # A queued fallback can coexist with an idle allocation; the evaluator
                # serializes writers and exits immediately on a finished score.
                active = output('squeue','--me','-h','-n',name,'-o','%T')
                if active and active != 'PENDING':
                    continue
                if not active:
                    queued.pop(task)
            occupied = {p[1] for p in live.values() if p[0].poll() is None}
            allocation = idle_allocation(running,occupied)
            if allocation and attempts.get((task,allocation),0) < 2:
                attempts[task,allocation] = attempts.get((task,allocation),0)+1
                log = Path('logs') / f'native-{domain}-{step}-{allocation}.log'
                with log.open('a') as stream:
                    proc = subprocess.Popen(['srun','--jobid='+allocation,'--overlap','-N1','-n1','-c2','--mem=32G',
                                             sys.executable,'-u','scripts/native_alltracker_eval.py',str(step),'--domain',domain],
                                            stdout=stream,stderr=subprocess.STDOUT)
                live[task] = (proc,allocation)
                print('Dispatched',domain,step,'on',allocation,flush=True)
            elif task not in queued and step != 992:
                attempts[task] = attempts.get(task,0)+1
                if attempts[task]>2:
                    raise RuntimeError(f'Repeated evaluation failure for {task}')
                queued[task] = submit(domain, step)
                print('Submitted',domain,step,'as',queued[task],flush=True)
        if pending:
            time.sleep(12)


if __name__ == '__main__':
    main()
