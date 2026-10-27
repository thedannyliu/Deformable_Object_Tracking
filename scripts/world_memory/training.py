"""Matched simulation training using the upstream IWS losses and model family."""
from __future__ import annotations

from collections import OrderedDict
import os
from pathlib import Path
import random
import time
from collections import Counter

import numpy as np
import torch
from torch.utils.data import DataLoader,IterableDataset
from omegaconf import OmegaConf

from .core import ROOT,code_version,read_json,runtime,sha256,write_json
from .iws import register_resolvers


class SimulationInputs(IterableDataset):
    """Training reader returns only RGB observations and commanded controls.

    Physical reference arrays in the archive are not returned to the model.
    The sole extra control is the externally scheduled observation occluder.
    """
    def __init__(self,sources,*,seed,stage,condition,source_limit=None):
        self.sources=sources[:source_limit] if source_limit else sources
        if not self.sources:raise ValueError('No training sources')
        if any(s.get('observation_key','rgb_clean') not in ['rgb_clean','rgb_observed'] for s in self.sources):
            raise ValueError('Unsupported model observation key')
        if condition!='clean' and any(s.get('observation_key')=='rgb_observed' for s in self.sources):
            raise ValueError('Natural observations cannot acquire a synthetic mask schedule')
        self.seed=seed;self.stage=stage;self.condition=condition
        self.cache=OrderedDict()

    def arrays(self,source):
        path=source['output']
        if path not in self.cache:
            with np.load(Path(path)/'episode.npz') as data:
                self.cache[path]=(data[source.get('observation_key','rgb_clean')].copy(),data['robot_actions'].copy())
            if len(self.cache)>32:self.cache.popitem(last=False)
        self.cache.move_to_end(path)
        return self.cache[path]

    def __iter__(self):
        rng=np.random.default_rng(self.seed)
        horizon=1 if self.stage==1 else 10
        while True:
            source=self.sources[int(rng.integers(len(self.sources)))]
            rgb,controls=self.arrays(source)
            start=int(rng.integers(0,len(rgb)-horizon+1))
            observations=np.array(rgb[start:start+horizon],copy=True)
            action=np.concatenate([controls[start:start+horizon],np.zeros((horizon,1))],axis=1).astype(np.float32)
            # Paired conditions have the same sources/actions, sample count and
            # draws; only the observation schedule changes between clean/occ.
            use_occlusion=bool(rng.integers(2))
            length=int(rng.choice([4,5,9,10,18,20,36,40]))
            if self.condition=='occlusion' and use_occlusion:
                active=(np.arange(start,start+horizon)>=32)&(np.arange(start,start+horizon)<32+length)
                observations[active,8:120,8:120]=127
                action[active,-1]=1
            yield {'obs':{'camera_0_color':torch.from_numpy(observations.transpose(0,3,1,2).copy()).float()/255},
                   'action':torch.from_numpy(action)}


def configure_trainable_parts(model,stage,decoder_only=False):
    if decoder_only and stage!=1:raise ValueError('Decoder-only adaptation requires stage1')
    if stage==2:
        model.encoder.requires_grad_(False);model.decoder.requires_grad_(False)
    elif decoder_only:
        model.encoder.requires_grad_(False);model.encoder.eval()


