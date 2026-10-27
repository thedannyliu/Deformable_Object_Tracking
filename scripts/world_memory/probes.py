"""Source-disjoint frozen-state readouts and explicit observation-only controls."""
from pathlib import Path
import numpy as np
import torch
from torch import nn

from .core import code_version, read_json, sha256, write_json


def resolve_probe(path,kind):
    path=Path(path)
    return path if path.suffix=='.pt' else path/kind/'probes.pt'


def pooled(z):
    z=np.asarray(z,dtype=np.float32)
    if z.shape[-3:]!=(4,32,32):raise ValueError(f'Unexpected native latent shape: {z.shape}')
    return z.reshape(*z.shape[:-3],4,8,4,8,4).mean(axis=(-3,-1)).reshape(*z.shape[:-3],256)


def action_features(actions,length):
    t=np.arange(len(actions),dtype=np.float32)[:,None]/96
    flag=((t[:,0]*96>=32)&(t[:,0]*96<32+length)).astype(np.float32)[:,None]
    return np.concatenate([actions,np.cumsum(actions,axis=0)/np.arange(1,len(actions)+1)[:,None],t,t*t,flag],axis=1).astype(np.float32)


def bank_features(latents):
    x=pooled(latents)
    return np.concatenate([x,np.stack([x[max(0,t-8):t+1].mean(0) for t in range(len(x))])],axis=1)


def ordered_bank_features(latents):
    x=pooled(latents);rows=[]
    for frame in range(len(x)):
        past=x[max(0,frame-8):frame+1]
        if len(past)<9:past=np.concatenate([np.repeat(x[:1],9-len(past),axis=0),past])
        rows.append(past.reshape(-1))
    return np.asarray(rows)


def reference_sources(root,kind,split):
    return sorted((Path(root)/kind/split).glob('*/seed*/L0.npz'))


def load_rows(root,kind,split):
    images=[];banks=[];actions=[];targets=[];groups=[];files=[]
    for path in reference_sources(root,kind,split):
        for length in [0,18]:
            p=path.with_name(f'L{length}.npz')
            with np.load(p) as data:
                frames=np.arange(0,96,4)
                images.append(pooled(data['latents'][frames]))
                banks.append(bank_features(data['latents'])[frames])
                actions.append(action_features(data['robot_actions'],length)[frames])
                xyz=data['reference_xyz'][frames]
                visible=data['reference_visible_observed'][frames].astype(np.float32)
                targets.append(np.concatenate([xyz.reshape(len(frames),-1),visible],axis=1))
                groups.extend([str(path.parent)]*len(frames))
            files.append(dict(path=str(p),sha256=sha256(p)))
    return np.concatenate(images),np.concatenate(banks),np.concatenate(actions),np.concatenate(targets).astype(np.float32),np.asarray(groups),files


def fit_ridge(x,y,alpha):
    mean=x.mean(0);std=np.maximum(x.std(0),1e-5)
    a=np.concatenate([(x-mean)/std,np.ones((len(x),1))],axis=1).astype(np.float64)
    penalty=np.eye(a.shape[1])*alpha;penalty[-1,-1]=0
    weights=np.linalg.solve(a.T@a/len(a)+penalty,a.T@y/len(a))
    return dict(mean=mean,std=std,weights=weights.astype(np.float32))


def ridge_predict(model,x):
    a=np.concatenate([(x-model['mean'])/model['std'],np.ones((len(x),1))],axis=1)
    return (a@model['weights']).astype(np.float32)


def source_error(prediction,target,groups,points,scale):
    errors=np.linalg.norm((prediction[:,:points*3]-target[:,:points*3]).reshape(-1,points,3),axis=-1).mean(1)/scale
    return float(np.mean([errors[groups==g].mean() for g in np.unique(groups)]))


class StateMLP(nn.Module):
    def __init__(self,outputs):
        super().__init__();self.net=nn.Sequential(nn.Linear(256,256),nn.SiLU(),nn.Linear(256,256),nn.SiLU(),nn.Linear(256,outputs))
    def forward(self,x):return self.net(x)


