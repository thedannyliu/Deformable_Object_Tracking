"""Explicit MMCV reference implementation fallback; no attention operations skipped."""
import importlib.util
import sys
import types
from pathlib import Path
import hashlib


def install_mmcv_reference():
    import mmcv
    source=Path(mmcv.__file__).parent/'ops/multi_scale_deform_attn.py'
    code=source.read_text()
    original="ext_module = ext_loader.load_ext(\n    '_ext', ['ms_deform_attn_backward', 'ms_deform_attn_forward'])"
    if original not in code:raise RuntimeError('Unexpected MMCV source; audit required')
    code=code.replace(original,'ext_module = None  # Explicit PyTorch reference path only')
    package=types.ModuleType('mmcv.ops');package.__path__=[str(source.parent)]
    sys.modules['mmcv.ops']=package
    module=types.ModuleType('mmcv.ops.multi_scale_deform_attn');module.__file__=str(source);module.__package__='mmcv.ops'
    sys.modules[module.__name__]=module
    exec(compile(code,str(source),'exec'),module.__dict__)
    module.IS_CUDA_AVAILABLE=False;module.IS_MLU_AVAILABLE=False;module.IS_NPU_AVAILABLE=False
    function=module.multi_scale_deformable_attn_pytorch
    record=dict(backend='MMCV2.2.0 official PyTorch grid_sample reference, on CUDA; compiled extension unused',source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),calls=0)
    def counted(*args,**kwargs):
        record['calls']+=1
        return function(*args,**kwargs)
    module.multi_scale_deformable_attn_pytorch=counted
    package.MultiScaleDeformableAttention=module.MultiScaleDeformableAttention
    return record
