"""Released memory point trackers on frozen queries; no future reference input."""
from tracking_benchmark import repository_relative_path
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import types

# CuPy needs all CUDA wheel libraries visible before the interpreter starts.
if os.environ.get('MEMORY_CUDA_LIBS_READY') != '1':
    libs = list((Path(sys.prefix)/'lib/python3.10/site-packages/nvidia').glob('*/lib'))
    os.environ['LD_LIBRARY_PATH'] = ':'.join(map(str,libs)) + ':' + os.environ.get('LD_LIBRARY_PATH','')
    os.environ['MEMORY_CUDA_LIBS_READY'] = '1'
    os.execv(sys.executable,[sys.executable,*sys.argv])

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from tracking_benchmark.adapters.memory_tracking_utils import observation_frames, expand_to_source, sample_dense, spatial_correlation_reference
from tracking_benchmark.core.geometry_bridge import resize_matrix, transform_uv

ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(8*1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def taptr(rgb, frames, queries):
    repo=ROOT/'external/TAPTR';sys.path.insert(0,str(repo))
    audit=dict(backend='upstream ms_deform_attn_core_pytorch on CUDA; compiled kernel not used',deformable_attention_calls=0,temporal_attention_calls=0,max_temporal_history_length=0,global_matching='not implemented in released streaming path (TODO in upstream)')
    module=types.ModuleType('MultiScaleDeformableAttention')
    def forward(value,shapes,start,locations,weights,step):
        from models.dino.ops.functions.ms_deform_attn_func import ms_deform_attn_core_pytorch
        audit['deformable_attention_calls']+=1
        return ms_deform_attn_core_pytorch(value,shapes,locations,weights)
    module.ms_deform_attn_forward=forward
    def backward(*args):raise RuntimeError('Inference only')
    module.ms_deform_attn_backward=backward
    sys.modules['MultiScaleDeformableAttention']=module
    from util.slconfig import SLConfig
    from models.dino.taptr import build_taptr
    config_path=repo/'config/TAPTRv3_resnet18_384x512.py'
    config=SLConfig.fromfile(str(config_path))
    args=types.SimpleNamespace(**config._cfg_dict)
    args.device='cuda';args.dataset_file='tapvid_davis_first';args.use_torchvision_pretrain=False
    model,_,_=build_taptr(args)
    ck=ROOT/'checkpoints/taptr_v3/taptrv3_resnet18.pth'
    state=torch.load(ck,map_location='cpu',weights_only=False)['ema_model']
    state={k.removeprefix('module.'):v for k,v in state.items()}
    model.load_state_dict(state,strict=True);model.cuda().eval()
    for name,layer in model.named_modules():
        if name.endswith('ltemp_self_attn'):
            def hook(mod,inp,out):
                audit['temporal_attention_calls']+=1
                audit['max_temporal_history_length']=max(audit['max_temporal_history_length'],inp[1].shape[0])
            layer.register_forward_hook(hook)
    T=len(frames);N=len(queries);H,W=rgb.shape[1:3]
    # Match upstream torchvision tensor resize and endpoint-normalized queries.
    from torchvision.transforms.functional import resize
    video=torch.from_numpy(np.array(rgb[frames])).permute(0,3,1,2).float()/255
    video=resize(video,[384,512],antialias=True)
    video=(video-torch.tensor([.485,.456,.406])[None,:,None,None])/torch.tensor([.229,.224,.225])[None,:,None,None]
    uv=torch.from_numpy(queries[:,1:]).cuda()/torch.tensor([W-1,H-1],device='cuda')
    boxes=torch.cat([uv,torch.full_like(uv,.01)],-1)[:,None,:].repeat(1,T,1)
    target=dict(pt_boxes=boxes,pt_tracking_mask=torch.ones(N,T,dtype=torch.bool,device='cuda'),pt_labels=torch.full((N,T),2,dtype=torch.long,device='cuda'),num_real_pt=torch.tensor([N],device='cuda'),query_frames=torch.zeros(N,dtype=torch.long,device='cuda'))
    with torch.inference_mode():out,_=model.streaming_forward(video[None],[target])
    pred=out['full_seq_output'];xy=pred['pred_boxes'][...,:2];logits=pred['pred_logits']
    if xy.ndim==4:xy=xy[0];logits=logits[0]
    assert xy.shape==(T,N,2),(xy.shape,T,N)
    score=logits[...,1].sigmoid()
    assert audit['deformable_attention_calls']>0
    assert len(frames)<2 or audit['temporal_attention_calls']>0
    return (xy*xy.new_tensor([W-1,H-1])).cpu().numpy(),(score>.45).cpu().numpy(),score.cpu().numpy(),dict(repo='TAPTR',checkpoint=str(repository_relative_path(ck, ROOT)),checkpoint_sha256=sha(ck),config=str(repository_relative_path(config_path, ROOT)),config_sha256=sha(config_path),internal_wh=[512,384],precision='FP32',visibility_threshold=.45,visibility_rule='official sigmoid(logit class1) >0.45',pixel_convention='upstream endpoint normalized x/(W-1),y/(H-1); image torchvision bilinear antialias resize; no query snapping',attention_audit=audit,temporal_access='released streaming_forward; all previous point features; no global matching in released path',checkpoint_load='strict EMA incl backbone; no redundant ImageNet download',query_placeholders='only original query repeated into API boxes; no post-query reference read')


def spot(rgb,frames,queries):
    repo=ROOT/'external/SPOT';sys.path.insert(0,str(repo))
    import cupy
    compatibility=None
    if not hasattr(cupy.cuda,'compile_with_cache'):
        cupy.cuda.compile_with_cache=cupy.cuda.compiler._compile_module_with_cache
        compatibility='CuPy old compile_with_cache name maps to _compile_module_with_cache; same CUDA source'
    from spot.models.shelf import SPOT
    from spot.utils.io import read_config
    from inference import inference_core
    from inference import memory_manager
    import spot.softsplat as softsplat
    config=types.SimpleNamespace(mem_every=1,max_mid_term_frames=4,min_mid_term_frames=3,infer_num_iter=16,splatting_type='linear',extrapolate=2,ablate_fuser=False)
    model=SPOT(read_config(str(repo/'configs/raft_patch_4_alpha.json')),mixed_precision=False,cfg=config)
    ck=repo/'ckpts/spot.pth';state=torch.load(ck,map_location='cpu',weights_only=False)
    model.load_state_dict(state,strict=True);model.cuda().eval()
    audit=dict(memory_reads=0,memory_writes=0,softsplat_calls=0,flash_attention_calls=0,cupy_compatibility=compatibility)
    original_flash=memory_manager.flash_attn_func
    def flash(*a,**kw):audit['flash_attention_calls']+=1;return original_flash(*a,**kw)
    memory_manager.flash_attn_func=flash
    original_splat=inference_core.forward_warping
    def splat(*a,**kw):audit['softsplat_calls']+=1;return original_splat(*a,**kw)
    inference_core.forward_warping=splat
    processor=inference_core.InferenceCore(model,config)
    original_read=processor.memory.match_memory;original_write=processor.memory.add_memory
    def read(*a,**kw):audit['memory_reads']+=1;return original_read(*a,**kw)
    def write(*a,**kw):audit['memory_writes']+=1;return original_write(*a,**kw)
    processor.memory.match_memory=read;processor.memory.add_memory=write
    H,W=rgb.shape[1:3];w=512;h=round(H*w/W/8)*8
    matrix=resize_matrix([W,H],[w,h]);uv=transform_uv(queries[:,1:],matrix).astype(np.float32)
    def tensor(t):return torch.from_numpy(cv2.resize(np.asarray(rgb[t]),(w,h))).permute(2,0,1)[None].cuda().float()/127.5-1
    tracks=[queries[:,1:].copy()];scores=[np.ones(len(queries),np.float32)]
    with torch.inference_mode():
        processor.set_first_frame(tensor(frames[0]))
        for i,t in enumerate(frames[1:],1):
            pred=processor.step(tensor(t),end=i==len(frames)-1)
            flow=pred['flow'].permute(0,3,1,2)
            xy=sample_dense(flow,uv)[0].cpu().numpy()+uv
            tracks.append(transform_uv(xy,np.linalg.inv(matrix)))
            score=sample_dense(pred['alpha'].sigmoid()[:,None],uv)[0,:,0].cpu().numpy()
            scores.append(score)
            if i%50==0:print('SPOT observations',i,'/',len(frames),flush=True)
    assert audit['memory_writes']>0 and audit['softsplat_calls']>0 and audit['flash_attention_calls']>0
    score=np.asarray(scores)
    return np.asarray(tracks),score>.8,score,dict(repo='SPOT',checkpoint=str(repository_relative_path(ck, ROOT)),checkpoint_sha256=sha(ck),internal_wh=[w,h],precision='network FP32; official memory FlashAttention BF16',visibility_threshold=.8,visibility_rule='bilinear sampled sigmoid(alpha)>0.8; threshold from upstream demo',pixel_convention='integer centers with half-pixel resize transform; bilinear exact original query, no GT snapping',temporal_access='frame causal; mem_every1,min3,max4 working frames; sensory state retained',memory_config=vars(config),attention_audit=audit)


def mftiq(rgb,frames,queries):
    repo=ROOT/'external/MFTIQ';sys.path.insert(0,str(repo/'src'))
    audit=dict(correlation_reference_calls=0,flow_calls=0,quality_calls=0,retrospective_updates=0,backend='explicit PyTorch spatial-correlation reference; native binary parity not certified')
    # The only sampler configuration used by the released UOM is a 1x1
    # channel dot-product over a shifted local patch. No operation is skipped.
    module=types.ModuleType('spatial_correlation_sampler')
    class Sampler(torch.nn.Module):
        def __init__(self,kernel_size=1,patch_size=1,stride=1,padding=0,dilation=1,dilation_patch=1):
            super().__init__()
            assert (kernel_size,stride,padding,dilation,dilation_patch)==(1,1,0,1,1)
            self.patch_size=patch_size
        def forward(self,left,right):
            audit['correlation_reference_calls']+=1
            return spatial_correlation_reference(left,right,self.patch_size)
    module.SpatialCorrelationSampler=Sampler
    sys.modules['spatial_correlation_sampler']=module
    # The official UOM checkpoint contains the frozen backbones as well.
    # Build the same architectures locally, then enforce a strict full load.
    original_hub=torch.hub.load
    def hub(repo_name,model_name,*a,**kw):
        if repo_name=='pytorch/vision' and model_name=='resnet50':
            import torchvision.models
            return torchvision.models.resnet50(weights=None)
        if repo_name=='facebookresearch/dinov2' and model_name=='dinov2_vits14_reg':
            return original_hub(str(ROOT/'external/dinov2'),model_name,source='local',pretrained=False)
        raise ValueError(f'Unexpected backbone request: {repo_name}/{model_name}')
    from MFTIQ.config import load_config
    from MFTIQ.point_tracking import convert_to_point_tracking
    old_cwd=Path.cwd();os.chdir(repo)
    cfg_path=repo/'configs/MFTIQ4_RAFT_200k_cfg.py'
    cfg=load_config(str(cfg_path))
    raft=ROOT/'checkpoints/mftiq/raft-things-sintel-kubric-splitted-occlusion-uncertainty-non-occluded-base-sintel.pth'
    quality=ROOT/'checkpoints/mftiq/UOM_bs4_200k.pth'
    cfg.flow_config.model=str(raft);cfg.uom_config.checkpoint=str(quality)
    torch.hub.load=hub
    try:tracker=cfg.tracker_class(cfg)
    finally:torch.hub.load=original_hub;os.chdir(old_cwd)
    original_flow=tracker.flower.compute_flow
    def flow(*a,**kw):audit['flow_calls']+=1;return original_flow(*a,**kw)
    tracker.flower.compute_flow=flow
    tracker.uom.uom.register_forward_hook(lambda *a:audit.update(quality_calls=audit['quality_calls']+1))
    H,W=rgb.shape[1:3];w=512;h=round(H*w/W/8)*8
    matrix=resize_matrix([W,H],[w,h]);uv=transform_uv(queries[:,1:],matrix).astype(np.float32)
    q=torch.from_numpy(uv).cuda()
    tracks=[];scores=[]
    with torch.inference_mode():
        for i,t in enumerate(frames):
            image=cv2.resize(np.asarray(rgb[t]),(w,h))[:,:,::-1].copy()
            meta=tracker.init(image,keep_on_gpu=True) if i==0 else tracker.track(image,keep_on_gpu=True)
            xy,occ=convert_to_point_tracking(meta.result,q)
            tracks.append(transform_uv(xy,np.linalg.inv(matrix)));scores.append(1-occ)
            for previous,update in getattr(meta,'updates',{}).items():
                pxy,pocc=convert_to_point_tracking(update.result,q)
                tracks[previous]=transform_uv(pxy,np.linalg.inv(matrix));scores[previous]=1-pocc
                audit['retrospective_updates']+=1
            if i%25==0:print('MFTIQ observations',i,'/',len(frames),flush=True)
    assert audit['flow_calls']>0 and audit['quality_calls']>0 and audit['correlation_reference_calls']>0
    score=np.asarray(scores)
    return np.asarray(tracks),score>.5,score,dict(repo='MFTIQ',checkpoint=str(repository_relative_path(quality, ROOT)),checkpoint_sha256=sha(quality),raft_checkpoint_sha256=sha(raft),config=str(repository_relative_path(cfg_path, ROOT)),config_sha256=sha(cfg_path),internal_wh=[w,h],precision='FP32',visibility_threshold=.5,visibility_rule='official point-sampled occlusion<0.5',pixel_convention='RGB->BGR for native API; half-pixel resize; native exact subpixel convert_to_point_tracking',temporal_access='native multi-timescale chains deltas infinity/1/2/4/8/16/32; no GT oracle kwargs',attention_audit=audit,backbone_source='full UOM strict checkpoint includes ResNet50 stages and DINOv2 ViT-S/14 registers; local constructors avoid redundant downloads',checkpoint_load='strict original RAFT+UOM; no replacement backbone weights')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model',choices=['taptrv3','spot','mftiq'],required=True)
    p.add_argument('--clip',required=True)
    p.add_argument('--schedule',choices=['native','chat_sparse'],required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--max-observations',type=int)
    p.add_argument('--perturb-last-observation',action='store_true',help='Engineering causality probe only; requires a truncated smoke')
    a=p.parse_args()
    if a.output.exists():raise ValueError('Preserve existing attempt; use a new output')
    a.output.mkdir(parents=True)
    registry=json.loads((ROOT/'reference/six_clip_registry.json').read_text());c=registry['clips'][a.clip]
    meta=json.loads((ROOT/c['prepared']/'metadata.json').read_text());qs=json.loads((ROOT/c['queries']).read_text())
    assert sha(ROOT/c['queries'])==c['query_sha256']
    assert all(q['source_sha256']==meta['source_sha256'] and q['protocol_id']==meta['protocol_id'] and q['clip_id']==a.clip for q in qs)
    query=np.asarray([[q['frame_id'],q['x'],q['y']] for q in qs],np.float32)
    assert len(set(query[:,0]))==1
    rgb=np.load(ROOT/c['prepared']/'rgb.npy',mmap_mode='r')
    pack=json.loads((ROOT/'results/chat_tracking_20261026/local_only/evaluation_manifest.json').read_text())['clips'][a.clip]
    frames=observation_frames(len(rgb),int(query[0,0]),a.schedule,pack['requested_frames'])
    if a.max_observations:frames=frames[:a.max_observations]
    backend_rgb=rgb
    backend_frames=frames
    if a.perturb_last_observation:
        if not a.max_observations:raise ValueError('Future perturbation is smoke-only, never a scored condition')
        backend_rgb=np.array(rgb[frames])
        backend_rgb[-1]=255-backend_rgb[-1]
        backend_frames=np.arange(len(frames))
    torch.set_num_threads(4);torch.manual_seed(0);np.random.seed(0);torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
    xy,visible,score,details={'taptrv3':taptr,'spot':spot,'mftiq':mftiq}[a.model](backend_rgb,backend_frames,query)
    torch.cuda.synchronize();elapsed=time.perf_counter()-start
    assert xy.shape==(len(frames),len(query),2) and visible.shape==score.shape==xy.shape[:2]
    assert np.isfinite(xy).all() and np.isfinite(score).all()
    np.savez_compressed(a.output/'predictions.npz',tracks=expand_to_source(xy,frames,len(rgb)),visible=expand_to_source(visible,frames,len(rgb),False),visibility_score=expand_to_source(score,frames,len(rgb)),queries=query,point_ids=np.asarray([q['point_id'] for q in qs]))
    repo=ROOT/'external'/details['repo']
    record=dict(model=a.model,input_metadata=meta,input_wh=[rgb.shape[2],rgb.shape[1]],query_sha256=c['query_sha256'],source_frame_mapping_sha256=sha(ROOT/c['prepared']/'frame_mapping.csv'),seed=0,schedule=a.schedule,observed_frame_ids=frames.tolist(),observations=len(frames),query_start=int(query[0,0]),smoke_only=a.max_observations is not None,perturbed_last_observation=a.perturb_last_observation,gpu=torch.cuda.get_device_name(),host=os.uname().nodename,slurm_job_id=os.environ.get('SLURM_JOB_ID'),torch=torch.__version__,wall_seconds=elapsed,peak_gpu_allocated_gib=torch.cuda.max_memory_allocated()/2**30,adapter_sha256=sha(__file__),repo_commit=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip(),timing_scope='model load+input preparation+all observed-frame inference+extraction; excludes scoring/overlays; not native optimized speed parity',scope='native system comparison; sparse schedule matches Chat observations but not batch lookahead or identical internal resolution',**details)
    (a.output/'run.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(record,indent=2),flush=True)


if __name__=='__main__':main()