def build_model(stage,seed,train_sources,*,ae_checkpoint=None,warm_start=True,attention_backend='math',dynamics_checkpoint=None,decoder_only=False):
    import lightning.pytorch as pl
    from interactive_world_sim.algorithms.latent_dynamics.latent_world_model import LatentWorldModel
    from interactive_world_sim.utils.normalizer import LinearNormalizer,get_image_range_normalizer
    register_resolvers()
    pl.seed_everything(seed,workers=True)
    torch.set_num_threads(4)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    cfg=OmegaConf.load(ROOT/'checkpoints/iws/bimanual_rope_cam0/.hydra/config.yaml')
    cfg.dataset.horizon=1 if stage==1 else 10
    cfg.algorithm.n_frames=10
    cfg.algorithm.action_dim=7
    cfg.algorithm.metrics=[]
    cfg.algorithm.load_ae=None
    cfg.algorithm.val_render=False
    cfg.algorithm.training_stage=stage
    cfg.algorithm.dtype='${torch:float}'
    cfg.algorithm.warmup_steps=100
    cfg.algorithm.lr=1e-4
    model=LatentWorldModel(cfg.algorithm)
    initialization=None
    if ae_checkpoint:
        state=torch.load(ae_checkpoint,map_location='cpu',weights_only=False)['state_dict']
        initialization={'type':'shared_simulation_autoencoder','path':str(ae_checkpoint),'sha256':sha256(ae_checkpoint)}
    elif warm_start:
        path=ROOT/'checkpoints/iws/bimanual_rope_cam0/checkpoints/best.ckpt'
        state=torch.load(path,map_location='cpu',weights_only=False)['state_dict']
        initialization={'type':'released_rope_encoder_decoder_warmstart','sha256':sha256(path)}
    else:
        state={}
    selected={k:v for k,v in state.items() if k.startswith(('encoder.','decoder.'))}
    incompatible=model.load_state_dict(selected,strict=False)
    if any(k.startswith(('encoder.','decoder.')) for k in incompatible.missing_keys):
        if state:raise ValueError('Autoencoder warm-start keys missing')
    normalizer=LinearNormalizer()
    controls=[]
    for source in train_sources:
        with np.load(Path(source['output'])/'episode.npz') as data:
            values=data['robot_actions']
            controls.append(np.concatenate([values,np.zeros((len(values),1))],axis=1))
            controls.append(np.concatenate([values,np.ones((len(values),1))],axis=1))
    normalizer.fit({'action':np.concatenate(controls).astype(np.float32)})
    normalizer['camera_0_color']=get_image_range_normalizer()
    model.set_normalizer(normalizer)
    if dynamics_checkpoint:
        if stage!=2:raise ValueError('Dynamics transfer is only defined for stage2')
        from .initialization import initialize_dynamics
        transfer=initialize_dynamics(model,dynamics_checkpoint)
        initialization=dict(initialization or {},dynamics_transfer=transfer)
    from torch.nn.attention import SDPBackend
    for module in model.modules():
        if hasattr(module,'cuda_backends'):
            module.cuda_backends=([SDPBackend.MATH] if attention_backend=='math' else
                                  [SDPBackend.FLASH_ATTENTION,SDPBackend.EFFICIENT_ATTENTION,SDPBackend.MATH])
    configure_trainable_parts(model,stage,decoder_only)
    return model,cfg,initialization


