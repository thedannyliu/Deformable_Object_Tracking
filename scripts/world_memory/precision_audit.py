"""Check accelerated BF16 SDPA against full math attention before training."""
from pathlib import Path

import numpy as np
import torch
from torch.nn.attention import SDPBackend

from .core import read_json,write_json
from .training import build_model


def precision_audit(manifest_path,checkpoint,output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    manifest=read_json(manifest_path)
    sources=[s for s in manifest['sources'] if s['split']=='train'][:8]
    if not sources:raise ValueError('Precision audit requires declared training sources')
    model,cfg,_=build_model(2,0,sources,ae_checkpoint=checkpoint)
    model.to('cuda').eval()
    generator=torch.Generator(device='cuda').manual_seed(0)
    latent=torch.randn((10,1,4,32,32),generator=generator,device='cuda')
    action=torch.randn((10,1,7),generator=generator,device='cuda')
    times=torch.full((10,1),100,device='cuda',dtype=torch.long)
    stops=torch.zeros_like(times)
    def forward(backends):
        for part in model.modules():
            if hasattr(part,'cuda_backends'):part.cuda_backends=backends
        with torch.no_grad(),torch.autocast('cuda',dtype=torch.bfloat16):
            return model.dynamics(latent,times,stops,external_cond=action).float()
    reference=forward([SDPBackend.MATH])
    accelerated=forward([SDPBackend.FLASH_ATTENTION,SDPBackend.EFFICIENT_ATTENTION,SDPBackend.MATH])
    delta=(accelerated-reference).abs()
    relative=float(torch.linalg.vector_norm(delta)/torch.linalg.vector_norm(reference))
    maximum=float(delta.max())
    if not np.isfinite(relative) or relative>.03 or maximum>.05:
        raise RuntimeError(f'BF16 backend parity failed: relative={relative}, max={maximum}')
    write_json(output/'audit.json',dict(status='passed',gpu=torch.cuda.get_device_name(),torch_version=torch.__version__,
                precision='BF16 mixed activations, FP32 parameters',max_absolute_error=maximum,relative_l2_error=relative,
                reference='BF16 autocast with math SDPA',candidate='BF16 autocast with Flash/efficient/math allowed',
                scope='Numerical kernel check; not equivalence to FP32 training and not a scientific result'))
