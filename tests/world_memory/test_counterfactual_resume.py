from types import SimpleNamespace
import numpy as np
import torch
from scripts.world_memory.counterfactual import _resume


class Recorder:
    def __init__(self):self.calls=[]
    def step(self,bank,controls,seed,frame):
        self.calls.append((bank.clone(),controls.copy(),seed,frame))
        return bank.mean(1,keepdim=True)+float(seed)/100+frame/1000


def test_old_bank_intervention_preserves_latest_inputs_and_sampling_seed():
    bank=torch.arange(9,dtype=torch.float32).reshape(1,9,1,1,1);before=bank.clone()
    donor=bank+100;inputs=SimpleNamespace(controls=np.arange(96*7).reshape(96,7))
    adapter=Recorder();values,final,extra=_resume(adapter,bank,inputs,2,'swap_old8',None,donor)
    torch.testing.assert_close(bank,before)
    torch.testing.assert_close(adapter.calls[0][0][:,-1],before[:,-1])
    torch.testing.assert_close(adapter.calls[0][0][:,:-1],donor[:,:-1])
    assert len(adapter.calls)==46 and values.shape[0]==46
    for observed,controls,seed,frame in adapter.calls:
        assert seed==2
        np.testing.assert_array_equal(controls,inputs.controls[frame-9:frame+1])
    assert extra['intervention_bank_max_delta']==100
    assert final.shape==bank.shape


def test_generic_old_history_control_matches_slot_norms_without_consuming_global_rng():
    bank=torch.arange(9*8,dtype=torch.float32).reshape(1,9,2,2,2)/10
    donor=bank+torch.linspace(.001,.03,9).reshape(1,9,1,1,1)
    inputs=SimpleNamespace(controls=np.zeros((96,7)),rgb_prefix=np.zeros((32,2,2,3),np.uint8))
    state=torch.random.get_rng_state().clone();adapter=Recorder()
    _,_,metadata=_resume(adapter,bank,inputs,2,'normmatched_old8',None,donor)
    assert torch.equal(torch.random.get_rng_state(),state)
    actual=adapter.calls[0][0]
    torch.testing.assert_close(actual[:,-1],bank[:,-1])
    torch.testing.assert_close(torch.linalg.vector_norm((actual-bank)[:,:-1].flatten(2),dim=-1),
                               torch.linalg.vector_norm((donor-bank)[:,:-1].flatten(2),dim=-1),rtol=.005,atol=1e-7)
    assert not torch.equal(actual[:,:-1],donor[:,:-1])
    assert metadata['max_relative_norm_error']<.005
    repeat=Recorder();_resume(repeat,bank,inputs,2,'normmatched_old8',None,donor)
    torch.testing.assert_close(repeat.calls[0][0],actual)


def test_latest_only_swap_preserves_all_older_slots():
    bank=torch.zeros(1,9,1,1,1);donor=bank+1;adapter=Recorder()
    _resume(adapter,bank,SimpleNamespace(controls=np.zeros((96,7))),0,'swap_latest1',None,donor)
    torch.testing.assert_close(adapter.calls[0][0][:,:-1],bank[:,:-1])
    torch.testing.assert_close(adapter.calls[0][0][:,-1],donor[:,-1])
