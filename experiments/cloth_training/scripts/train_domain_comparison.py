"""Continue a single checked Kubric LoRA checkpoint on either training domain."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import time

import numpy as np
import torch

from train_wan_alltracker import SHARED, NATIVE, Net, WanAllTracker, KubricMovifDataset, batch, objective

OUT = SHARED/'results/wan_domain_comparison'
BASE = SHARED/'results/wan_alltracker_epoch_16f'
VR = SHARED/'data/VR_Folding_train'
FIRST = 992
FINAL = 25600
OCCLUSION = SHARED/'results/wan_vr_occlusion_trial'
ABLATIONS = SHARED/'results/wan_vr_ablations'
TRIAL_MIDDLE, TRIAL_END = FINAL+248, FINAL+496


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sample_vr(name, seed):
    folder=VR/'prepared'/name
    rng=np.random.default_rng(seed)
    rgb=np.load(folder/'rgb.npy',mmap_mode='r')
    with np.load(folder/'gt.npz') as gt:
        choices=rng.permutation(len(rgb)-15)
        for t in choices:
            sl=slice(t,t+16)
            xy=gt['tracks'][sl].astype('float32')
            visible=gt['visible'][sl].astype(bool)
            known=gt['visibility_labeled'][sl].astype(bool)
            pos=gt['position_labeled'][sl].astype(bool)
            # Every retained query has known visibility throughout its crop. Unknown
            # positions never enter the regression loss or the confidence targets.
            keep=visible[0]&known.all(0)&pos[0]&np.isfinite(xy[0]).all(1)&(xy[0]>=0).all(1)&(xy[0]<=255).all(1)
            xy[~pos]=np.nan
            if (keep & (visible[1:] & pos[1:]).any(0)).any():
                video=torch.from_numpy(rgb[sl].copy()).permute(0,3,1,2)[None].cuda().float()
                return video,torch.from_numpy(xy[:,keep]).cuda(),torch.from_numpy(visible[:,keep]).cuda()
    raise ValueError(f'no usable first-frame query: {name}')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('domain',choices=['kubric','vr'])
    parser.add_argument('--until',type=int,required=True)
    parser.add_argument('--occlusion-trial',choices=['control','weighted'])
    parser.add_argument('--vr-lora-policy',choices=['fixed','adapt'])
    parser.add_argument('--seconds',type=int,default=0)
    parser.add_argument('--spare',action='store_true',help='Use an idle allocation until the dedicated job requests a handoff.')
    parser.add_argument('--native',action='store_true',help='Replay the selected domain with the native ConvNeXt AllTracker.')
    args=parser.parse_args()
    torch.set_num_threads(2)
    torch.manual_seed(12)
    trial=args.occlusion_trial
    policy=args.vr_lora_policy
    if policy and (args.native or trial or args.domain!='vr' or args.until!=FIRST):
        parser.error('The LoRA ablation replays 496 VR updates from the shared warm-up.')
    if trial and (args.native or args.domain!='vr'):parser.error('The occlusion trial uses WAN on VR.')
    milestones=(TRIAL_MIDDLE,TRIAL_END) if trial else (FIRST,FINAL)
    if args.until not in milestones:parser.error(f'expected one of {milestones} for this branch')
    occluded_weight=2.0 if trial=='weighted' else 1.0
    mode='native' if args.native else 'lora'
    out=OCCLUSION/trial if trial else (NATIVE if args.native else OUT)/args.domain
    if policy:out=ABLATIONS/'training'/policy
    out.mkdir(parents=True,exist_ok=True)
    lock=(out/'train.lock').open('a')
    handoff=out/'scheduled_worker_waiting'
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        if args.spare:
            print('Training already active',flush=True)
            return
        if args.until==FINAL:handoff.touch()
        fcntl.flock(lock,fcntl.LOCK_EX)
    handoff.unlink(missing_ok=True)
    if args.native:
        orig=NATIVE/'warmup/latest.pt'
        parent=digest(orig)
        with (OUT/args.domain/'train.jsonl').open() as reference:
            draws={r['step']:(r['clips'],r['queries']) for line in reference if (r:=json.loads(line))}
        assert set(draws)==set(range(497,FINAL+1))
        model=Net(16,init_weights=False).cuda()
    else:
        if trial:
            orig=OUT/'vr'/f'step_{FINAL}.pt'
            parent=json.loads((OUT/f'score_{FINAL}/comparison.json').read_text())['checkpoints']['vr']
        else:
            orig=BASE/'lora/latest.pt'
            parent=json.loads((BASE/'comparison.json').read_text())['modes']['lora']['checkpoint_sha256']
        assert digest(orig)==parent
        model=WanAllTracker('lora',16).cuda()
    params={k:v for k,v in model.named_parameters() if v.requires_grad}
    opt=torch.optim.AdamW(params.values(),lr=2e-4)
    path=out/'latest.pt'
    resume=path.exists()
    state=torch.load(path if resume else orig,map_location='cpu',weights_only=True)
    assert state['mode']==mode and set(state['params'])==set(params)
    assert (resume and state['domain']==args.domain and state['parent']==parent) or (not resume and state['step']==(FINAL if trial else 496))
    if trial and resume:assert state['trial']==trial and state['occluded_weight']==occluded_weight
    model.load_state_dict(state['params'],strict=False)
    opt.load_state_dict(state['optimizer'])
    if policy:
        if resume:assert state['lora_policy']==policy
        with (OUT/'vr/train.jsonl').open() as reference:
            draws={}
            for line in reference:
                row=json.loads(line)
                draws[row['step']]=(row['clips'],row['queries'])
                if row['step']==FIRST:break
        lora={k:v for k,v in params.items() if '.lora_' in k}
        assert len(lora)==4 and all('attn1.to_q' in k or 'attn1.to_k' in k for k in lora)
        if policy=='fixed':
            for p in lora.values():p.requires_grad_(False)
    start=state['step']
    if resume and start in milestones and not (out/f'step_{start}.pt').exists():
        os.link(path,out/f'step_{start}.pt')
    if start>=args.until:return
    # A preemption can leave logged optimizer updates after the last atomic
    # checkpoint. Replay their deterministic draws and keep one row per update.
    log_path=out/'train.jsonl'
    if log_path.exists():
        tmp=log_path.with_suffix('.recovering')
        with log_path.open() as source,tmp.open('w') as target:
            for line in source:
                try:row=json.loads(line)
                except json.JSONDecodeError:
                    if line.endswith('\n'):raise
                    break
                if row['step']>start:break
                target.write(line)
        tmp.replace(log_path)
    if args.until==FINAL and not args.native:
        assert (OUT/'score_992/comparison.json').is_file(), 'paired milestone comparison required'
    if args.domain=='kubric':
        ds=KubricMovifDataset(str(SHARED/'data/CoTracker3_Kubric/train'),crop_size=(256,256),seq_len=16,
                              traj_per_sample=256,use_augs=False)
        ds.seq_names.sort()
        names=ds.seq_names[:496]
        assert names==[f'{i:04d}' for i in range(496)]
        data_id=hashlib.sha256('\n'.join(names).encode()).hexdigest()
    else:
        manifest=VR/'manifest/train.json'
        data_id=digest(manifest)
        names=json.loads(manifest.read_text())['clips']
        assert len(names)==496 and len(set(names))==496
    if resume or trial:assert state['data_id']==data_id
    del state
    deadline=time.monotonic()+args.seconds if args.seconds else float('inf')
    def snapshot(step):
        tmp=out/'latest.tmp'
        trial_info={'trial':trial,'occluded_weight':occluded_weight} if trial else {}
        if policy:trial_info['lora_policy']=policy
        torch.save(dict(**trial_info,mode=mode,domain=args.domain,parent=parent,data_id=data_id,step=step,params={k:p.detach().cpu() for k,p in params.items()},
                        optimizer=opt.state_dict()),tmp)
        tmp.replace(path)
        if step in milestones or (args.native and (args.domain,step) in {
                ('kubric',4526),('kubric',10602),('vr',5952),('vr',16616)}):
            milestone=out/f'step_{step}.pt'
            if not milestone.exists():os.link(path,milestone)
    base_batch=496
    with (out/'train.jsonl').open('a',buffering=1) as log:
        for step in range(start+1,args.until+1):
            bs=1 if step<=FIRST else 4
            first_sample=step-1 if bs==1 else FIRST+(step-FIRST-1)*bs
            opt.zero_grad(set_to_none=True)
            losses=[]; clips=[]; queries=[]
            if trial or policy:draw_hash=hashlib.sha256()
            for offset in range(bs):
                draw=first_sample+offset
                epoch,index=divmod(draw,base_batch)
                idx=int(np.random.default_rng(144+epoch).permutation(base_batch)[index])
                for retry in range(16):
                    seed=5001+draw+1000000*retry
                    try:
                        if args.domain=='vr':sample=sample_vr(names[idx],seed)
                        else:sample=batch(ds,idx,seed)
                        rgb,xy,vis=sample
                        if xy.shape[1]>16:
                            ids=np.random.default_rng(seed).choice(xy.shape[1],16,replace=False)
                            xy,vis=xy[:,ids],vis[:,ids]
                        if not (vis[1:] & torch.isfinite(xy[1:]).all(-1)).any():raise ValueError('no visible post-query labels')
                        if trial or policy:
                            # Align stochastic model operations as well as the clips, crops and points.
                            torch.manual_seed(seed)
                            np.random.seed(seed)
                            draw_hash.update(seed.to_bytes(8,'little'))
                            draw_hash.update(xy.detach().cpu().numpy().tobytes())
                            draw_hash.update(vis.detach().cpu().numpy().tobytes())
                        loss,epe,pck=objective(model,(rgb,xy,vis),occluded_weight=occluded_weight)
                        break
                    except ValueError as e:
                        if retry==15 or not str(e).startswith(('no usable','insufficient tracks','no visible post-query')):raise
                (loss/bs).backward()
                losses.append(loss.item());clips.append(names[idx]);queries.append(xy.shape[1])
            if args.native or policy:
                assert (clips,queries)==draws[step], f'mismatched {args.domain} training draw at step {step}'
            torch.nn.utils.clip_grad_norm_(params.values(),1.,error_if_nonfinite=True)
            opt.step()
            metadata={'draw_sha256':draw_hash.hexdigest(),'occluded_weight':occluded_weight} if trial else {}
            if policy:metadata={'draw_sha256':draw_hash.hexdigest(),'lora_policy':policy}
            log.write(json.dumps(dict(**metadata,step=step,batch=bs,loss=float(np.mean(losses)),clips=clips,queries=queries,
                    job=os.environ['SLURM_JOB_ID'],device=torch.cuda.get_device_name(),time=time.time()))+'\n')
            stop=time.monotonic()>=deadline or (args.spare and handoff.is_file())
            if step%62==0 or step==args.until or stop:
                snapshot(step)
                print(args.domain,step,'/',args.until,flush=True)
                if stop:return

if __name__=='__main__':main()
