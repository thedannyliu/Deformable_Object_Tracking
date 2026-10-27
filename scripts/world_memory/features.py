"""Native frozen IWS image features without allocating a dynamics/decoder GPU."""
import ast
from pathlib import Path
import types

import numpy as np
import torch
from torch import nn
from omegaconf import OmegaConf

from .core import ROOT,code_version,read_json,sha256,write_json
from .iws import register_resolvers


class FrozenImageEncoder(nn.Module):
    """Execute the encoder construction/forward directly from pinned IWS AST."""
    def __init__(self,checkpoint):
        super().__init__()
        register_resolvers()
        cfg=OmegaConf.load(Path(checkpoint).parent/'config.yaml')
        self.cfg=cfg.algorithm
        self.num_latent_channel=int(self.cfg.num_latent_channel)
        self.num_latent_downsample=int(self.cfg.num_latent_downsample)
        self.obs_keys=list(self.cfg.obs_keys)
        if len(self.obs_keys)!=1:raise ValueError('Single-view simulator encoder expected')
        source=ROOT/'external/interactive_world_sim/interactive_world_sim/algorithms/latent_dynamics/latent_world_model.py'
        tree=ast.parse(source.read_text())
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='LatentWorldModel')
        build=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='_build_model')
        selected=[];active=False
        for node in build.body:
            if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='latent_ch' for t in node.targets):active=True
            if active:selected.append(node)
            if active and isinstance(node,ast.Assign) and any(isinstance(t,ast.Attribute) and t.attr=='encoder' for t in node.targets):break
        if len(selected)!=4:raise ValueError('Upstream encoder construction changed')
        namespace={'nn':nn,'torch':torch,'self':self}
        exec(compile(ast.Module(body=selected,type_ignores=[]),str(source),'exec'),namespace)
        forward=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='encoder_forward')
        exec(compile(ast.Module(body=[forward],type_ignores=[]),str(source),'exec'),namespace)
        self._native=types.MethodType(namespace['encoder_forward'],self)
        checkpoint_state=torch.load(checkpoint,map_location='cpu',weights_only=False)['state_dict']
        self.encoder.load_state_dict({k.removeprefix('encoder.'):v for k,v in checkpoint_state.items() if k.startswith('encoder.')},strict=True)
        from interactive_world_sim.utils.normalizer import get_image_range_normalizer
        self.normalizer=get_image_range_normalizer()
        for suffix,expected in [('scale',2.),('offset',-1.)]:
            value=checkpoint_state[f'normalizer.params_dict.camera_0_color.{suffix}']
            assert torch.allclose(value,torch.full_like(value,expected))
        self.requires_grad_(False);self.eval()
        self.source_sha256=sha256(source)

    @torch.no_grad()
    def forward(self,rgb):
        x=rgb.to(dtype=torch.float32).permute(0,3,1,2)/255
        x=self.normalizer.normalize(x)
        return self._native(x)


def encoder_parity(checkpoint,output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(4)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    cpu=FrozenImageEncoder(checkpoint)
    image=torch.from_numpy(np.random.default_rng(0).integers(0,256,(8,128,128,3),dtype=np.uint8))
    reference=cpu(image).clone()
    gpu=FrozenImageEncoder(checkpoint).to('cuda')
    result=gpu(image.to('cuda')).cpu()
    delta=float((reference-result).abs().max())
    assert delta<2e-5,f'Encoder CPU/GPU mismatch: {delta}'
    write_json(output/'audit.json',dict(status='passed',max_absolute_error=delta,threshold=2e-5,
                checkpoint_sha256=sha256(checkpoint),native_source_sha256=cpu.source_sha256,
                gpu=torch.cuda.get_device_name(),code=code_version()))


def encode_reference(manifest_path,checkpoint,output,kind,splits,lengths):
    """Reference-domain features for readout training/calibration, never WM input."""
    torch.set_num_threads(4)
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    model=FrozenImageEncoder(checkpoint)
    manifest=read_json(manifest_path)
    checkpoint_digest=sha256(checkpoint)
    selected=[s for s in manifest['sources'] if s['kind']==kind and s['split'] in splits]
    completed=[]
    for source in selected:
        root=Path(source['output'])
        with np.load(root/'episode.npz') as data:
            rgb=data['rgb_clean'][:96].copy()
            xyz=data['material_positions_3d'][:96].copy()
            visible=data['point_visible_clean'][:96].copy()
            known=data['visibility_known'][:96].copy()
            uv=data['projected_points_2d'][:96].copy()
            actions=data['robot_actions'][:96].copy()
        for length in lengths:
            path=output/kind/source['split']/source['regime']/f'seed{source["seed"]}'/f'L{length}.npz'
            if path.exists():
                record=read_json(path.with_suffix('.json'))
                assert record['checkpoint_sha256']==checkpoint_digest and record['sha256']==sha256(path)
                completed.append(str(path));continue
            observed=rgb.copy();observed[32:32+length,8:120,8:120]=127
            latents=[]
            for first in range(0,len(observed),32):
                latents.append(model(torch.from_numpy(observed[first:first+32])).numpy())
            z=np.concatenate(latents)
            if not np.isfinite(z).all():raise ValueError('Encoder emitted nonfinite reference features')
            path.parent.mkdir(parents=True,exist_ok=True)
            active=(np.arange(96)>=32)&(np.arange(96)<32+length)
            covered=(uv[:,:,0]>=8)&(uv[:,:,0]<120)&(uv[:,:,1]>=8)&(uv[:,:,1]<120)&active[:,None]
            np.savez_compressed(path,latents=z,reference_xyz=xyz,reference_visible=visible,
                                reference_visible_observed=visible&~covered,reference_visibility_known=known,
                                robot_actions=actions,source_frame_ids=np.arange(96))
            write_json(path.with_suffix('.json'),dict(source=source,length=length,checkpoint_sha256=checkpoint_digest,
                       sha256=sha256(path),source_sha256=sha256(root/'episode.npz'),
                       role='Reference/current-observation control and supervised readout targets; future rows are not forecast inputs',
                       native_source_sha256=model.source_sha256,feature_precision='float32 CPU, native encoder'))
            completed.append(str(path))
        write_json(output/f'worker_{kind}_{"_".join(splits)}.json',dict(status='running',completed=len(completed),planned=len(selected)*len(lengths)))
    write_json(output/f'worker_{kind}_{"_".join(splits)}.json',dict(status='completed',completed=len(completed),planned=len(selected)*len(lengths)))
