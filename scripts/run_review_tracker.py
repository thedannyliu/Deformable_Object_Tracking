"""Additional official trackers, isolated processes, frozen queries and no future GT."""
import argparse,json,os,subprocess,sys,time
from pathlib import Path
import cv2,numpy as np,torch
import torch.nn.functional as F
from geometry_bridge import resize_matrix,transform_uv,project
from query_timeline import common_query_start,restore_timeline
ROOT=Path(__file__).resolve().parents[1]

def cow(rgb,q,precision=None):
    sys.path.insert(0,str(ROOT/'external/cowtracker'))
    from review_attention import install
    attention_backend=install()
    from cowtracker.models.cowtracker import CoWTracker
    from cowtracker.models.cowtracker_windowed import CoWTrackerWindowed
    from cowtracker.layers import video_transformer as vt
    vt._get_flash_attention_ops=lambda:None  # xFormers selects a device-supported exact kernel.
    original_flash_forward=vt.FlashAttention3.forward
    def compatible_flash_forward(self,x,attn_mask=None,is_causal=False):
        assert not is_causal, 'This adapter only supports the official noncausal model'
        return original_flash_forward(self,x,attn_mask)
    vt.FlashAttention3.forward=compatible_flash_forward
    attention_backend['compatibility']='accept timm is_causal=False; xFormers auto-selects supported exact kernel'
    model=CoWTrackerWindowed(window_len=16,stride=16,num_memory_frames=10)
    ck=torch.load(ROOT/'checkpoints/cowtracker/cowtracker_model.pth',map_location='cpu',weights_only=False);state=ck.get('model',ck)
    if any(k.startswith(('tracking_head.feature_extractor.','tracking_head.aggregator.','tracking_head.fnet.')) for k in state):state=CoWTracker._remap_legacy_state_dict(state)
    if not any(k.startswith('model.') for k in state):state={'model.'+k:v for k,v in state.items()}
    model.load_state_dict(state,strict=True);del ck,state
    dtype=(torch.bfloat16 if torch.cuda.get_device_capability()[0]>=8 else torch.float16) if precision is None else {'float16':torch.float16,'bfloat16':torch.bfloat16}[precision]
    model=model.cuda().to(dtype).eval();T,H,W,_=rgb.shape;w=560;h=max(112,round(H*w/W/112)*112)
    a=resize_matrix([W,H],[w,h]);uv=transform_uv(q[:,1:],a).astype(np.float32)
    video=np.stack([cv2.resize(f,(w,h)) for f in rgb])
    from review_cow_stream import stream
    with torch.inference_mode(),torch.autocast('cuda',dtype=dtype):tr,score,times,parity=stream(model,video,uv,dtype)
    return dict(tracks=transform_uv(tr,np.linalg.inv(a)),visible=score>.1,visibility_score=score),dict(core_forward_seconds=sum(times),core_update_seconds=times,internal_wh=[w,h],precision=str(dtype),attention_backend=attention_backend,window_len=16,window_stride=16,memory_frames=10,stream_parity=parity,visibility_rule='release demo vis * conf > 0.1; no calibration',query_sampling='bilinear exact subpixel; absolute dense tracks, not flow',temporal_access='official window schedule and all tokens; CPU output storage and early token release',core_timing_scope='synchronized windows including transfer, preparation and sparse extraction; excludes checkpoint load and 4-frame parity validation')

