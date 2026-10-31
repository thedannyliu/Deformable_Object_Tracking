"""Official RGB tracking models with identical frozen human query manifests.

Inference reads RGB and initial queries only. Reference CSV is used by a separate scorer.
"""
import argparse,hashlib,json,os,subprocess,sys,time
from pathlib import Path
import cv2,numpy as np,torch
import torch.nn.functional as F
ROOT=Path(__file__).resolve().parents[2]
from tracking_benchmark.core.geometry_bridge import resize_matrix,transform_uv
from tracking_benchmark.core.query_timeline import common_query_start,restore_timeline

def cotracker(rgb,q,checkpoint):
    sys.path.insert(0,str(ROOT/'external/co-tracker'))
    from cotracker.predictor import CoTrackerOnlinePredictor
    model=CoTrackerOnlinePredictor(checkpoint=str(checkpoint)).cuda().eval();N=len(q);latest={}
    def capture(module,args,out):latest['score']=(out[1][0,:,:N]*out[2][0,:,:N]).detach().cpu().numpy()
    hook=model.model.register_forward_hook(capture)
    def tensor(s,e):return torch.from_numpy(np.array(rgb[s:e])).permute(0,3,1,2)[None].float().cuda()
    update_seconds=[]
    with torch.inference_mode():
        model(tensor(0,1),is_first_step=True,queries=torch.from_numpy(q)[None].cuda(),add_support_grid=True)
        for s in range(0,len(rgb),model.step):
            torch.cuda.synchronize();update_start=time.perf_counter()
            end=min(s+2*model.step,len(rgb));tracks,visible=model(tensor(s,end),add_support_grid=True)
            torch.cuda.synchronize();update_seconds.append(time.perf_counter()-update_start)
            if s%160==0:print('CoTracker frames processed',end,flush=True)
            if end==len(rgb):break
    hook.remove()
    assert tracks.shape[1]==len(rgb),'Online tail mapping mismatch'
    return tracks[0].cpu().numpy(),visible[0].cpu().numpy(),latest['score'],dict(internal_hw=list(model.interp_shape),visibility_threshold=.6,visibility_rule='official visibility * confidence > 0.6',tracking_mode='online_window16_step8',support_grid=6,precision='FP32',temporal_protocol='official online state retained across overlapping windows; end repetition padding only; cumulative final predictions',core_forward_seconds=sum(update_seconds),core_update_seconds=update_seconds,core_timing_scope='synchronized online updates, includes tensor transfers and hooks; excludes model/query initialization; first update included'),{}

def bootstapir(rgb,q,checkpoint):
    sys.path.insert(0,str(ROOT/'external/tapnet'))
    from tapnet.torch.tapir_model import TAPIR
    model=TAPIR(pyramid_level=1);model.load_state_dict(torch.load(checkpoint,map_location='cpu',weights_only=True),strict=True);model=model.cuda().eval()
    T,H,W,_=rgb.shape;h,w=256,256
    video=np.stack([cv2.resize(np.asarray(f),(w,h),interpolation=cv2.INTER_LINEAR) for f in rgb])
    # TAP uses raster coordinates with pixel centers at .5; translate our
    # integer-center convention before official grid-size ratio scaling.
    query=q[:,[0,2,1]].copy();query[:,1:]=(query[:,1:]+.5)*[h/H,w/W]
    with torch.inference_mode():out=model(torch.from_numpy(video)[None].float().cuda()/255*2-1,torch.from_numpy(query)[None].cuda(),is_training=False,query_chunk_size=len(q))
    tracks=out['tracks'][0].permute(1,0,2).cpu().numpy()*[W/w,H/h]-.5
    occ=out['occlusion'][0].T;dist=out['expected_dist'][0].T
    score=((1-occ.sigmoid())*(1-dist.sigmoid())).cpu().numpy()
    return tracks,score>.5,score,dict(internal_hw=[h,w],visibility_threshold=.5,visibility_rule='official (1-sigmoid(occlusion)) * (1-sigmoid(expected_dist)) > 0.5',tracking_mode='offline_full_sequence',precision='FP32',support_grid=None,temporal_protocol='all frames jointly, feature extraction batches of 10 do not reset trajectories',pixel_convention='integer pixel centers -> TAP raster centers +0.5; inverse -0.5; same physical subpixel query'),dict(occlusion_logits=occ.cpu().numpy(),expected_distance_logits=dist.cpu().numpy())

def alltracker(rgb,q,checkpoint):
    sys.path.insert(0,str(ROOT/'external/alltracker'))
    from nets.alltracker import Net
    model=Net(16);state=torch.load(checkpoint,map_location='cpu',weights_only=False);model.load_state_dict(state['model'],strict=True);model=model.cuda().eval();del state
    T,H,W,_=rgb.shape;w=512;h=round(H*w/W/8)*8
    a=resize_matrix([W,H],[w,h]);uv=transform_uv(q[:,1:],a).astype(np.float32)
    video=np.stack([cv2.resize(np.asarray(f),(w,h),interpolation=cv2.INTER_LINEAR) for f in rgb])
    tensor=torch.from_numpy(video).permute(0,3,1,2)[None].float().cuda()
    torch.cuda.synchronize();forward_start=time.perf_counter()
    with torch.inference_mode():flows,visconf,_,_=model.forward_sliding(tensor,iters=4,sw=None,is_training=False)
    torch.cuda.synchronize();forward_seconds=time.perf_counter()-forward_start
    assert flows.shape==(1,T,2,h,w) and visconf.shape==flows.shape
    # Dense correspondence is sampled at the exact frozen floating-point query;
    # never select a nearby point based on its prediction or GT trajectory.
    grid=torch.from_numpy(uv/[w-1,h-1]*2-1).float()[None,:,None,:]
    samples=[];scores=[];vc=[]
    for s in range(0,T,16):
        g=grid.expand(min(16,T-s),-1,-1,-1)
        flow=F.grid_sample(flows[0,s:s+16].cpu(),g,align_corners=True).squeeze(-1).permute(0,2,1).numpy()
        conf=F.grid_sample(visconf[0,s:s+16].cpu(),g,align_corners=True).squeeze(-1).permute(0,2,1).numpy()
        samples.append(transform_uv(flow+uv,np.linalg.inv(a)));scores.append(conf[...,0]*conf[...,1]);vc.append(conf)
    score=np.concatenate(scores)
    return np.concatenate(samples),score>=.6,score,dict(internal_hw=[h,w],visibility_threshold=.6,visibility_rule='official evaluation visibility * confidence >= 0.6',tracking_mode='dense_sliding_window16_step8',precision='FP32',support_grid='dense all pixels',temporal_protocol='official forward_sliding; fixed frame-zero anchor; no external trajectory resets',dense_query_sampling='bilinear at exact subpixel input query; differs from official benchmark integer rounding',core_forward_seconds=forward_seconds,core_timing_scope='synchronized forward_sliding, first call included; excludes model load, input preparation and sparse extraction'),dict(visibility_and_confidence=np.concatenate(vc))

