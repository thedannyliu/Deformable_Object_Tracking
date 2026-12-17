"""Kubric pilot for a WAN-1.3B query/key backbone and the AllTracker update head."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import random
import sys
import time

import numpy as np
import torch
import torch.nn.functional as F
from torch import nn
from safetensors.torch import load_file

ROOT = Path(__file__).resolve().parents[1]
SHARED = Path("/storage/ice-shared/cs8803dml/Deformable-Tracking")
NATIVE = SHARED/"results/native_alltracker_matched"
WAN = SHARED / "checkpoints/Wan2.1-1.3B-Diffusers"
DIT = ROOT / "external/DiTracker"
sys.path[:0] = [str(DIT), str(DIT/"diffusers/src"), str(ROOT.parent/"mu_zero_tracking_audit/external/alltracker")]
from diffusers import AutoencoderKLWan, WanTransformer3DModel
from cotracker.datasets.kubric_movif_dataset import KubricMovifDataset
from nets.alltracker import Net
from peft import LoraConfig


class WanAllTracker(Net):
    def __init__(self, mode, frames):
        super().__init__(frames, init_weights=False)
        del self.cnn, self.dot_conv
        self.vae = AutoencoderKLWan.from_pretrained(WAN, subfolder="vae").eval().requires_grad_(False)
        self.layer = 15
        self.wan = WanTransformer3DModel.from_pretrained(WAN, subfolder="transformer").eval().requires_grad_(False)
        self.wan.blocks = self.wan.blocks[:self.layer+1]
        if mode == "lora":
            with torch.random.fork_rng(devices=[]):
                self.wan.add_adapter(LoraConfig(r=8, lora_alpha=8, target_modules=[
                f"blocks.{self.layer}.attn1.to_q", f"blocks.{self.layer}.attn1.to_k"]))
        self.register_buffer("prompt", load_file(str(WAN/"empty_prompt.safetensors"))["empty_prompt"], persistent=False)
        # Concatenating the branches sums their dot-product costs in AllTracker's CorrBlock.
        self.match = nn.Conv2d(1536, self.dim, 1, bias=False)
        self.detail = nn.Sequential(nn.Conv2d(3,32,5,2,2), nn.ReLU(),
             nn.Conv2d(32,64,3,2,1), nn.ReLU(), nn.Conv2d(64,self.dim,3,2,1))
        for name in ("mean","std"):
            values=getattr(self.vae.config, "latents_"+name)
            self.register_buffer("latent_"+name,torch.tensor(values).view(1,-1,1,1,1),persistent=False)

    def get_fmaps(self, images_, B, T, sw, is_training):
        n,_,h,w = images_.shape
        rgb = images_ * images_.new_tensor([.229,.224,.225])[None,:,None,None]
        rgb = rgb + images_.new_tensor([.485,.456,.406])[None,:,None,None]
        with torch.no_grad():
            latents = self.vae.encode((rgb*2-1).unsqueeze(2)).latent_dist.mode()
            latents = (latents-self.latent_mean)/self.latent_std
            latents = latents.squeeze(2).reshape(B,T,16,h//8,w//8).transpose(1,2)
        self.wan(latents, timestep=torch.full((B,),19,device=rgb.device,dtype=torch.long),
                 encoder_hidden_states=self.prompt.expand(B,-1,-1), layer_hooks=[self.layer], return_dict=False)
        proc=self.wan.blocks[self.layer].attn1.processor
        detail=self.detail(images_)
        def project(tokens):
            maps=tokens.transpose(1,2).reshape(n,h//16,w//16,1536).permute(0,3,1,2)
            maps=F.interpolate(self.match(maps.float()),size=detail.shape[-2:],mode="bilinear",align_corners=False)
            return torch.cat((maps,detail),dim=1)
        self.anchor=project(proc.query).reshape(B,T,2*self.dim,h//8,w//8)[:,0]
        keys=project(proc.key)
        del proc.query,proc.key
        return keys

    def forward_window(self, fmap1_single, fmaps2, *args, **kwargs):
        return super().forward_window(self.anchor, fmaps2, *args, **kwargs)


def batch(dataset, index, seed):
    torch.manual_seed(seed)
    np.random.seed(seed)
    random.seed(seed)
    sample, accepted=dataset.getitem_helper(index)
    if not accepted:
        raise ValueError(f"insufficient tracks in {dataset.seq_names[index]}")
    rgb=sample.video.float().cuda()[None]
    coords=sample.trajectory.float().cuda()
    vis=sample.visibility.bool().cuda()
    h,w=rgb.shape[-2:]
    xy=coords[0]
    keep=vis[0] & torch.isfinite(xy).all(-1) & (xy>=0).all(-1) & (xy[:,0]<=w-1) & (xy[:,1]<=h-1)
    if not keep.any(): raise ValueError("no usable first-frame query")
    return rgb,coords[:,keep],vis[:,keep]


def objective(model, batch_data, occluded_weight=1.0, multi_threshold_confidence=False):
    rgb,coords,vis=batch_data
    _,_,flow_steps,vc_steps=model(rgb,iters=3,is_training=True)
    t,_,h,w=rgb.shape[1:]
    anchor=coords[0]
    grid=(anchor/anchor.new_tensor([w-1,h-1])*2-1)[None,:,None].expand(t,-1,-1,-1)
    def sparse(tensor):
        return F.grid_sample(tensor[0],grid,align_corners=True).squeeze(-1).permute(0,2,1)
    loss=0
    for it,(flow,vc) in enumerate(zip(flow_steps[0],vc_steps[0])):
        xy=anchor[None]+sparse(flow)
        prob=sparse(vc).clamp(1e-6,1-1e-6)
        valid=vis & torch.isfinite(coords).all(-1)
        valid[0]=False
        if not valid.any(): raise ValueError("no visible post-query labels")
        error=(xy[valid]-coords[valid]).norm(dim=-1)
        pos=F.smooth_l1_loss(xy[valid],coords[valid])
        visible_target=vis[1:].float()
        if occluded_weight == 1.0:
            visibility=F.binary_cross_entropy(prob[1:,:,0],visible_target)
        else:
            weights=1+(occluded_weight-1)*(1-visible_target)
            errors=F.binary_cross_entropy(prob[1:,:,0],visible_target,reduction='none')
            visibility=(errors*weights).sum()/weights.sum()
        target=(error.detach()<4).float()
        if multi_threshold_confidence:
            radii=error.new_tensor([1,2,4,8,16])
            target=(error.detach()[:,None]<radii).float().mean(dim=1)
        confidence=F.binary_cross_entropy(prob[:,:,1][valid],target)
        loss=loss+.8**(len(flow_steps[0])-1-it)*(pos+visibility+confidence)
    return loss, float(error.detach().mean()), float((error.detach()<4).float().mean())


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["frozen","lora","native"],required=True)
    parser.add_argument("--steps",type=int,default=64)
    parser.add_argument("--epoch",action="store_true",help="Visit every training sequence once per epoch, in seeded random order.")
    parser.add_argument("--frames",type=int,default=4,choices=[4,8,16])
    args=parser.parse_args()
    torch.set_num_threads(2)
    torch.manual_seed(12)
    experiment=f"wan_alltracker_epoch_{args.frames}f" if args.epoch else "wan_alltracker_pilot"
    if not args.epoch and args.frames!=4: parser.error("Use --epoch for longer windows")
    out=SHARED/"results"/experiment/args.mode
    if args.mode=="native":
        if not args.epoch or args.frames!=16 or args.steps!=496:
            parser.error("The native control uses 496 Kubric updates and 16-frame windows.")
        out=NATIVE/"warmup"
        reference=SHARED/"results/wan_alltracker_epoch_16f/lora/metrics.jsonl"
        sequence_by_step={r["step"]:r["sequence"] for line in reference.read_text().splitlines()
                          if "sequence" in (r:=json.loads(line))}
        assert len(sequence_by_step)==496
    out.mkdir(parents=True,exist_ok=True)
    writer=(out/"training.lock").open("a")
    try:
        fcntl.flock(writer,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        print(f"Training {args.mode} already has a worker.",flush=True)
        return
    dataset=KubricMovifDataset(str(SHARED/"data/CoTracker3_Kubric/train"),
                     crop_size=(256,256),seq_len=args.frames,traj_per_sample=256,use_augs=False)
    dataset.seq_names.sort()
    assert len(dataset)==500
    model=(Net(args.frames,init_weights=True) if args.mode=="native" else WanAllTracker(args.mode,args.frames)).cuda()
    named={n:p for n,p in model.named_parameters() if p.requires_grad}
    opt=torch.optim.AdamW(named.values(),lr=2e-4)
    ckpt=out/"latest.pt"
    start=0
    if ckpt.exists():
        saved=torch.load(ckpt,map_location="cpu",weights_only=True)
        assert saved["mode"]==args.mode and set(saved["params"])==set(named)
        model.load_state_dict(saved["params"],strict=False)
        opt.load_state_dict(saved["optimizer"])
        start=saved["step"]
    def validate():
        rows=[]
        with torch.no_grad():
            for index in (496,497,498,499):
                _,epe,pck=objective(model,batch(dataset,index,3000+index))
                rows.append(dict(sequence=dataset.seq_names[index],epe=epe,pck4=pck))
        return rows
    def record(row):
        print(json.dumps(row),flush=True)
        with (out/"metrics.jsonl").open("a") as stream: stream.write(json.dumps(row)+"\n")
    if start==0:
        record(dict(step=0,validation=validate(),gpu=torch.cuda.get_device_name(),mode=args.mode,
                    trainable=sum(p.numel() for p in named.values()),job=os.getenv("SLURM_JOB_ID")))
    if 0 < start < args.steps:
        record(dict(step=start,resumed=True,gpu=torch.cuda.get_device_name(),job=os.getenv("SLURM_JOB_ID")))
    for step in range(start+1,args.steps+1):
        if args.epoch:
            epoch,offset=divmod(step-1,496)
            index=int(np.random.default_rng(144+epoch).permutation(496)[offset])
        else:
            index=int(np.random.default_rng(144+step).integers(496))
        if args.mode=="native":
            assert sequence_by_step[step]==dataset.seq_names[index]
        opt.zero_grad(set_to_none=True)
        for attempt in range(16):
            try:
                sample=batch(dataset,index,5000+step+attempt*1000000)
                loss,epe,pck=objective(model,sample)
                break
            except ValueError as exc:
                if not str(exc).startswith(("no usable","insufficient tracks","no visible post-query")) or attempt==15:
                    raise
        
        loss.backward()
        grad=torch.nn.utils.clip_grad_norm_(named.values(),1.,error_if_nonfinite=True).item()
        if args.mode=="lora" and step==1:
            adapter_grad=sum(float(p.grad.abs().sum()) for n,p in named.items() if "lora_" in n and p.grad is not None)
            assert adapter_grad>0
            record(dict(step=1,lora_grad_l1_after_clipping=adapter_grad))
        opt.step()
        record(dict(step=step,sequence=dataset.seq_names[index],loss=loss.item(),epe=epe,pck4=pck,grad=grad))
        if step%(62 if args.epoch else 16)==0 or step==args.steps:
            temp=ckpt.with_suffix(".tmp")
            torch.save(dict(mode=args.mode,step=step,params={n:p.detach().cpu() for n,p in named.items()},
                            optimizer=opt.state_dict()),temp)
            temp.replace(ckpt)
            record(dict(step=step,validation=validate(),peak_gib=torch.cuda.max_memory_allocated()/2**30))


if __name__=="__main__":
    main()
