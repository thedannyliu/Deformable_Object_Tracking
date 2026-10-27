"""Matched-capacity residual memories around frozen, fully executed IWS dynamics."""
from pathlib import Path
import time
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F

from .core import code_version,read_json,sha256,write_json,runtime


class ResidualMemory(nn.Module):
    def __init__(self,method,mean,std):
        super().__init__();self.method=method
        self.register_buffer('mean',torch.as_tensor(mean,dtype=torch.float32))
        self.register_buffer('std',torch.as_tensor(std,dtype=torch.float32))
        if method=='ff':
            self.cell=nn.Sequential(nn.Linear(263,288),nn.SiLU());width=288
            self.head=nn.Linear(width,32)
        elif method=='gru':
            self.cell=nn.GRU(263,224,batch_first=True);width=224
            self.head=nn.Linear(width,32)
        elif method=='slots':
            self.observation=nn.Sequential(nn.Linear(263,350),nn.SiLU(),nn.Linear(350,256),nn.SiLU(),nn.Linear(256,32))
            self.identity=nn.Parameter(torch.randn(8,32)*.01)
            self.cell=nn.GRUCell(64,32);width=256
            self.head=nn.Linear(32,4)
        else:raise ValueError(method)
        self.residual=nn.Linear(width,4096)
        nn.init.zeros_(self.residual.weight);nn.init.zeros_(self.residual.bias)

    def features(self,z,actions):
        # Pooling matches the frozen probe; each row is the current prediction/observation only.
        shape=z.shape[:-3]
        x=z.reshape(*shape,4,8,4,8,4).mean(dim=(-3,-1)).reshape(*shape,256)
        return torch.cat([(x-self.mean)/self.std,actions],dim=-1)

    def forward(self,features,state=None):
        if self.method=='ff':values=self.cell(features);new_state=None;head=self.head(values)
        elif self.method=='gru':
            values,new_state=self.cell(features,state);head=self.head(values)
        else:
            batch,frames,_=features.shape
            state=torch.zeros(batch,8,32,device=features.device) if state is None else state
            observations=self.observation(features);values=[]
            identity=self.identity[None].expand(batch,-1,-1)
            for frame in range(frames):
                inp=torch.cat([observations[:,frame,None].expand(-1,8,-1),identity],dim=-1)
                state=self.cell(inp.reshape(-1,64),state.reshape(-1,32)).reshape(batch,8,32)
                values.append(state)
            slots=torch.stack(values,dim=1);values=slots.reshape(batch,frames,256);new_state=state
            point=self.head(slots);head=torch.cat([point[...,:3].reshape(batch,frames,24),point[...,3]],dim=-1)
        residual=torch.tanh(self.residual(values))*.5
        return residual.reshape(*features.shape[:2],4,32,32),head,new_state


def _load_training(campaign,reference,kind,seed,source_limit=64,condition='occlusion'):
    records=[];input_z=[];target_z=[];xyz=[];visible=[];known=[];controls=[]
    root=Path(campaign)/kind/condition/f'trainseed{seed}'/'sampling0/train'
    folders=sorted(root.glob('*/seed*/L*/completion.json'))
    selected_seeds=sorted({int(p.parent.parent.name.removeprefix('seed')) for p in folders})[:source_limit]
    folders=[p for p in folders if int(p.parent.parent.name.removeprefix('seed')) in selected_seeds]
    if len(folders)!=source_limit*2:raise ValueError(f'Expected{source_limit}train sources×2lengths, found{len(folders)}')
    for completion in folders:
        folder=completion.parent;run=read_json(folder/'run.json');source=run['source'];length=run['length']
        assert source['split']=='train' and length in [0,18]
        ref=Path(reference)/kind/'train'/source['regime']/f'seed{source["seed"]}'/f'L{length}.npz'
        record=read_json(completion)
        assert all(sha256(folder/n)==v for n,v in record['artifacts'].items())
        with np.load(ref) as data:
            observed=data['latents'].copy();target_z.append(observed)
            xyz.append(data['reference_xyz']);visible.append(data['reference_visible_observed']);known.append(data['reference_visibility_known'])
            actions=np.concatenate([data['robot_actions'],np.zeros((96,1))],axis=1).astype(np.float32)
            actions[32:32+length,-1]=1;controls.append(actions)
        with np.load(folder/'predictions.npz') as data:generated=data['latents']
        input_z.append(np.concatenate([observed[:32],generated]))
        records.append(dict(source=source,length=length,forecast_completion_sha256=sha256(completion),reference_sha256=sha256(ref)))
    return tuple(np.asarray(v,dtype=np.float32) for v in [input_z,target_z,xyz,visible,known,controls]),records