def train(manifest_path,output,*,stage,kind,condition,seed,steps,batch_size,source_limit=None,ae_checkpoint=None,
          precision='32-true',attention_backend='math',dynamics_checkpoint=None,decoder_only=False):
    import lightning.pytorch as pl
    from lightning.pytorch.callbacks import ModelCheckpoint
    os.environ['WANDB_MODE']='disabled'
    manifest=read_json(manifest_path)
    sources=[s for s in manifest['sources'] if s['split']=='train' and (kind=='both' or s['kind']==kind)]
    # Balance the two object types when selecting the small development pilot.
    if source_limit:
        selected=[]
        for target_kind in (['rigid','rope'] if kind=='both' else [kind]):
            selected.extend([s for s in sources if s['kind']==target_kind][:source_limit])
        sources=selected
    missing=[s['output'] for s in sources if not (Path(s['output'])/'metadata.json').exists()]
    if missing:raise RuntimeError(f'Training sources not yet generated: {len(missing)}')
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=False)
    write_json(output/'status.json',dict(status='initializing',**runtime()))
    try:
        model,cfg,initialization=build_model(stage,seed,sources,ae_checkpoint=ae_checkpoint,attention_backend=attention_backend,dynamics_checkpoint=dynamics_checkpoint,decoder_only=decoder_only)
        frozen_encoder={k:v.detach().cpu().clone() for k,v in model.encoder.state_dict().items()} if decoder_only else None
        dataset=SimulationInputs(sources,seed=seed,stage=stage,condition=condition)
        loader=DataLoader(dataset,batch_size=batch_size,num_workers=0,pin_memory=True)
        specification=dict(stage=stage,kind=kind,condition=condition,seed=seed,optimizer_steps=steps,batch_size=batch_size,
                           sources=sources,source_hashes={s['output']:read_json(Path(s['output'])/'metadata.json')['episode_sha256'] for s in sources},
                           initialization=initialization,code=code_version(),manifest_sha256=sha256(manifest_path),
                           training_protocol='upstream IWS CTM loss; scalar occluder command; shared AE; FP32 math SDPA',
                           effective_algorithm=OmegaConf.to_container(cfg.algorithm,resolve=False),
                           gpu=torch.cuda.get_device_name(),torch_version=torch.__version__,
                           cuda_version=torch.version.cuda,cudnn_version=torch.backends.cudnn.version())
        specification['precision']=precision
        specification['attention_backend']=attention_backend
        if decoder_only:
            specification['decoder_only']=True
            specification['encoder_rule']='All encoder state tensors must remain exactly equal, including buffers'
        if any(s.get('observation_key')=='rgb_observed' for s in sources):
            specification['observation_protocol']='Actual natural board-on RGB; clean means no additional synthetic mask. Seventh action is constant unused zero padding, not an occluder bit.'
        write_json(output/'specification.json',specification)
        OmegaConf.save(cfg,output/'config.yaml')
        callback=ModelCheckpoint(dirpath=output/'checkpoints',every_n_train_steps=min(500,steps),save_top_k=0,save_last=True)
        class Evidence(pl.Callback):
            def __init__(self):
                self.rows=[];self.counts=Counter();self.handles=[];self.profile=None
            def on_fit_start(self,trainer,module):
                for name,part in module.named_modules():
                    label=name if name in ['encoder','decoder','dynamics'] else 'attention' if part.__class__.__name__ in ['Attention','LinearAttention','QKVAttention','QKVAttentionLegacy'] else None
                    if label:
                        def count(part,inputs,result,key=label):self.counts[key]+=1
                        self.handles.append(part.register_forward_hook(count))
            def on_train_batch_start(self,trainer,module,batch,batch_idx):
                if decoder_only:module.encoder.eval()
                if batch_idx==0:
                    self.profile=torch.profiler.profile(activities=[torch.profiler.ProfilerActivity.CPU])
                    self.profile.start()
            def on_train_batch_end(self,trainer,module,outputs,batch,batch_idx):
                if self.profile is not None:
                    self.profile.stop()
                    operations={event.key:event.count for event in self.profile.key_averages() if '_scaled_dot_product' in event.key}
                    write_json(output/'attention_dispatch.json',dict(operations=operations,precision=precision,allowed_backend=attention_backend))
                    if stage==2 and not operations:raise RuntimeError('No SDPA operation observed in dynamics training')
                    self.profile=None
                loss=float(outputs['loss'].detach())
                if not np.isfinite(loss):raise RuntimeError('Non-finite training loss')
                if trainer.global_step%50==0 or trainer.global_step==steps:
                    self.rows.append(dict(step=trainer.global_step,loss=loss,unix_time=time.time()))
                    write_json(output/'training_curve.json',dict(rows=self.rows,operation_counts=dict(self.counts)))
                    print(f'TRAIN step={trainer.global_step} loss={loss:.6f}',flush=True)
        evidence=Evidence()
        trained_part=model.decoder if stage==1 else model.dynamics
        sample_parameter=next(trained_part.parameters())
        before=sample_parameter.detach().cpu().clone()
        trainer=pl.Trainer(accelerator='gpu',devices=1,precision=precision,max_steps=steps,
                           logger=False,enable_progress_bar=False,enable_model_summary=False,
                           callbacks=[callback,evidence],num_sanity_val_steps=0,limit_val_batches=0,
                           gradient_clip_val=1.0,log_every_n_steps=50,default_root_dir=output)
        started=time.perf_counter()
        torch.cuda.reset_peak_memory_stats()
        trainer.fit(model,train_dataloaders=loader)
        if decoder_only:
            assert all(torch.equal(value,model.encoder.state_dict()[key].detach().cpu()) for key,value in frozen_encoder.items()), 'Frozen encoder state changed'
        trainer.save_checkpoint(output/'final.ckpt')
        changed=float((sample_parameter.detach().cpu()-before).abs().max())
        if changed==0:raise RuntimeError('Training completed without changing a sampled optimized parameter')
        write_json(output/'status.json',dict(status='completed',steps=trainer.global_step,
                   elapsed_seconds=time.perf_counter()-started,checkpoint_sha256=sha256(output/'final.ckpt'),
                   sampled_parameter_max_change=changed,operation_counts=dict(evidence.counts),
                   peak_allocated_bytes=torch.cuda.max_memory_allocated(),**runtime()))
        if decoder_only:
            status=read_json(output/'status.json');status['frozen_encoder_exact_verified']=True;write_json(output/'status.json',status)
    except Exception as error:
        cleanup_error=None
        if 'evidence' in locals() and evidence.profile is not None:
            try:evidence.profile.stop()
            except Exception as cleanup:cleanup_error=repr(cleanup)
            evidence.profile=None
        write_json(output/'status.json',dict(status='failed',error=str(error),profiler_cleanup_error=cleanup_error,**runtime()))
        raise
