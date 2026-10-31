"""Official stronger RGB baselines; original queries only, no reference labels."""
import argparse,os,sys,time,subprocess
from pathlib import Path
import cv2,numpy as np,torch
from tracking_benchmark.core.event_diagnostics import ROOT,read_json,write_json,sha
from tracking_benchmark.core.query_timeline import common_query_start,restore_timeline


def run(args):
    output=args.output
    if output.exists():raise ValueError('Preserve prior run')
    output.mkdir(parents=True)
    queries=read_json(args.queries);meta=read_json(args.clip/'metadata.json');rgb=np.load(args.clip/'rgb.npy',mmap_mode='r')
    if args.max_frames:rgb=rgb[:args.max_frames]
    q=np.array([[v['frame_id'],v['x'],v['y']] for v in queries],np.float32);start=common_query_start(q,len(rgb))
    for v in queries:
        assert v['source_sha256']==meta['source_sha256'] and v['clip_id']==meta['clip_id'] and v['protocol_id']==meta['protocol_id']
    torch.set_num_threads(4);torch.manual_seed(0);np.random.seed(0);torch.cuda.reset_peak_memory_stats();tic=time.perf_counter()
    tracks=[];vis=[];scores=[];extra={}
    if args.model=='tapnextpp':
        repo=ROOT/'external/tapnet';sys.path.insert(0,str(repo))
        from tapnet.tapnextpp.votsp2026.model import TAPNextPP
        ck=ROOT/'checkpoints/tapnextpp_ckpt.pt';model=TAPNextPP.from_checkpoint(ck,device='cuda')
        captured={}
        def hook(m,a,o):captured['score']=o[2][0,0,:,0].float().sigmoid().cpu().numpy()
        handle=model._model.register_forward_hook(hook);state=None
        for t in range(start,len(rgb)):
            xy,v,state=model.track_frame(np.asarray(rgb[t])[...,::-1],query_points_xy=q[:,1:] if t==start else None,state=state)
            tracks.append(xy);vis.append(v);scores.append(captured['score'])
            if (t-start)%50==0:print(args.model,t,len(rgb),flush=True)
        handle.remove();extra=dict(internal_hw=[256,256],precision='FP16 autocast, FP32 stored weights',visibility_threshold=.5,temporal_access='strict per-frame causal recurrence',pixel_convention='official wrapper display/model scale ratios, no extra offset',support_grid=None)
    elif args.model=='trackon2':
        repo=ROOT/'external/track_on2';sys.path.insert(0,str(repo))
        from tracking_benchmark.adapters.relocalization_backends import install_mmcv_reference
        backend=install_mmcv_reference()
        from model.trackon_predictor import Predictor
        import yaml
        from types import SimpleNamespace
        config=repo/'config/test_dinov2.yaml';cfg=yaml.safe_load(config.read_text());ck=ROOT/'checkpoints/trackon2_dinov2_checkpoint.pt'
        model=Predictor(SimpleNamespace(**cfg),checkpoint_path=str(ck),support_grid_size=0).cuda().eval();model.reset()
        # frame API does not insert support grid: same human queries as original baselines.
        for t in range(start,len(rgb)):
            frame=torch.from_numpy(np.array(rgb[t])).permute(2,0,1)[None].float().cuda()
            with torch.inference_mode():xy,v=model.forward_frame(frame,torch.from_numpy(q[:,1:]).cuda() if t==start else None)
            tracks.append(xy.cpu().numpy());vis.append(v.cpu().numpy());scores.append(v.float().cpu().numpy())
            if (t-start)%50==0:print(args.model,t,len(rgb),flush=True)
        assert backend['calls']>0
        extra=dict(config=cfg,config_sha256=sha(config),attention_backend=backend,precision='FP32',internal_hw=cfg['input_size'],visibility_threshold=cfg['delta_v'],visibility_score_kind='binary from official predictor; not raw confidence',temporal_access='strict per-frame causal memory M_i72',support_grid=0,pixel_convention='official predictor resize and coordinate transforms')
    torch.cuda.synchronize();wall=time.perf_counter()-tic
    tr=np.asarray(tracks,np.float32);vi=np.asarray(vis,bool);sc=np.asarray(scores,np.float32)
    assert tr.shape==(len(rgb)-start,len(q),2) and np.isfinite(tr).all() and np.isfinite(sc).all()
    np.savez_compressed(output/'predictions.npz',tracks=restore_timeline(tr,start,len(rgb)),visible=restore_timeline(vi,start,len(rgb),False),visibility_score=restore_timeline(sc,start,len(rgb)),queries=q,point_ids=np.array([v['point_id'] for v in queries]))
    record=dict(model=args.model,source_sha256=meta['source_sha256'],query_sha256=sha(args.queries),metadata_sha256=sha(args.clip/'metadata.json'),checkpoint_sha256=sha(ck),repo_commit=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip(),adapter_sha256=sha(__file__),gpu=torch.cuda.get_device_name(),torch=torch.__version__,job_id=os.environ.get('SLURM_JOB_ID'),seed=0,frames_run=len(rgb),query_start=start,wall_seconds=wall,peak_gpu_gib=torch.cuda.max_memory_allocated()/2**30,scope='Released baseline with official inference; separate native settings, no GT beyond original initialization',**extra)
    write_json(output/'run.json',record);print('DONE',args.model,wall,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--model',choices=['tapnextpp','trackon2'],required=True);p.add_argument('--clip',type=Path,required=True);p.add_argument('--queries',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--max-frames',type=int);run(p.parse_args())
