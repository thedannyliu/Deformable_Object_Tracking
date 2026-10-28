from types import SimpleNamespace
import pytest
from scripts.world_memory.slurm_audit import completed_accounting


def fake_accounting(monkeypatch, stdout):
    monkeypatch.setattr('scripts.world_memory.slurm_audit.subprocess.run',
                        lambda *args, **kwargs: SimpleNamespace(stdout=stdout))


def test_batch_requires_both_actual_parent_and_batch(monkeypatch):
    fake_accounting(monkeypatch, '17|COMPLETED|0:0|1:00\n17.batch|COMPLETED|0:0|1:00\n')
    result = completed_accounting(dict(slurm_job_id='17', slurm_step_id='-5'))
    assert result['resolved_target'] == '17.batch' and result['declared_step_id'] == '-5'
    fake_accounting(monkeypatch, '17|COMPLETED|0:0|1:00\n')
    with pytest.raises(RuntimeError): completed_accounting(dict(slurm_job_id='17', slurm_step_id='-5'))


@pytest.mark.parametrize('parent,batch', [('RUNNING|0:0','COMPLETED|0:0'),
    ('COMPLETED|0:0','FAILED|1:0'), ('COMPLETED|0:0','COMPLETED|1:0')])
def test_batch_never_accepts_incomplete_or_failed_work(monkeypatch, parent, batch):
    fake_accounting(monkeypatch, f'17|{parent}|1:00\n17.batch|{batch}|1:00\n')
    with pytest.raises(RuntimeError): completed_accounting(dict(slurm_job_id='17', slurm_step_id='batch'))


def test_numeric_step_must_be_exact_while_ide_parent_may_be_running(monkeypatch):
    fake_accounting(monkeypatch, '17|RUNNING|0:0|2:00\n17.3|COMPLETED|0:0|1:00\n')
    assert completed_accounting(dict(slurm_job_id='17', slurm_step_id='3'))['resolved_target'] == '17.3'
    with pytest.raises(RuntimeError): completed_accounting(dict(slurm_job_id='17', slurm_step_id='4'))
    with pytest.raises(ValueError): completed_accounting(dict(slurm_job_id='17', slurm_step_id='-8'))
