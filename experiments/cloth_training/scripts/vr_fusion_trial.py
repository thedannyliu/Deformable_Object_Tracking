"""Paired VR-Folding trial with separate local matching distributions in AllTracker."""
import argparse
import fcntl
import json
import os
import time
from pathlib import Path

import numpy as np
import torch
from torch import nn

from train_domain_comparison import BASE, OUT as CONTROLS, VR, digest, sample_vr
from train_wan_alltracker import WanAllTracker, objective, SHARED
from vr_wan_alltracker import QUEUE, SlidingTracker, inputs, predict
from nets.blocks import CorrBlock

OUT = SHARED/'results/vr_wan_separate_cost_496'


class FusionTracker(WanAllTracker):
    def __init__(self):
        super().__init__('lora',16)
        self.offsets=(2*self.corr_radius+1)**2
        self.fusion=nn.Conv2d(2*self.offsets,self.offsets,1,bias=False)
        # Start with an equal mean of the two normalized offset distributions.
        with torch.no_grad():
            eye=torch.eye(self.offsets)
            self.fusion.weight.copy_(torch.cat((eye,eye),dim=1)[:,:,None,None]*.5)

    def forward_window(self,fmap1_single,fmaps2,visconfs8,iters=None,flowfeat=None,flows8=None,sw=None,is_training=False):
        b,t,c,h,w=fmaps2.shape
        anchor=self.anchor[:,None].expand(-1,t,-1,-1,-1).reshape(b*t,c,h,w)
        target=fmaps2.reshape_as(anchor)
        q_wan,q_rgb=anchor.chunk(2,dim=1)
        k_wan,k_rgb=target.chunk(2,dim=1)
        # Native CorrBlock uses view internally; the channel slices need contiguous storage.
        wan=CorrBlock(q_wan.contiguous(),k_wan.contiguous(),self.corr_levels,self.corr_radius)
        rgb=CorrBlock(q_rgb.contiguous(),k_rgb.contiguous(),self.corr_levels,self.corr_radius)
        assert not any((self.no_split,self.no_ctx,self.use_relmotion,self.use_sinrelmotion,self.use_sinmotion))
        # Same update path as the pinned default AllTracker forward_window.
        if flowfeat is None:flowfeat=q_wan
        emb=self.fetch_time_embed(t,anchor.dtype,is_training).reshape(1,t,self.dim,1,1)
        context=q_rgb+emb.expand(b,-1,-1,-1,-1).reshape(b*t,self.dim,1,1)
        base=self.coords_grid(b*t,h,w,device=anchor.device,dtype=anchor.dtype)
        visconfs8=visconfs8.reshape(b*t,2,h,w)
        flows=[];vis=[]
        for _ in range(iters):
            flows8=flows8.detach()
            coords=(base+flows8).detach()
            shape=(b*t,self.corr_levels,self.offsets,h,w)
            cw=wan(coords).reshape(shape).softmax(dim=2)
            cr=rgb(coords).reshape(shape).softmax(dim=2)
            costs=torch.cat((cw,cr),dim=2).reshape(-1,2*self.offsets,h,w)
            fused=self.fusion(costs).reshape(b*t,self.corr_channel,h,w)
            flowfeat=self.update_block(flowfeat,context,visconfs8,fused,flows8,t)
            weights=.25*self.upsample_weight(flowfeat)
            flows8=flows8+self.flow_head(flowfeat)
            visconfs8=visconfs8+self.visconf_head(flowfeat)
            flows.append(self.upsample_data(flows8,weights))
            vis.append(self.upsample_data(visconfs8,weights))
        return flows,vis,flows8,visconfs8,flowfeat


class SlidingFusion(SlidingTracker,FusionTracker):
    pass


def save(path,state):
    tmp=path.with_suffix('.tmp')
    torch.save(state,tmp)
    tmp.replace(path)


