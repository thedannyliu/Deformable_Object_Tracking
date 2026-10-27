"""Thin headless adapter: upstream encoder, dynamics and decoder execute intact."""
from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
import hashlib
import json
import sys
import subprocess
import time
from pathlib import Path

import numpy as np
import torch
from omegaconf import OmegaConf

from .acquire import TASKS
from .core import ROOT, sha256

IWS_COMMIT = '3ba69b41d070d7a56e79c287da5b24a7d90742aa'


def model_identity(metadata):
    """Stable numerical identity for caches; runtime/load duration is recorded separately."""
    return {key:metadata[key] for key in ['checkpoint_sha256','config_sha256','effective_algorithm',
            'iws_commit','precision','torch_version','attention_backend']}


def register_resolvers():
    if not OmegaConf.has_resolver('eval'):
        OmegaConf.register_new_resolver('eval', lambda text: eval(text, {'__builtins__': {}, 'len': len, 'int': int, 'float': float, 'None': None}))
    if not OmegaConf.has_resolver('torch'):
        OmegaConf.register_new_resolver('torch', lambda text: getattr(torch, text))


@contextmanager
def random_stream(seed: int, frame: int, channel: str):
    value = int.from_bytes(hashlib.sha256(f'{seed}/{frame}/{channel}'.encode()).digest()[:8], 'little') % (2**63-1)
    with torch.random.fork_rng(devices=[torch.cuda.current_device()]):
        torch.manual_seed(value)
        torch.cuda.manual_seed_all(value)
        yield


class IWSAdapter:
    def __init__(self, task: str, checkpoint=None, config=None):
        if not torch.cuda.is_available():
            raise RuntimeError('IWS GPU operations require a Slurm GPU allocation')
        torch.set_num_threads(4)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        register_resolvers()
        source = ROOT/'external/interactive_world_sim'
        actual_commit=subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()
        if actual_commit!=IWS_COMMIT or subprocess.run(['git','-C',str(source),'diff','--quiet']).returncode:
            raise RuntimeError('IWS source differs from the audited pinned checkout')
        sys.path.insert(0, str(source)) if str(source) not in sys.path else None
        from interactive_world_sim.algorithms.latent_dynamics.latent_world_model import LatentWorldModel
        from interactive_world_sim.algorithms.common.diffusion_helper import render_img_cm
        self.render_img_cm = render_img_cm
        released=checkpoint is None
        checkpoint = (ROOT/f'checkpoints/iws/{TASKS[task]}/checkpoints/best.ckpt' if released else Path(checkpoint)).resolve()
        config = Path(config) if config else (checkpoint.parent.parent/'.hydra/config.yaml' if released else checkpoint.parent/'config.yaml')
        cfg = OmegaConf.load(config)
        cfg.n_frames = 10
        cfg.algorithm.n_frames = 10
        cfg.algorithm.load_ae = None
        cfg.algorithm.metrics = []  # No FID/FVD weight downloads or logging during inference.
        cfg.algorithm.dtype = '${torch:float}'
        cfg.algorithm.val_render = False
        if 'sampling_timesteps' in cfg.algorithm.diffusion:
            cfg.algorithm.diffusion.sampling_timesteps = 10
        if 'diffusion' in cfg.algorithm.dynamics and 'sampling_timesteps' in cfg.algorithm.dynamics.diffusion:
            cfg.algorithm.dynamics.diffusion.sampling_timesteps = 10
        # Config source is a pinned public artifact; preserve all numerical fields.
        resolved = OmegaConf.to_container(cfg.algorithm, resolve=True)
        started = time.perf_counter()
        self.model = LatentWorldModel(cfg.algorithm)
        state = torch.load(checkpoint, map_location='cpu', weights_only=False)
        incompatible = self.model.load_state_dict(state['state_dict'], strict=False)
        permitted = ('validation_fid_model.', 'validation_fvd_model.', 'validation_lpips_model.')
        bad = [k for k in incompatible.unexpected_keys if not k.startswith(permitted)]
        if incompatible.missing_keys or bad:
            raise RuntimeError(f'Checkpoint keys differ: {incompatible.missing_keys}, {bad}')
        self.model.to('cuda', dtype=torch.float32).eval()
        # Upstream selects Flash-only on SM90 despite FP32. Use complete, explicit
        # PyTorch math SDPA consistently; no attention module is bypassed.
        from torch.nn.attention import SDPBackend
        attention_modules = []
        self.counts = Counter()
        self.hooks = []
        for name, module in self.model.named_modules():
            if hasattr(module, 'cuda_backends'):
                module.cuda_backends = [SDPBackend.MATH]
            if module.__class__.__name__ in ('Attention', 'LinearAttention'):
                attention_modules.append(name)
                self.hooks.append(module.register_forward_hook(self._counter('attention')))
        for name in ('encoder', 'dynamics', 'decoder'):
            self.hooks.append(getattr(self.model, name).register_forward_hook(self._counter(name)))
        self.task = task
        self.device = self.model.device
        self.dtype = torch.float32
        self.context = int(self.model.n_tokens)-1
        self.obs_key = list(self.model.obs_keys)[0]
        torch.cuda.synchronize()
        self.metadata = dict(task=task, iws_commit=IWS_COMMIT, checkpoint_sha256=sha256(checkpoint),
                             checkpoint_path=str(checkpoint.relative_to(ROOT)), config_sha256=sha256(config),
                             effective_algorithm=json.loads(json.dumps(resolved,default=str)),
                             attention_backend='torch SDPA MATH, all modules executed',
                             attention_modules=attention_modules, missing_keys=incompatible.missing_keys,
                             ignored_metric_keys=incompatible.unexpected_keys,
                             effective_history=self.context, model_tokens=int(self.model.n_tokens),
                             precision='float32; TF32 disabled', torch_version=torch.__version__,
                             gpu=torch.cuda.get_device_name(), load_seconds=time.perf_counter()-started)

    def _counter(self, key):
        def count(module, inputs, output):
            self.counts[key] += 1
        return count

    @torch.no_grad()
    def encode(self, rgb):
        array = np.array(rgb, copy=True)
        x = torch.from_numpy(array).permute(2,0,1)[None].to(self.device, dtype=self.dtype)/255
        x = self.model.normalizer[self.obs_key].normalize(x)
        return self.model.encoder_forward(x)

    def normalized_actions(self, actions):
        x = torch.as_tensor(np.array(actions, copy=True), device=self.device, dtype=self.dtype)
        return self.model.normalizer['action'].normalize(x)[None]

    @torch.no_grad()
    def step(self, history, conditioning, seed, frame):
        if history.ndim != 5 or history.shape[1]+1 != len(conditioning):
            raise ValueError('Single-step action/latent history misalignment')
        actions = self.normalized_actions(conditioning)
        with random_stream(seed, frame, 'dynamics'):
            result = self.model.dynamics_forward(history.clone(), actions.clone())
        if result.shape[1] != 1 or not torch.isfinite(result).all():
            raise RuntimeError('Dynamics did not produce one finite new frame')
        return result

    @torch.no_grad()
    def decode(self, latent, seed, frame):
        with random_stream(seed, frame, 'decoder'):
            image = self.render_img_cm(self.model, latent, 128, self.model.normalizer, num_views=1)
        return image[0].permute(1,2,0).detach().cpu().numpy()