def fit_probes(root,kind,output,steps=2000):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(4);torch.manual_seed(0)
    x,b,a,y,groups,train_files=load_rows(root,kind,'train')
    vx,vb,va,vy,vgroups,val_files=load_rows(root,kind,'val')
    points=y.shape[1]//4;scale=.36 if kind=='rigid' else .6
    models={};selection={}
    # Shuffle whole source trajectories within motion regime; never shuffle frames independently.
    shuffled=y.copy();rng=np.random.default_rng(0)
    unique=np.unique(groups)
    for regime in sorted({Path(g).parent.name for g in unique}):
        names=[g for g in unique if Path(g).parent.name==regime]
        donor=rng.permutation(names)
        for receiver,source in zip(names,donor):shuffled[groups==receiver]=y[groups==source]
    for name,inputs,vinputs,labels in [('image',x,vx,y),('bank',b,vb,y),('action',a,va,y),('shuffled',x,vx,shuffled)]:
        candidates=[]
        for alpha in [.001,.1,10.,1000.]:
            model=fit_ridge(inputs,labels,alpha)
            score=source_error(ridge_predict(model,vinputs),vy,vgroups,points,scale)
            candidates.append((score,alpha,model))
        score,alpha,model=min(candidates,key=lambda item:item[0]);models[name]=model
        selection[name]=dict(alpha=alpha,validation_source_macro_epe_normalized=score)
    # Nonlinear readout guards against interpreting a weak linear probe as absence of information.
    device='cuda' if torch.cuda.is_available() else 'cpu'
    mean=x.mean(0);std=np.maximum(x.std(0),1e-5)
    tx=torch.from_numpy((x-mean)/std).to(device);ty=torch.from_numpy(y.copy()).to(device)
    ty[:,:points*3]/=scale
    network=StateMLP(y.shape[1]).to(device);optimizer=torch.optim.Adam(network.parameters(),lr=1e-3)
    losses=[]
    for step in range(steps):
        index=torch.randint(len(tx),(256,),device=device)
        prediction=network(tx[index]);loss=(prediction-ty[index]).square().mean()
        if not torch.isfinite(loss):raise ValueError('Nonfinite probe loss')
        optimizer.zero_grad();loss.backward();optimizer.step()
        if step%100==0:losses.append(dict(step=step,loss=float(loss.detach())))
    network.eval()
    with torch.no_grad():
        pred=network(torch.from_numpy((vx-mean)/std).to(device)).cpu().numpy();pred[:,:points*3]*=scale
    score=source_error(pred,vy,vgroups,points,scale)
    selected='mlp' if score<selection['image']['validation_source_macro_epe_normalized'] else 'ridge'
    chosen=pred if selected=='mlp' else ridge_predict(models['image'],vx)
    errors=np.linalg.norm((chosen[:,:points*3]-vy[:,:points*3]).reshape(-1,points,3),axis=-1)/scale
    visible=vy[:,points*3:]>=.5
    visible_errors=[errors[vgroups==g][visible[vgroups==g]].mean() for g in np.unique(vgroups) if visible[vgroups==g].any()]
    torch.save(dict(ridges=models,mlp={k:v.cpu() for k,v in network.state_dict().items()},mean=mean,std=std,
                    points=points,scale=scale,selected_image=selected,kind=kind),output/'probes.pt')
    write_json(output/'fit.json',dict(status='completed',kind=kind,points=points,scale_meters=scale,
               train_sources=len(np.unique(groups)),validation_sources=len(np.unique(vgroups)),
               frame_stride=4,lengths=[0,18],ridge_selection=selection,mlp_validation_source_macro_epe_normalized=score,
               selected_image=selected,visible_calibration_source_macro_epe=float(np.mean(visible_errors)),visible_calibration_sources=len(visible_errors),
               mlp_steps=steps,mlp_losses=losses,seed=0,device=device,
               supervision='Physical point IDs and visibility on train sources; validation selects readout only',
               train_files=train_files,validation_files=val_files,model_sha256=sha256(output/'probes.pt'),code=code_version()))
    print(kind,selection,'MLP',score,'selected',selected,flush=True)


class FrozenProbe:
    def __init__(self,path):
        self.payload=torch.load(path,map_location='cpu',weights_only=False)
        self.points=self.payload['points'];self.scale=self.payload['scale']
        self.network=StateMLP(self.points*4)
        self.network.load_state_dict(self.payload['mlp']);self.network.eval()
    @torch.no_grad()
    def image(self,z):
        x=pooled(z)
        if self.payload['selected_image']=='ridge':return ridge_predict(self.payload['ridges']['image'],x)
        value=self.network(torch.from_numpy((x-self.payload['mean'])/self.payload['std'])).numpy()
        value[:,:self.points*3]*=self.scale
        return value
    def shuffled(self,z):return ridge_predict(self.payload['ridges']['shuffled'],pooled(z))
    def action(self,features):return ridge_predict(self.payload['ridges']['action'],features)
    def bank(self,latents):return ridge_predict(self.payload['ridges']['bank'],bank_features(latents))
