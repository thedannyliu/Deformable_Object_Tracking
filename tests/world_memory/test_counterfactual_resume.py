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
