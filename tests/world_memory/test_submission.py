from types import SimpleNamespace
import pytest
from scripts.world_memory.core import read_json,write_json
from scripts.world_memory.submission import JobSubmitter


def _submitter(tmp_path):
    code=tmp_path/'code';code.mkdir()
    write_json(code/'snapshot.json',dict(commit='test',package_sha256={'pipeline.py':'fixed'}))
    return JobSubmitter(code,tmp_path/'output')


def test_completed_dependencies_and_exact_resume_do_not_duplicate_jobs(tmp_path,monkeypatch):
    submitter=_submitter(tmp_path);calls=[]
    def run(command,**kwargs):
        calls.append(command)
        if command[0]=='sacct':return SimpleNamespace(stdout='17|COMPLETED|0:0\n',stderr='',returncode=0)
        return SimpleNamespace(stdout='18\n',stderr='',returncode=0)
    monkeypatch.setattr('scripts.world_memory.submission.subprocess.run',run)
    assert submitter.submit('case',['command','--seed','0'],gpu='l40s',dependencies=['17'])=='18'
    assert not any(x.startswith('--dependency') for x in calls[-1])
    assert submitter.submit('case',['command','--seed','0'],gpu='l40s',dependencies=['17'])=='18'
    assert sum(command[0]=='sbatch' for command in calls)==1
    with pytest.raises(ValueError,match='changed'):
        submitter.submit('case',['command','--seed','1'],gpu='l40s')
    with pytest.raises(ValueError,match='changed'):
        submitter.submit('case',['command','--seed','0'],gpu='l40s',dependencies=['21'])


def test_quota_rejection_preserves_attempt_and_accepts_only_one_job(tmp_path,monkeypatch):
    submitter=_submitter(tmp_path);calls=[]
    def run(command,**kwargs):
        calls.append(command)
        if len(calls)==1:return SimpleNamespace(stdout='',stderr='QOSMaxSubmitJobPerUserLimit',returncode=1)
        return SimpleNamespace(stdout='19\n',stderr='',returncode=0)
    monkeypatch.setattr('scripts.world_memory.submission.subprocess.run',run)
    monkeypatch.setattr('scripts.world_memory.submission.time.sleep',lambda _:None)
    assert submitter.submit('case',['command'],gpu='a40')=='19'
    assert len(read_json(submitter.registry))==1
    assert read_json(submitter.output/'last_submission_failure.json')['exit_code']==1


def test_failed_parent_prevents_child_submission(tmp_path,monkeypatch):
    submitter=_submitter(tmp_path)
    def run(command,**kwargs):
        assert command[0]=='sacct'
        return SimpleNamespace(stdout='20|FAILED|1:0\n',stderr='',returncode=0)
    monkeypatch.setattr('scripts.world_memory.submission.subprocess.run',run)
    with pytest.raises(RuntimeError,match='Upstream'):
        submitter.submit('child',['command'],gpu='a40',dependencies=['20'])


@pytest.mark.parametrize('gpu,partition',[('h100','ice-gpu'),('h200','ice-gpu'),('l40s','coc-gpu'),('a40','coc-gpu')])
def test_requested_gpu_uses_a_partition_that_contains_it(tmp_path,monkeypatch,gpu,partition):
    submitter=_submitter(tmp_path);calls=[]
    def run(command,**kwargs):
        calls.append(command)
        return SimpleNamespace(stdout='31\n',stderr='',returncode=0)
    monkeypatch.setattr('scripts.world_memory.submission.subprocess.run',run)
    submitter.submit('case',['command'],gpu=gpu)
    assert f'--partition={partition}' in calls[0]
    assert read_json(submitter.registry)[0]['request']['partition']==partition
