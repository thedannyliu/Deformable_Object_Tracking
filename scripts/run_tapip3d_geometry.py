"""Run TAPIP3D on cached VGGT geometry and fixed human queries; no future GT read."""
import argparse, copy, gc, hashlib, json, os, subprocess, sys, time
from pathlib import Path
import cv2, numpy as np, torch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'external/TAPIP3D'))
import models
from utils.inference_utils import _inference_with_grid
from datasets.data_ops import _filter_one_depth
from geometry_bridge import lift, project, resize_matrix, transform_uv
from query_timeline import common_query_start,ranges_after_query

def main():
    p=argparse.ArgumentParser();p.add_argument('--clip',required=True);p.add_argument('--geometry',required=True)
    p.add_argument('--queries',required=True);p.add_argument('--output',required=True)
    p.add_argument('--query-origin',choices=['human','dino_auto','dino_plus_probe','uniform_plus_probe'],default='human')
    p.add_argument('--tracking-mode',choices=['progressive','continuous'],default='progressive')
    p.add_argument('--support-grid',type=int,default=16);a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    assert not (out/'predictions.npz').exists(),'Use a new run directory'
    inp=json.loads((Path(a.clip)/'metadata.json').read_text());gm=json.loads((Path(a.geometry)/'geometry.json').read_text())
    assert gm['input_metadata']['protocol_id']==inp['protocol_id']
    qs=json.loads(Path(a.queries).read_text());W,H=inp['working_wh'];T=gm['frames'];N=len(qs)
    assert N
    assert len({q['point_id'] for q in qs})==N
    for q in qs:
        assert q['clip_id']==inp['clip_id'] and q['protocol_id']==inp['protocol_id'] and q['source_sha256']==inp['source_sha256']
        assert 0<=q['x']<W and 0<=q['y']<H
    geom=np.load(Path(a.geometry)/'geometry.npz');depth=geom['depths'];k=geom['intrinsics'];e=geom['extrinsics']
    tw,th=gm['tracker_wh']
    assert depth.shape==(T,th,tw) and tw%4==0 and th%4==0 and np.isfinite(depth).all() and (depth>0).all()
    rgb=np.load(Path(a.clip)/'rgb.npy',mmap_mode='r')[:T]
    query2d=np.array([[q['frame_id'],q['x'],q['y']] for q in qs],np.float32)
    query_start=common_query_start(query2d,T)
    resize=resize_matrix([W,H],[tw,th]);uv=transform_uv(query2d[:,1:],resize)
    # Lift original query using raw estimated depth, before optional point-cloud edge filling.
    qdepth=cv2.remap(depth[query_start],uv[:,0].astype(np.float32)[None],uv[:,1].astype(np.float32)[None],cv2.INTER_LINEAR)[0]
    world=np.stack([lift(xy,z,k[query_start],e[query_start]) for xy,z in zip(uv,qdepth)])
    reproj,_=project(world[None],k[query_start:query_start+1],e[query_start:query_start+1]);np.testing.assert_allclose(transform_uv(reproj[0],np.linalg.inv(resize)),query2d[:,1:],atol=1e-4)
    torch.manual_seed(0);torch.set_num_threads(8)
    ckpt=ROOT/'checkpoints/tapip3d_final.pth';checkpoint=torch.load(ckpt,map_location='cpu',weights_only=False)
    cfg=copy.deepcopy(checkpoint['cfg'])
    # Skip a redundant torch.hub initialization. All weights, including the CNN,
    # are immediately replaced by the complete official TAPIP3D checkpoint.
    cfg['model']['encoder']['pretrained']=False
    model=models.from_config(cfg['model'],image_size=cfg['train_dataset']['resolution'])
    model.load_state_dict(checkpoint['weight'],strict=True);del checkpoint
    model.set_eval_mode('raw');model.set_image_size((th,tw));model=model.cuda().eval()
    ranges=ranges_after_query(gm['chunks'] if a.tracking_mode=='progressive' else [[0,T]],query_start,T)
    coords=np.full((T,N,3),np.nan,np.float32);scores=np.full((T,N),np.nan,np.float32)
    active=world.copy();last_valid_frame=np.full(N,query_start,int);boundaries=[];timings=[]
    for ci,(s,end) in enumerate(ranges):
        depths=np.stack([_filter_one_depth(d,0.08,15,kk) for d,kk in zip(depth[s:end],k[s:end])])
        video=np.stack([cv2.resize(np.asarray(f),(tw,th),interpolation=cv2.INTER_LINEAR) for f in rgb[s:end]])
        v=torch.from_numpy(video).permute(0,3,1,2).float().cuda()/255
        d=torch.from_numpy(depths).float().cuda();ki=torch.from_numpy(k[s:end]).float().cuda();ex=torch.from_numpy(e[s:end]).float().cuda()
        q=torch.from_numpy(np.c_[np.zeros(N),active].astype(np.float32)).cuda()
        positive=d[d>0].reshape(-1);q25=torch.kthvalue(positive,int(.25*len(positive))).values;q75=torch.kthvalue(positive,int(.75*len(positive))).values
        roi=torch.tensor([1e-7,(q75+1.5*(q75-q25)).item()],device='cuda');del positive
        boundaries.append(dict(chunk=ci,start=s,end=end,query_world=active.tolist(),last_valid_frame=last_valid_frame.tolist(),staleness_frames=(s-last_valid_frame).tolist()))
        torch.cuda.reset_peak_memory_stats();torch.cuda.synchronize();start=time.perf_counter()
        with torch.inference_mode(),torch.autocast('cuda',dtype=torch.bfloat16):
            pred,_=_inference_with_grid(model=model,video=v[None],depths=d[None],intrinsics=ki[None],extrinsics=ex[None],query_point=q[None],num_iters=6,grid_size=a.support_grid,depth_roi=roi)
        torch.cuda.synchronize();elapsed=time.perf_counter()-start
        xyz=pred.coords[0].float().cpu().numpy();confidence=pred.visibs[0].float().sigmoid().cpu().numpy()
        coords[s:end]=xyz;scores[s:end]=confidence
        for j in range(N):
            valid=np.flatnonzero((confidence[:,j]>=.9)&np.isfinite(xyz[:,j]).all(-1))
            if len(valid):last_valid_frame[j]=s+valid[-1];active[j]=xyz[valid[-1],j]
        timings.append(dict(chunk=ci,frames=end-s,seconds=elapsed,peak_gib=torch.cuda.max_memory_allocated()/2**30))
        np.savez_compressed(out/f'chunk_{ci:03d}.npz',coords_world=xyz,visibility_score=confidence,queries_world=q.cpu().numpy(),start_frame=s)
        print(json.dumps(timings[-1]),flush=True)
        del pred,v,d,ki,ex,q;gc.collect();torch.cuda.empty_cache()
    uv_pred,z=project(coords,k,e);tracks=transform_uv(uv_pred,np.linalg.inv(resize)).astype(np.float32)
    finite=np.isfinite(coords).all(-1)&np.isfinite(tracks).all(-1)&(z>0)
    tracks[~finite]=np.nan
    visible=(scores>=.9)&finite
    np.savez_compressed(out/'predictions.npz',tracks=tracks,visible=visible,queries=query2d,point_ids=np.array([q['point_id'] for q in qs]),coords_world=coords,visibility_score=scores,camera_depth=z,query_depth=qdepth)
    meta=dict(model='VGGT + TAPIP3D',input_metadata=inp,input_wh=[W,H],frames_run=T,query_count=N,
        query_mode={'human':'fixed human common-frame queries; DINOv2 selection not part of this controlled run','dino_auto':'DINOv2 automatic common-frame queries; paper-inspired adaptation, not official TraceExtract','dino_plus_probe':'DINOv2 automatic queries plus fixed human probes; controlled support ablation','uniform_plus_probe':'64 uniform queries plus fixed human probes; matched point-budget control'}[a.query_origin],query_start_frame=query_start,frames_tracked=T-query_start,
        prequery_policy='tracker starts at common query; pre-query outputs uninitialized; VGGT geometry uses full RGB clip; original frame IDs preserved',
        tracking_mode=a.tracking_mode,visibility_threshold=.9,internal_hw=[th,tw],support_grid=a.support_grid,
        geometry_cache=str(Path(a.geometry).resolve()),geometry_protocol=gm,chunk_boundaries=boundaries,chunk_runs=timings,
        world_units='uncalibrated VGGT scale; not verified meters',depth_filter='official TAPIP3D edge filling rtol=.08 normal_tol=15; queries lifted from raw depth',
        query_sha256=hashlib.sha256(Path(a.queries).read_bytes()).hexdigest(),checkpoint_sha256=hashlib.sha256(ckpt.read_bytes()).hexdigest(),
        repo_commit=subprocess.check_output(['git','-C',str(ROOT/'external/TAPIP3D'),'rev-parse','HEAD'],text=True).strip(),
        bootstrap='encoder pretrained initialization skipped; official full checkpoint loaded strict=True',
        seed=0,precision='official-style bf16 autocast',gpu=torch.cuda.get_device_name(),torch=torch.__version__,
        slurm_job_id=os.environ.get('SLURM_JOB_ID'),accuracy_status='awaiting_independent_reference_scoring',
        scope='mu0-style reconstruction; not exact TraceExtract; no training target reparameterization',query_origin=a.query_origin)
    (out/'run.json').write_text(json.dumps(meta,indent=2));(out/'queries.json').write_text(json.dumps(qs,indent=2))
    print('TRACKING COMPLETE',str(out),flush=True)

if __name__=='__main__':main()
