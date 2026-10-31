"""Official DINOv3 Track-On2/R adapter. Requires licensed backbone; no substitution."""
import argparse,os,subprocess,sys,time
from pathlib import Path
import numpy as np,torch,yaml
from types import SimpleNamespace
from tracking_benchmark.core.event_diagnostics import ROOT,read_json,write_json,sha
from tracking_benchmark.core.query_timeline import common_query_start,restore_timeline
from tracking_benchmark.adapters.relocalization_backends import install_mmcv_reference


def run(a):
    if a.output.exists():raise ValueError('Preserve previous attempt')
    a.output.mkdir(parents=True);meta=read_json(a.clip/'metadata.json');qs=read_json(a.queries);rgb=np.load(a.clip/'rgb.npy',mmap_mode='r');q=np.array([[r['frame_id'],r['x'],r['y']] for r in qs],np.float32);start=common_query_start(q,len(rgb))
    for r in qs:assert r['source_sha256']==meta['source_sha256'] and r['protocol_id']==meta['protocol_id'] and r['clip_id']==meta['clip_id']
    repo=ROOT/'external/track_on_r';sys.path.insert(0,str(repo));backend=install_mmcv_reference()
    from model.trackon_predictor import Predictor
    from transformers import AutoModel
    access=read_json(ROOT/'results/public_gt_20261013/dinov3_access_ready.json')
    assert access['model']=='facebook/dinov3-vits16plus-pretrain-lvd1689m'
    original=AutoModel.from_pretrained
    def pinned(name,*args,**kwargs):
        if name!=access['model']:raise ValueError('Unexpected backbone; no substitution')
        kwargs.update(local_files_only=True)
        return original(str(Path(access['config']).parent),*args,**kwargs)
    AutoModel.from_pretrained=pinned
    config=repo/'config/test.yaml';cfg=yaml.safe_load(config.read_text());ck=ROOT/'checkpoints'/('track_on_r.pt' if a.model=='trackonr' else 'trackon2_dinov3_checkpoint.pt')
    torch.set_num_threads(4);torch.manual_seed(0);np.random.seed(0);torch.cuda.reset_peak_memory_stats();tic=time.perf_counter()
    try:model=Predictor(SimpleNamespace(**cfg),checkpoint_path=str(ck),support_grid_size=0).cuda().eval()
    finally:AutoModel.from_pretrained=original
    torch.cuda.synchronize();load_seconds=time.perf_counter()-tic
    model.reset();tr=[];vi=[];forward_start=time.perf_counter()
    for t in range(start,len(rgb)):
        frame=torch.from_numpy(np.array(rgb[t])).permute(2,0,1)[None].float().cuda()
        with torch.inference_mode():xy,v=model.forward_frame(frame,torch.from_numpy(q[:,1:]).cuda() if t==start else None)
        tr.append(xy.cpu().numpy());vi.append(v.cpu().numpy())
    assert backend['calls']>0;tr=np.array(tr,np.float32);vi=np.array(vi,bool);assert tr.shape==(len(rgb)-start,len(q),2) and np.isfinite(tr).all();torch.cuda.synchronize()
    forward_seconds=time.perf_counter()-forward_start
    np.savez_compressed(a.output/'predictions.npz',tracks=restore_timeline(tr,start,len(rgb)),visible=restore_timeline(vi,start,len(rgb),False),visibility_score=restore_timeline(vi.astype(np.float32),start,len(rgb)),queries=q,point_ids=np.array([r['point_id'] for r in qs]))
    write_json(a.output/'run.json',dict(model=a.model,source_sha256=meta['source_sha256'],query_sha256=sha(a.queries),metadata_sha256=sha(a.clip/'metadata.json'),checkpoint_sha256=sha(ck),repo_commit=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip(),adapter_sha256=sha(__file__),gpu=torch.cuda.get_device_name(),torch=torch.__version__,job_id=os.environ.get('SLURM_JOB_ID'),seed=0,frames_run=len(rgb)-start,query_start=start,wall_seconds=time.perf_counter()-tic,model_load_seconds=load_seconds,forward_seconds=forward_seconds,timing_scope='synchronized model load separately from full frame loop including CPU/GPU transfer',peak_gpu_gib=torch.cuda.max_memory_allocated()/2**30,config=cfg,config_sha256=sha(config),attention_backend=backend,backbone=access,temporal_access='strict frame causal memory72',visibility_score_kind='official predictor binary; not confidence',scope='official model with PyTorch reference deformable attention; no GT after initial query'))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model',choices=['trackonr','trackon2_dinov3'],required=True)
    for name in ['clip','queries','output']:p.add_argument('--'+name,type=Path,required=True)
    run(p.parse_args())