def initialize():
    path=OUT/'before.pt'
    with (OUT/'init.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if path.exists():return
        orig=BASE/'lora/latest.pt'
        sha=digest(orig)
        assert sha==json.loads((BASE/'comparison.json').read_text())['modes']['lora']['checkpoint_sha256']
        state=torch.load(orig,map_location='cpu',weights_only=True)
        torch.manual_seed(12)
        model=FusionTracker()
        assert set(state['params'])=={n for n,p in model.named_parameters() if p.requires_grad and n!='fusion.weight'}
        assert state['step']==496 and state['mode']=='lora'
        state['params']['fusion.weight']=model.fusion.weight.detach().clone()
        state['parent']=sha
        state['architecture']='separate WAN and RGB 9x9 offset softmax, shared 162-to-81 projection'
        save(path,state)


def load(path,training):
    state=torch.load(path,map_location='cpu',weights_only=True)
    torch.manual_seed(12)
    model=(FusionTracker() if training else SlidingFusion()).cuda()
    params={n:p for n,p in model.named_parameters() if p.requires_grad}
    assert set(params)==set(state['params'])
    missing=model.load_state_dict(state['params'],strict=False)
    assert not missing.unexpected_keys and set(params).isdisjoint(missing.missing_keys)
    if not training:return model.eval(),state,None
    groups=[p for n,p in params.items() if n!='fusion.weight']
    opt=torch.optim.AdamW(groups,lr=2e-4)
    if state['step']==496:
        opt.load_state_dict(state['optimizer'])
        opt.add_param_group({'params':[params['fusion.weight']],'lr':opt.param_groups[0]['lr']})
    else:
        opt.add_param_group({'params':[params['fusion.weight']]})
        opt.load_state_dict(state['optimizer'])
    return model,state,opt


def evaluate(stage,items):
    initialize()
    ck=OUT/(stage+'.pt')
    model,state,_=load(ck,False)
    assert state['step']=={'before':496,'after':992}[stage]
    sha=digest(ck)
    video,q,_=inputs(next(j for j in items if j['split']=='development'))
    predict(model,video,q,check=True)
    folder=OUT/stage
    folder.mkdir(exist_ok=True)
    for j in items:
        if j['split']!='evaluation':continue
        path=folder/(j['clip']+'.npz')
        with path.with_suffix('.lock').open('a') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:continue
            if path.exists():
                with np.load(path) as old:assert str(old['checkpoint_sha256'])==sha
                continue
            video,q,ids=inputs(j)
            pred=predict(model,video,q)
            with path.with_suffix('.tmp').open('wb') as f:
                np.savez_compressed(f,**pred,queries=q,point_ids=ids,rgb_sha256=j['rgb_sha256'],
                                    query_sha256=j['query_sha256'],checkpoint_sha256=sha,
                                    job=os.environ['SLURM_JOB_ID'],gpu=torch.cuda.get_device_name())
            path.with_suffix('.tmp').replace(path)
            print(stage,j['clip'],flush=True)


def train():
    before_scores = json.loads((OUT/'before_scores.json').read_text())
    assert before_scores['checkpoints']['before'] == digest(OUT/'before.pt')
    manifest=VR/'manifest/train.json'
    names=json.loads(manifest.read_text())['clips']
    assert len(set(names))==496
    # Reuse and verify every draw against the matched VR control.
    with (CONTROLS/'vr/train.jsonl').open() as log:
        controls = {}
        for line in log:
            row = json.loads(line)
            controls[row['step']] = row
            if row['step'] == 992:
                break
    assert set(controls)==set(range(497,993))
    with (OUT/'training.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if (OUT/'after.pt').exists():return
        latest=OUT/'latest.pt'
        model,state,opt=load(latest if latest.exists() else OUT/'before.pt',True)
        order=np.random.default_rng(145).permutation(496)
        history=state.get('trial_history',[])
        assert len(history)==state['step']-496
        for step in range(state['step']+1,993):
            started = time.time()
            name=names[order[step-497]]
            assert controls[step]['clips']==[name]
            sample=sample_vr(name,5000+step)
            assert controls[step]['queries']==[sample[1].shape[1]]
            opt.zero_grad(set_to_none=True)
            loss,_,_=objective(model,sample)
            loss.backward()
            if step==497:
                assert model.fusion.weight.grad.abs().sum().item()>0
            torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad],1.,error_if_nonfinite=True)
            opt.step()
            history.append(dict(step=step,clip=name,queries=sample[1].shape[1],loss=loss.item(),job=os.environ['SLURM_JOB_ID'],
                                started=started,finished=time.time(),device=torch.cuda.get_device_name()))
            if step%31==0 or step==992:
                state.update(step=step,trial_history=history,params={n:p.detach().cpu() for n,p in model.named_parameters() if p.requires_grad},
                             optimizer=opt.state_dict(),manifest_sha256=digest(manifest))
                save(latest,state)
                print('trained',step,flush=True)
        assert len({row['clip'] for row in history}) == 496
        timing = dict(updates=len(history), first_update_start=history[0]['started'], last_update_end=history[-1]['finished'],
                      update_seconds=sum(row['finished']-row['started'] for row in history),
                      devices=sorted({row['device'] for row in history}), parent_sha256=state['parent'],
                      before_sha256=before_scores['checkpoints']['before'], manifest_sha256=state['manifest_sha256'])
        progress = OUT/'training.json'
        temp = progress.with_suffix('.tmp')
        temp.write_text(json.dumps(timing, indent=2)+'\n')
        temp.replace(progress)
        os.link(latest,OUT/'after.pt')


def main():
    p=argparse.ArgumentParser()
    p.add_argument('phase',choices=['before','after','train'])
    phase=p.parse_args().phase
    torch.set_num_threads(2)
    OUT.mkdir(parents=True,exist_ok=True)
    if phase=='train':train()
    else:
        items=[json.loads(p.read_text()) for p in sorted(QUEUE.glob('*.json'))]
        assert sum(j['split']=='evaluation' for j in items)==192
        evaluate(phase,items)

if __name__=='__main__':main()