def main():
    p=argparse.ArgumentParser();p.add_argument('--model',choices=['cotracker3_online','bootstapir','alltracker'],required=True)
    p.add_argument('--clip',required=True);p.add_argument('--queries',required=True);p.add_argument('--output',required=True);p.add_argument('--max-frames',type=int)
    a=p.parse_args();out=Path(a.output);out.mkdir(parents=True,exist_ok=True);assert not (out/'predictions.npz').exists()
    inp=json.loads((Path(a.clip)/'metadata.json').read_text());qs=json.loads(Path(a.queries).read_text());rgb=np.load(Path(a.clip)/'rgb.npy',mmap_mode='r');rgb=rgb[:a.max_frames] if a.max_frames else rgb
    assert len(qs)>0 and len({q['point_id'] for q in qs})==len(qs)
    for q in qs:
        assert q['clip_id']==inp['clip_id'] and q['protocol_id']==inp['protocol_id'] and q['source_sha256']==inp['source_sha256']
        assert 0<=q['x']<rgb.shape[2] and 0<=q['y']<rgb.shape[1]
    queries=np.array([[q['frame_id'],q['x'],q['y']] for q in qs],np.float32)
    query_start=common_query_start(queries,len(rgb));local_queries=queries.copy();local_queries[:,0]-=query_start
    spec={'cotracker3_online':(cotracker,'scaled_online.pth','co-tracker','CoTracker3 scaled online'),'bootstapir':(bootstapir,'bootstapir_checkpoint_v2.pt','tapnet','BootsTAPIR'),'alltracker':(alltracker,'alltracker.pth','alltracker','AllTracker')}
    fn,ck,repo,label=spec[a.model];checkpoint=ROOT/'checkpoints'/ck
    torch.set_num_threads(int(os.environ.get('SLURM_CPUS_PER_TASK',8)));torch.manual_seed(0);np.random.seed(0);torch.cuda.reset_peak_memory_stats();torch.cuda.synchronize();start=time.perf_counter()
    tracks,visible,score,details,extra=fn(rgb[query_start:],local_queries,checkpoint)
    torch.cuda.synchronize();elapsed=time.perf_counter()-start
    assert tracks.shape==(len(rgb)-query_start,len(qs),2) and visible.shape==score.shape==tracks.shape[:2]
    assert np.isfinite(score).all() and ((score>=0)&(score<=1)).all()
    tracks=restore_timeline(tracks,query_start,len(rgb));visible=restore_timeline(visible,query_start,len(rgb),False)
    score=restore_timeline(score,query_start,len(rgb))
    extra={k:restore_timeline(v,query_start,len(rgb)) for k,v in extra.items()}
    np.savez_compressed(out/'predictions.npz',tracks=tracks.astype(np.float32),visible=visible,visibility_score=score,queries=queries,point_ids=np.array([q['point_id'] for q in qs]),**extra)
    meta=dict(model=label,input_metadata=inp,input_wh=[rgb.shape[2],rgb.shape[1]],frames_run=len(rgb),query_count=len(qs),query_mode='fixed supplied common-frame queries; provenance in input_metadata; no future reference read during inference',query_start_frame=query_start,frames_tracked=len(rgb)-query_start,prequery_policy='tracker starts at common query; pre-query outputs are uninitialized NaN and excluded from scoring; original frame IDs preserved',**details,
              checkpoint_sha256=hashlib.sha256(checkpoint.read_bytes()).hexdigest(),query_sha256=hashlib.sha256(Path(a.queries).read_bytes()).hexdigest(),repo_commit=subprocess.check_output(['git','-C',str(ROOT/'external'/repo),'rev-parse','HEAD'],text=True).strip(),
              seed=0,gpu=torch.cuda.get_device_name(),torch=torch.__version__,slurm_job_id=os.environ.get('SLURM_JOB_ID'),wall_seconds=elapsed,timing_scope='model loading + input preparation + all inference + sparse output extraction; excludes overlays',peak_gpu_allocated_gib=torch.cuda.max_memory_allocated()/2**30,
              scope='same-RGB same-query system comparison; differing native resolution/checkpoint/training and temporal access are recorded; not an architecture-controlled experiment',accuracy_status='awaiting_reference_scoring')
    (out/'run.json').write_text(json.dumps(meta,indent=2));(out/'queries.json').write_text(json.dumps(qs,indent=2));print(json.dumps(meta,indent=2),flush=True)
if __name__=='__main__':main()
