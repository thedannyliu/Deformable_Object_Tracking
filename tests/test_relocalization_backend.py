"""Reference attention must sample values; it must never skip the operation."""
import importlib.util
import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))

@pytest.mark.skipif(importlib.util.find_spec('mmcv') is None,reason='Isolated Track-On2 optional dependencies required')
def test_reference_attention_bilinear_center():
    import torch
    from relocalization_backends import install_mmcv_reference
    record=install_mmcv_reference()
    from mmcv.ops.multi_scale_deform_attn import multi_scale_deformable_attn_pytorch
    values=torch.tensor([1.,2.,3.,4.]).reshape(1,4,1,1)
    locations=torch.tensor([.5,.5]).reshape(1,1,1,1,1,2)
    result=multi_scale_deformable_attn_pytorch(values,torch.tensor([[2,2]]),locations,torch.ones(1,1,1,1,1))
    torch.testing.assert_close(result,torch.tensor([[[2.5]]]))
    assert record['calls']==1