def fit_memory(campaign,reference,kind,seed,method,output,steps=2000,source_limit=64,condition='occlusion'):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    if not torch.cuda.is_available():raise RuntimeError('Memory training requires registered GPU allocation')
    torch.set_num_threads(4);torch.manual_seed(seed)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    arrays,records=_load_training(campaign,reference,kind,seed,source_limit,condition)
    z,observed,xyz,visible,known,actions=[torch.from_numpy(v).cuda() for v in arrays]
    pooled=z.reshape(len(z),96,4,8,4,8,4).mean(dim=(-3,-1)).reshape(len(z),96,256)
    mean=pooled.mean((0,1));std=pooled.std((0,1)).clamp(min=1e-4)
    model=ResidualMemory(method,mean,std).cuda()
    parameter_count=sum(p.numel() for p in model.parameters());scale=.36 if kind=='rigid' else .6
    optimizer=torch.optim.AdamW(model.parameters(),lr=3e-4,weight_decay=1e-4)
    before=next(model.parameters()).detach().clone()
    generator=torch.Generator(device='cuda').manual_seed(seed+1000)
    rows=[];torch.cuda.synchronize();started=time.perf_counter();torch.cuda.reset_peak_memory_stats()
    try:
        for step in range(steps):
            index=torch.randint(len(z),(4,),generator=generator,device='cuda')
            use_generated=torch.rand((4,1,1,1,1),generator=generator,device='cuda')<.5
            inputs=torch.where(use_generated,z[index],observed[index])
            residual,head,_=model(model.features(inputs,actions[index]))
            latent=((inputs+residual-observed[index])/.1).square().mean()
            state=(head[...,:24].reshape(4,96,8,3)-xyz[index]/scale).square().mean()
            visibility=(F.binary_cross_entropy_with_logits(head[...,24:],visible[index],reduction='none')*known[index]).sum()/known[index].sum().clamp(min=1)
            loss=latent+state+.1*visibility
            if not torch.isfinite(loss):raise RuntimeError('Nonfinite memory training loss')
            optimizer.zero_grad();loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1);optimizer.step()
            if (step+1)%100==0:
                row=dict(step=step+1,loss=float(loss.detach()),latent_loss=float(latent.detach()),state_loss=float(state.detach()),visibility_loss=float(visibility.detach()))
                rows.append(row);print(f'MEMORY {kind} {method} seed{seed} {row}',flush=True)
        torch.cuda.synchronize();elapsed=time.perf_counter()-started
        changed=float((next(model.parameters()).detach()-before).abs().max())
        assert changed>0
        torch.save(dict(state_dict=model.cpu().state_dict(),method=method,kind=kind,seed=seed,scale=scale,steps=steps),output/'memory.pt')
        write_json(output/'status.json',dict(status='completed',method=method,kind=kind,seed=seed,steps=steps,parameters=parameter_count,
                   training_sequences=len(z),independent_train_sources=source_limit,sequence_frames=96,batch_size=4,training_lengths=[0,18],
                   loss='latent/.1 MSE + XYZ/scale MSE +.1 visibility BCE; same auxiliary labels for all methods',
                   input_mix='50% actual observations,50% cached native forecasts; no GT state in inputs or memory initialization',
                   initialization='zero global/slot states; learned fixed ID embeddings for slots; zero residual output head',
                   baseline=f'frozen {condition}-trained IWS seed matched; original dynamics fully executed during evaluation',
                   elapsed_seconds=elapsed,peak_allocated_bytes=torch.cuda.max_memory_allocated(),parameter_max_change=changed,
                   checkpoint_sha256=sha256(output/'memory.pt'),loss_rows=rows,records=records,code=code_version(),
                   precision='FP32;TF32disabled',gpu=torch.cuda.get_device_name(),**runtime()))
    except Exception as error:
        write_json(output/'status.json',dict(status='failed',error=str(error),method=method,kind=kind,seed=seed,**runtime()));raise


def load_memory(path,device='cuda'):
    payload=torch.load(path,map_location='cpu',weights_only=False)
    model=ResidualMemory(payload['method'],payload['state_dict']['mean'],payload['state_dict']['std'])
    model.load_state_dict(payload['state_dict'],strict=True);model.to(device).eval()
    return model,payload


def architecture_audit(output):
    torch.set_num_threads(2);rows=[]
    macs={'ff':263*288+288*4128,
          'gru':3*(263*224+224*224)+224*4128,
          'slots':263*350+350*256+256*32+8*3*(64*32+32*32)+256*4096+8*32*4}
    for method in ['ff','gru','slots']:
        torch.manual_seed(0);model=ResidualMemory(method,np.zeros(256),np.ones(256)).eval()
        features=torch.randn(2,96,263);changed=features.clone();changed[:,50:]+=10
        with torch.no_grad():
            residual,head,_=model(features);other=model(changed)[1]
        assert torch.equal(head[:,:50],other[:,:50]),'Future feature leakage'
        assert torch.count_nonzero(residual)==0,'Residual must initially preserve native backbone'
        rows.append(dict(method=method,parameters=sum(p.numel() for p in model.parameters()),
                         linear_and_recurrent_macs_per_frame=macs[method],future_access_check=True,zero_residual_check=True))
    parameter_ratio=max(r['parameters'] for r in rows)/min(r['parameters'] for r in rows)
    mac_ratio=max(macs.values())/min(macs.values())
    assert parameter_ratio<1.05 and mac_ratio<1.05
    write_json(Path(output)/'audit.json',dict(status='passed',rows=rows,maximum_parameter_ratio=parameter_ratio,
               maximum_linear_recurrent_mac_ratio=mac_ratio,threshold=1.05,
               scope='Exact parameter counts and analytical dominant matrix MACs; excludes nonlinearities, normalization, memory traffic and kernel latency',code=code_version()))
