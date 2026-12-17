"""Matched one-epoch VR-Folding experiments for the local WAN and released DiTracker architectures."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import time

import numpy as np
import torch
from peft import LoraConfig, get_peft_model

from train_domain_comparison import VR, SHARED, OCCLUSION, digest, sample_vr
from train_wan_alltracker import WanAllTracker, objective
from vr_ditracker import predictor, run, AUDIT, DIT, EvaluationPredictor
from vr_wan_alltracker import SlidingTracker, inputs, predict
from cotracker.models.core.cotracker.ditracker import DiTracker
from cotracker.models.core.cotracker.losses import sequence_loss, sequence_prob_loss, sequence_BCE_loss
from tracking_benchmark.evaluation.vr_official_metrics import score

DST=SHARED/'results/vr_adaptation_496'
QUEUE=AUDIT/'results/vr_fair100_20261028/queue/alltracker'
# Vary initialization independently of crop order and per-step query sampling.
COG_TRIALS = {
    'cog_alltracker': (42, False),
    'cog_alltracker_five': (42, True),
    'cog_alltracker_seed43': (43, False),
    'cog_alltracker_five_seed43': (43, True),
}
ARMS=('wan_hard4','wan_five_radii','dit_fresh','dit_open',*COG_TRIALS)
END=496


def hand_off_if_requested(folder):
    if os.getenv('COG_SPARE_WORKER') and (folder/'scheduled_worker').exists():
        print("Dedicated allocation ready; handing off saved work.",flush=True)
        raise SystemExit(0)


def fresh_ditracker():
    model=DiTracker(stride=4,corr_radius=3,corr_levels=4,window_len=60,num_virtual_tracks=64,
                    model_resolution=(480,720),linear_layer_for_vis_conf=True,latent_dim=64,
                    model_path=str(SHARED/'checkpoints/CogVideoX-2b'),layer_hooks=[17],head_hooks=[2],
                    cost_softmax=True,resnet_fuse_mode='concat')
    encoder=model.dit_fnet
    encoder.requires_grad_(False)
    targets=[]
    for name,_ in encoder.transformer.named_modules():
        fields=name.split('.')
        if len(fields)<4 or fields[0]!='transformer_blocks':continue
        i=int(fields[1])
        suffix='.'.join(fields[2:])
        if i<=17 and suffix in (('attn1.to_q','attn1.to_k') if i==17 else
                               ('attn1.to_q','attn1.to_k','attn1.to_v','attn1.to_out.0')):
            targets.append(name)
    assert len(targets)==17*4+2
    encoder.transformer=get_peft_model(encoder.transformer,LoraConfig(r=128,lora_alpha=64,target_modules=targets))
    encoder.transformer.to(torch.bfloat16)
    encoder.transformer.enable_gradient_checkpointing()
    return model.cuda()


def make_model(arm, training):
    torch.manual_seed(COG_TRIALS[arm][0] if arm in COG_TRIALS else 42)
    if arm.startswith('wan'):
        model=(WanAllTracker if training else SlidingTracker)('lora',16).cuda()
        parent=OCCLUSION/'weighted/step_26096.pt'
        state=torch.load(parent,map_location='cpu',weights_only=True)
        assert state['trial']=='weighted' and state['step']==26096
        params={n:p for n,p in model.named_parameters() if p.requires_grad}
        assert set(state['params'])==set(params)
        model.load_state_dict(state['params'],strict=False)
        optimizer=torch.optim.AdamW(params.values(),lr=5e-5)
        optimizer.load_state_dict(state['optimizer'])
        for group in optimizer.param_groups:group['lr']=5e-5
        return model,optimizer,None
    model=predictor().model if arm=='dit_open' else fresh_ditracker()
    if arm in COG_TRIALS:
        from cog_alltracker import SlidingCogVideoAllTracker
        model=SlidingCogVideoAllTracker(model.dit_fnet).cuda()
    model.dit_fnet.vae.requires_grad_(False)
    for n,p in model.dit_fnet.named_parameters():
        p.requires_grad_('.lora_' in n)
        if p.requires_grad:p.data=p.data.float()
    params=[p for p in model.parameters() if p.requires_grad]
    assert sum('.lora_' in n for n,p in model.named_parameters() if p.requires_grad)==140
    optimizer=torch.optim.AdamW(params,lr=2e-4,weight_decay=5e-4,eps=1e-8)
    scheduler=torch.optim.lr_scheduler.OneCycleLR(optimizer,max_lr=2e-4,total_steps=END,
                         pct_start=.05,cycle_momentum=False,anneal_strategy='cos')
    return model,optimizer,scheduler


def model_state(model, arm):
    keys={n for n,p in model.named_parameters() if p.requires_grad}
    keys.update(n for n,_ in model.named_buffers() if not n.startswith(('dit_fnet.','vae.','wan.')))
    return {k:v for k,v in model.state_dict().items() if k in keys}


def sample(names, order, step):
    name=names[order[step-1]]
    seed=97000+step
    rgb,xy,visible=sample_vr(name,seed)
    if xy.shape[1]>16:
        ids=np.random.default_rng(seed).choice(xy.shape[1],16,replace=False)
        xy,visible=xy[:,ids],visible[:,ids]
    return name,rgb,xy,visible


def dit_loss(model,rgb,xy,vis):
    # VR can lack coordinates behind a fold. Preserve visibility supervision and mask missing coordinates.
    valid=torch.isfinite(xy).all(-1)
    mask=valid & vis
    n=xy.shape[1]
    indices=torch.multinomial(mask.T.float(),1).squeeze(1)
    q=torch.cat((indices[:,None],xy[indices,torch.arange(n,device=xy.device)]),dim=-1)[None].float()
    assert torch.isfinite(q).all()
    tracks=[torch.nan_to_num(xy,nan=0.,posinf=0.,neginf=0.)[None]]
    visible=[vis.float()[None]]
    valids=[valid.float()[None]]
    with torch.autocast('cuda',dtype=torch.bfloat16):
        _,_,_,(pc,pv,pconf,_)=model(rgb,q,iters=4,is_train=True)
    # Run upstream BCE in FP32. Its masking and positive confidence radius follow train.py.
    pc=[[x.float() for x in group] for group in pc]
    pv=[[x.float() for x in group] for group in pv]
    pconf=[[x.float() for x in group] for group in pconf]
    return (.05*sequence_loss(pc,tracks,valids,vis=visible,gamma=.8,add_huber_loss=True,loss_only_for_visible=True)
            +.01*sequence_loss(pc,tracks,valids,vis=[1-visible[0]],gamma=.8,loss_only_for_visible=True)
            +sequence_prob_loss(pc,pconf,tracks,[mask.float()[None]]).mean()+sequence_BCE_loss(pv,visible))


def save(path,obj):
    tmp=path.with_suffix('.tmp')
    torch.save(obj,tmp)
    tmp.replace(path)


def train(arm,folder,model,opt,sched):
    manifest=VR/'manifest/train.json'
    names=json.loads(manifest.read_text())['clips']
    assert len(names)==len(set(names))==END
    held={json.loads(p.read_text())['source_group'] for p in QUEUE.glob('*.json')}
    assert {n.split('_',1)[1] for n in names}.isdisjoint(held)
    order=np.random.default_rng(42).permutation(len(names))
    latest=folder/'latest.pt'
    state_keys=model_state(model,arm).keys()
    design={'arm':arm,'manifest':digest(manifest),'steps':END,'schedule_seed':42,
            'training_resolution':[256,256],'frames':16,'batch':1}
    if arm.startswith('wan'):
        design['parent_sha256']=digest(OCCLUSION/'weighted/step_26096.pt')
    if arm=='dit_open':
        design['parent_sha256']=[digest(SHARED/'checkpoints/DiTracker'/f) for f in ('model.pth','pytorch_lora_weights.safetensors')]
    if arm in COG_TRIALS and arm!='cog_alltracker':
        seed,five=COG_TRIALS[arm]
        # Reuse the exact same initialization for the two losses, even across GPU models.
        if seed==42:
            initial=DST/'cog_alltracker/initial.pt'
        else:
            init_dir=DST/'cog_alltracker_init43'
            init_dir.mkdir(exist_ok=True)
            initial=init_dir/'initial.pt'
            with (init_dir/'init.lock').open('a') as lock:
                fcntl.flock(lock,fcntl.LOCK_EX)
                if not initial.exists():
                    save(initial,{'model':{n:p.cpu() for n,p in model_state(model,arm).items()}})
        design.update(initial_sha256=digest(initial),initialization_seed=seed,
                      confidence_target='five radii' if five else '4 px')
        if not latest.exists():
            initial_state=torch.load(initial,map_location='cpu',weights_only=True)['model']
            assert set(initial_state)==state_keys
            model.load_state_dict(initial_state,strict=False)
            del initial_state
    history=[]
    if latest.exists():
        state=torch.load(latest,weights_only=True,map_location='cpu')
        assert state['design']==design and set(state['model'])==state_keys
        model.load_state_dict(state['model'],strict=False)
        opt.load_state_dict(state['optimizer'])
        if sched:sched.load_state_dict(state['scheduler'])
        history=state['history']
        del state
    elif arm=='dit_fresh' or arm in COG_TRIALS:
        save(folder/'initial.pt',{'model':{n:p.cpu() for n,p in model_state(model,arm).items()},'design':design})
    if len(history)==END:return
    model.train()
    if arm.startswith('wan'):
        model.vae.eval()
        model.wan.eval()
    else:model.dit_fnet.vae.eval()
    for step in range(len(history)+1,END+1):
        name,rgb,xy,vis=sample(names,order,step)
        torch.manual_seed(24000+step)
        np.random.seed(24000+step)
        opt.zero_grad(set_to_none=True)
        if arm.startswith('wan'):
            loss=objective(model,(rgb,xy,vis),occluded_weight=2.,multi_threshold_confidence=arm=='wan_five_radii')[0]
        elif arm in COG_TRIALS:
            loss=objective(model,(rgb,xy,vis),multi_threshold_confidence=COG_TRIALS[arm][1])[0]
        else:loss=dit_loss(model,rgb,xy,vis)
        loss.backward()
        if step==1:
            assert any(p.grad is not None and torch.count_nonzero(p.grad).item() for n,p in model.named_parameters() if '.lora_' in n)
        torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad],1,error_if_nonfinite=True)
        opt.step()
        if sched:sched.step()
        history.append(dict(step=step,clip=name,queries=xy.shape[1],loss=loss.item(),time=time.time(),gpu=torch.cuda.get_device_name()))
        if step==1 or step%31==0:
            save(latest,dict(model={n:p.cpu() for n,p in model_state(model,arm).items()},optimizer=opt.state_dict(),
                             scheduler=sched.state_dict() if sched else None,design=design,history=history))
            print(arm,step,history[-1],flush=True)
            hand_off_if_requested(folder)


def evaluate(arm,folder,model,initial=False):
    out=folder/('before' if initial else 'after')
    out.mkdir(exist_ok=True)
    weights=folder/('initial.pt' if initial else 'latest.pt')
    state=torch.load(weights,map_location='cpu',weights_only=True)
    if not initial:assert len(state['history'])==END
    assert model_state(model,arm).keys()==state['model'].keys()
    model.load_state_dict(state['model'],strict=False)
    del state
    model.eval()
    predictor_model=None if arm.startswith('wan') or arm in COG_TRIALS else EvaluationPredictor(model,interp_shape=(480,720),grid_size=5,single_point=False,n_iters=6).cuda().eval()
    groups={'uniform':[],'texture':[]}
    sha=digest(weights)
    items=[json.loads(path.read_text()) for path in sorted(QUEUE.glob('*.json'))]
    by_garment={}
    for item in items:
        if item['split']=='evaluation':
            by_garment.setdefault(item['category'],{}).setdefault(item['source_group'],{})[item['condition']]=item
    assert len(by_garment)==4 and all(len(g)==24 for g in by_garment.values())
    rng=np.random.default_rng(2026)
    batches=[[g[name] for name in rng.permutation(sorted(g))] for _,g in sorted(by_garment.items())]
    # Every eight successive clips cover all four categories and both appearances.
    sequence=(pair[c] for quartets in zip(*batches) for pair in quartets for c in ('uniform','texture'))
    for item in sequence:
        hand_off_if_requested(folder)
        dst=out/(item['clip']+'.metrics')
        if dst.exists():
            row=json.loads(dst.read_text())
            assert row['sha256']==sha
        else:
            if predictor_model is None:
                video,q,ids=inputs(item)
                if arm in COG_TRIALS:torch.manual_seed(0)
                pred=predict(model,video,q)
                gt_path=AUDIT/item['path']/'gt.npz'
                assert digest(gt_path)==item['gt_sha256']
                with np.load(gt_path) as gt:
                    np.testing.assert_array_equal(gt['point_ids'],ids)
                    values=score(gt,pred,q,(256,256))
                pred_path=dst.with_suffix('.npz')
                with dst.with_suffix('.npz.tmp').open('wb') as f:
                    np.savez_compressed(f,**pred,queries=q,point_ids=ids,checkpoint_sha256=sha,
                                        rgb_sha256=item['rgb_sha256'],query_sha256=item['query_sha256'])
                dst.with_suffix('.npz.tmp').replace(pred_path)
            else:
                run(item,predictor_model,out)
                values=json.loads(dst.with_suffix('.json').read_text())['metrics']
            row=dict(sha256=sha,clip=item['clip'],garment=item['source_group'],
                AJ=100*values['average_jaccard'],OA=100*values['occlusion_accuracy'],
                delta_avg=100*values['average_pts_within_thresh'])
            tmp=dst.with_suffix('.tmp_metrics')
            tmp.write_text(json.dumps(row));tmp.replace(dst)
        groups[item['condition']].append(row)
    assert all(len(g)==len({r['garment'] for r in g})==96 for g in groups.values())
    result={c:{k:float(np.mean([r[k] for r in g])) for k in ('AJ','OA','delta_avg')} for c,g in groups.items()}
    tmp=out/'summary.tmp'
    tmp.write_text(json.dumps(result,indent=2));tmp.replace(out/'summary.json')
    print(arm,out.name,result,flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('arm',choices=ARMS)
    parser.add_argument('stage',choices=['train','after','before'])
    args=parser.parse_args()
    folder=DST/args.arm
    folder.mkdir(exist_ok=True,parents=True)
    if args.arm in COG_TRIALS and args.arm!='cog_alltracker' and os.getenv('SLURM_ARRAY_JOB_ID'):
        (folder/'scheduled_worker').touch()
    hand_off_if_requested(folder)
    torch.set_num_threads(2)
    gpu_id=str(torch.cuda.get_device_properties(0).uuid)
    with (folder/(args.stage+'.lock')).open('a') as lock, (DST/('gpu_'+gpu_id+'.lock')).open('a') as gpu_lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if args.stage!='train' and (folder/args.stage/'summary.json').exists():
            needs_dev=(args.arm in COG_TRIALS and args.arm!='cog_alltracker' and args.stage=='after'
                       and not (folder/'dev_496/summary.json').exists())
            if not needs_dev:return
        # Full-resolution inference can occupy most of one GPU. Serialize it with other arms on that GPU.
        fcntl.flock(gpu_lock,fcntl.LOCK_SH if args.stage=='train' else fcntl.LOCK_EX)
        model,opt,sched=make_model(args.arm, args.stage=='train')
        if args.stage=='train':train(args.arm,folder,model,opt,sched)
        else:
            evaluate(args.arm,folder,model,initial=args.stage=='before')
            if args.arm in COG_TRIALS and args.arm!='cog_alltracker' and args.stage=='after':
                from dit_vr_continuation import score_split
                items=[json.loads(p.read_text()) for p in sorted(QUEUE.glob('*.json'))]
                dev=[item for item in items if item['split']=='development']
                assert len(dev)==8 and len({item['source_group'] for item in dev})==4
                score_split(model,dev,folder/'dev_496',folder/'latest.pt')


if __name__=='__main__':main()