def spa(rgb,q,clip,valid_depth_support=False,safe_attention=True):
    sys.path.insert(0,str(ROOT/'external/SpaTrackerV2'))
    from models.SpaTrackV2.models.predictor import Predictor
    attention_audit=None
    if safe_attention:
        from review_spatial_attention import install
        rng_cpu=torch.random.get_rng_state();rng_cuda=torch.cuda.get_rng_state()
        with torch.random.fork_rng(devices=[torch.cuda.current_device()]):
            attention_audit=install()
        assert torch.equal(rng_cpu,torch.random.get_rng_state()) and torch.equal(rng_cuda,torch.cuda.get_rng_state())
        attention_audit['rng_preserved']=True
    from safetensors.torch import load_file
    config=json.loads((ROOT/'checkpoints/spatracker_v2/config.json').read_text())['args'];config['Track_cfg']['base_ckpt']='/nonexistent/skip_redundant_base_checkpoint.pth'
    config['Track_cfg']['s_wind']=60
    model=Predictor(args=config);state=load_file(str(ROOT/'checkpoints/spatracker_v2/model.safetensors'))
    expected=set(model.state_dict());ignored=sorted(set(state)-expected)
    allowed=('spatrack.Track3D.dense_mlp.','spatrack.Track3D.residual_embedding','spatrack.Track3D.scale_shift_tokens','spatrack.Track3D.upsample_transformer.')
    assert all(k.startswith(allowed) for k in ignored),ignored
    model.load_state_dict({k:v for k,v in state.items() if k in expected},strict=True);del state
    model.to('cuda');model.eval()
    geo=np.load(clip/'geometry.npz');T,H,W,_=rgb.shape;h,w=geo['depths'].shape[1:];a=resize_matrix([W,H],[w,h]);query=q.copy();query[:,1:]=transform_uv(q[:,1:],a)
    video=np.stack([cv2.resize(f,(w,h)) for f in rgb]);x=torch.from_numpy(video).permute(0,3,1,2).float()
    initial=np.load(clip/'initial_normalized.npy');q3=np.concatenate([query,initial[:,2,None]],-1)
    torch.cuda.synchronize();t=time.perf_counter()
    with torch.inference_mode():ret=model(x,depth=geo['depths'].copy(),unc_metric=(geo['depths']>0).astype(np.float32) if valid_depth_support else None,intrs=geo['intrinsics'].copy(),extrs=geo['extrinsics'].copy(),queries=query,queries_3d=q3.astype(np.float32),fps=1,full_point=True,iters_track=4,query_no_BA=True,fixed_cam=True,stage=1,support_frame=min(T,60)-1,replace_ratio=.2)
    torch.cuda.synchronize();secs=time.perf_counter()-t
    vals=[v.detach().float().cpu().numpy() if torch.is_tensor(v) else v for v in ret];cam,ks,pm,dc,tr3,tr2,vis,conf,_=vals
    print('OUTPUT SHAPES',[getattr(v,'shape',None) for v in vals],flush=True)
    xyz=tr3[...,:3];world=np.einsum('tij,tnj->tni',cam[:,:3,:3],xyz)+cam[:,:3,3][:,None]
    uv,_=project(world,geo['intrinsics'],geo['extrinsics']);uv=transform_uv(uv,np.linalg.inv(a));native=transform_uv(tr2[...,:2],np.linalg.inv(a))
    return dict(coords_world=world,tracks=uv,native_tracks=native,visible=np.squeeze(vis)>.5,visibility_score=np.squeeze(vis),confidence=np.squeeze(conf),pred_camera=cam,pred_intrinsics=ks),dict(core_forward_seconds=secs,attention_audit=attention_audit,internal_input_wh=[w,h],config=config,checkpoint_unused_keys=ignored,checkpoint_load='all active parameters strict; inactive release dense upsampling keys explicitly audited and excluded',geometry='same reference depth and camera as TAPIP3D, normalized by first positive-depth median',queries_3d='official API t,u,v,z from initial graph; internal median rescale retained',fixed_cam=True,query_no_BA=True,stage=1,full_point=True,valid_depth_support=valid_depth_support,temporal_access='offline windows of 60, support_frame=min(T,60)-1; no future reference trajectories',xyz_convention='camera-frame native track transformed by predicted c2w; units restored by evaluator')

def main():
    p=argparse.ArgumentParser();p.add_argument('--model',choices=['cowtracker','spatracker_v2','spatracker_v2_validdepth'],required=True);p.add_argument('--clip',type=Path,required=True);p.add_argument('--queries',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    assert not (args.output/'predictions.npz').exists()
    qs=json.loads(args.queries.read_text());meta=json.loads((args.clip/'metadata.json').read_text());rgb=np.load(args.clip/'rgb.npy',mmap_mode='r');q=np.array([[x['frame_id'],x['x'],x['y']] for x in qs],np.float32)
    for x in qs:
        for key in ['clip_id','protocol_id','source_sha256']:assert x[key]==meta[key]
    start=common_query_start(q,len(rgb));local=q.copy();local[:,0]-=start
    torch.set_num_threads(int(os.environ.get('SLURM_CPUS_PER_TASK',2)));torch.manual_seed(0);np.random.seed(0);torch.cuda.reset_peak_memory_stats();t=time.perf_counter()
    pred,detail=cow(rgb[start:],local) if args.model=='cowtracker' else spa(rgb[start:],local,args.clip,valid_depth_support=args.model.endswith('_validdepth'))
    assert pred['tracks'].shape==(len(rgb)-start,len(q),2)
    for k,v in pred.items():
        assert v.shape[0]==len(rgb)-start,(k,v.shape)
        pred[k]=restore_timeline(v,start,len(rgb),False if v.dtype==bool else np.nan)
    pred.update(queries=q,point_ids=np.array([x['point_id'] for x in qs]));np.savez_compressed(args.output/'predictions.npz',**pred)
    repo='cowtracker' if args.model=='cowtracker' else 'SpaTrackerV2'
    record=dict(input_wh=[rgb.shape[2],rgb.shape[1]],frames_run=len(rgb),model=args.model,frames_tracked=len(rgb)-start,query_start=start,input_metadata=meta,seed=0,gpu=torch.cuda.get_device_name(),host=os.uname().nodename,torch=torch.__version__,wall_seconds=time.perf_counter()-t,peak_gpu_allocated_gib=torch.cuda.max_memory_allocated()/2**30,job_id=os.environ.get('SLURM_JOB_ID'),repo_commit=subprocess.check_output(['git','-C',str(ROOT/'external'/repo),'rev-parse','HEAD'],text=True).strip(),checkpoint_manifest='docs/experiments/2026-09-17-review/model_downloads.json',timing_scope='wall includes load and extraction; core synchronized first forward includes internal processing; not online latency',**detail)
    (args.output/'run.json').write_text(json.dumps(record,indent=2));print(json.dumps(record,indent=2),flush=True)
if __name__=='__main__':main()
