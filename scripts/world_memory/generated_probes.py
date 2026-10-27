"""Readouts trained on frozen generated states, distinct from image-domain calibration."""
from pathlib import Path
import numpy as np
import torch
from torch import nn
from .core import read_json,write_json,sha256,code_version
from .probes import pooled,ordered_bank_features,action_features,fit_ridge,ridge_predict,source_error,reference_sources


def _rows(campaign,reference,kind,seed,condition,split):
    assert split in ['train','val'],'Held-out sources cannot train/select probes'
    images=[];banks=[];actions=[];labels=[];groups=[];records=[]
    root=Path(campaign)/kind/condition/f'trainseed{seed}'/'sampling0'/split
    files=sorted(root.glob('*/seed*/L*/completion.json'))
    expected=128 if split=='train' else 2*len(reference_sources(reference,kind,'val'))
    assert len(files)==expected,f'Incomplete generated probe inputs: {len(files)}/{expected}'
    for completion in files:
        folder=completion.parent;run=read_json(folder/'run.json');source=run['source'];length=run['length']
        assert sha256(folder/'predictions.npz')==read_json(completion)['artifacts']['predictions.npz']
        assert source['split']==split and length in [0,18]
        ref=Path(reference)/kind/split/source['regime']/f'seed{source["seed"]}'
        with np.load(ref/f'L{length}.npz') as data:
            target=np.concatenate([data['reference_xyz'][32:].reshape(64,-1),data['reference_visible_observed'][32:]],axis=1)
            a=action_features(data['robot_actions'],length)[32:]
        with np.load(ref/'L0.npz') as data:prefix=data['latents'][23:32]
        with np.load(folder/'predictions.npz') as data:z=data['latents']
        times=np.arange(0,64,4)
        images.append(pooled(z)[times]);banks.append(ordered_bank_features(np.concatenate([prefix,z]))[9:][times])
        actions.append(a[times]);labels.append(target[times]);groups.extend([source['output']]*len(times))
        records.append(dict(completion=str(completion),sha256=sha256(completion)))
    return [np.concatenate(v).astype(np.float32) for v in [images,banks,actions,labels]],np.asarray(groups),records


def _mlp(inputs,outputs):
    return nn.Sequential(nn.Linear(inputs,256),nn.SiLU(),nn.Linear(256,256),nn.SiLU(),nn.Linear(256,outputs))


def fit_generated_probes(campaign,reference,kind,seed,condition,output,steps=2000):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(4);torch.manual_seed(0)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    (x,b,a,y),groups,train_records=_rows(campaign,reference,kind,seed,condition,'train')
    (vx,vb,va,vy),vgroups,val_records=_rows(campaign,reference,kind,seed,condition,'val')
    shuffled=y.copy();rng=np.random.default_rng(0)
    for regime in sorted({Path(g).parent.name for g in np.unique(groups)}):
        names=[g for g in np.unique(groups) if Path(g).parent.name==regime]
        for receiver,donor in zip(names,rng.permutation(names)):shuffled[groups==receiver]=y[groups==donor]
    scale=.36 if kind=='rigid' else .6;models={};scores={};device='cuda' if torch.cuda.is_available() else 'cpu'
    for name,inputs,validation,target in [('current',x,vx,y),('bank',b,vb,y),('shuffled',b,vb,shuffled),('action',a,va,y)]:
        candidates=[]
        for alpha in [.001,.1,10.,1000.]:
            ridge=fit_ridge(inputs,target,alpha)
            score=source_error(ridge_predict(ridge,validation),vy,vgroups,8,scale)
            candidates.append((score,alpha,ridge))
        score,alpha,ridge=min(candidates,key=lambda value:value[0])
        result=dict(type='ridge',ridge=ridge);selection=dict(ridge_validation_epe=score,alpha=alpha)
        if name!='action':
            mean=inputs.mean(0);std=np.maximum(inputs.std(0),1e-5)
            tx=torch.from_numpy((inputs-mean)/std).to(device);ty=torch.from_numpy(target.copy()).to(device);ty[:,:24]/=scale
            torch.manual_seed(0)
            network=_mlp(inputs.shape[1],32).to(device);optimizer=torch.optim.Adam(network.parameters(),lr=1e-3)
            generator=torch.Generator(device=device).manual_seed(100)
            for step in range(steps):
                index=torch.randint(len(tx),(256,),device=device,generator=generator)
                loss=(network(tx[index])-ty[index]).square().mean()
                assert torch.isfinite(loss)
                optimizer.zero_grad();loss.backward();optimizer.step()
            network.eval()
            with torch.no_grad():prediction=network(torch.from_numpy((validation-mean)/std).to(device)).cpu().numpy();prediction[:,:24]*=scale
            mlp_score=source_error(prediction,vy,vgroups,8,scale);selection['mlp_validation_epe']=mlp_score
            if mlp_score<score:result=dict(type='mlp',mean=mean,std=std,weights={k:v.cpu() for k,v in network.state_dict().items()},inputs=inputs.shape[1])
        models[name]=result;selection['selected']=result['type'];scores[name]=selection
    torch.save(dict(models=models,scale=scale,kind=kind,condition=condition,seed=seed),output/'probes.pt')
    write_json(output/'fit.json',dict(status='completed',kind=kind,seed=seed,condition=condition,train_sources=len(np.unique(groups)),validation_sources=len(np.unique(vgroups)),
               training_lengths=[0,18],training_frame_stride=4,mlp_steps=steps,selection=scores,train_records=train_records,
               validation_records=val_records,model_sha256=sha256(output/'probes.pt'),code=code_version(),
               scope='Frozen generated-state probe; bank includes9ordered spatially pooled slots; train-only XYZ/visibility labels, validation-only readout selection; no test rows'))
    print('GENERATED PROBE',kind,condition,seed,scores,flush=True)


class GeneratedProbe:
    def __init__(self,path):
        self.payload=torch.load(path,map_location='cpu',weights_only=False);self.networks={}
        for name,record in self.payload['models'].items():
            if record['type']=='mlp':
                network=_mlp(record['inputs'],32);network.load_state_dict(record['weights']);network.eval();self.networks[name]=network
    @torch.no_grad()
    def predict(self,name,features):
        record=self.payload['models'][name]
        if record['type']=='ridge':return ridge_predict(record['ridge'],features)
        values=self.networks[name](torch.from_numpy((features-record['mean'])/record['std'])).numpy()
        values[:,:24]*=self.payload['scale'];return values
