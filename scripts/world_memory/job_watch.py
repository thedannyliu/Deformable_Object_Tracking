"""Observe only registered campaign jobs and release failed dependent submissions."""
from pathlib import Path
import subprocess,time
from .core import read_json,write_json,code_version


def watch_jobs(registry,output,timeout_seconds=57000):
    jobs=read_json(registry);ids=[str(item['job']) for item in jobs]
    assert len(set(ids))==len(ids)
    output=Path(output);output.mkdir(parents=True,exist_ok=False);started=time.monotonic()
    terminal={'COMPLETED','FAILED','CANCELLED','TIMEOUT','OUT_OF_MEMORY','NODE_FAIL','PREEMPTED','BOOT_FAIL','DEADLINE','REVOKED'}
    while True:
        raw=subprocess.check_output(['sacct','-n','-X','-P','-j',','.join(ids),'--format=JobIDRaw,State,ExitCode'],text=True)
        states={}
        for line in raw.splitlines():
            fields=line.split('|')
            if len(fields)>=3 and fields[0] in ids:states[fields[0]]=dict(state=fields[1].split()[0].rstrip('+'),exit_code=fields[2])
        pending=subprocess.run(['squeue','-h','-j',','.join(ids),'-o','%i|%T|%R'],text=True,capture_output=True).stdout
        cancelled=[]
        for line in pending.splitlines():
            job,state,reason=line.split('|',2)
            if job in ids and state=='PENDING' and reason.strip('()')=='DependencyNeverSatisfied':
                subprocess.run(['scancel',job],check=True);cancelled.append(job)
        done=len(states)==len(ids) and all(value['state'] in terminal for value in states.values())
        failed={job:value for job,value in states.items() if value['state'] in terminal and value['state']!='COMPLETED'}
        write_json(output/'status.json',dict(status=('failed' if failed else 'completed') if done else 'running',
                   states=states,failed=failed,cancelled_blocked_registered_jobs=cancelled,elapsed_seconds=time.monotonic()-started,code=code_version()))
        if done:
            if failed:raise RuntimeError(f'Registered campaign failures: {failed}')
            return
        if time.monotonic()-started>timeout_seconds:raise TimeoutError('Campaign watch limit reached; jobs remain independently registered')
        print('CAMPAIGN',len([v for v in states.values() if v['state']=='COMPLETED']),'/',len(ids),'complete; failures',failed,flush=True)
        time.sleep(30)
