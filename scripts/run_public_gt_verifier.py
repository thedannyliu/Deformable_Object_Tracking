"""Released Track-On-R verifier on frozen custom teachers, without future GT."""
import argparse, os, subprocess, sys, time
from pathlib import Path
from types import SimpleNamespace
import numpy as np, torch, yaml
from event_diagnostics import ROOT, read_json, write_json, sha
from query_timeline import common_query_start, restore_timeline
from relocalization_backends import install_mmcv_reference


def load_verifier(repo, checkpoint):
    sys.path.insert(0,str(repo)); backend=install_mmcv_reference()
    from verifier.verifier import Verifier
    cfg_path=repo/'config/train_verifier.yaml'; cfg=yaml.safe_load(cfg_path.read_text())
    # Complete verifier checkpoint includes all CNN tensors. Use pinned local model
    # only for construction, then require a strict load of EVERY final tensor.
    original=torch.hub.load; count=[0]
    def local_hub(repository, name, *args, **kwargs):
        if repository!='facebookresearch/co-tracker' or name!='cotracker3_offline':
            raise RuntimeError('Unexpected upstream hub dependency')
        count[0]+=1
        return original(str(ROOT/'external/co-tracker'),name,source='local',pretrained=False)
    torch.hub.load=local_hub
    try: model=Verifier(SimpleNamespace(**cfg))
    finally:torch.hub.load=original
    raw=torch.load(checkpoint,map_location='cpu',weights_only=True)
    for key in ['state_dict','model','model_state','ema_state_dict']:
        if key in raw and isinstance(raw[key],dict):raw=raw[key];break
    state={k.removeprefix('module.'):v for k,v in raw.items()}
    assert count[0]==1 and any(k.startswith('cnn_encoder.') for k in state)
    model.load_state_dict(state,strict=True)
    for key,value in model.state_dict().items():
        if not torch.equal(value.cpu(),state[key].cpu()):raise RuntimeError('Checkpoint tensor mismatch: '+key)
    return model.eval(),cfg,backend,dict(strict_all_keys=True,cnn_checkpoint_keys=sum(k.startswith('cnn_encoder.') for k in state),all_final_tensors_equal_checkpoint=True,construction='pinned local CoTracker3 architecture; no pretrained download needed because complete verifier checkpoint replaces all tensors',config_sha256=sha(cfg_path))


def run(a):
    if a.output.exists():raise ValueError('Preserve previous attempt')
    a.output.mkdir(parents=True);meta=read_json(a.clip/'metadata.json');qs=read_json(a.clip/'queries.json')
    rgb=np.load(a.clip/'rgb.npy',mmap_mode='r');q=np.array([[r['frame_id'],r['x'],r['y']] for r in qs],np.float32)
    start=common_query_start(q,len(rgb));ids=np.array([r['point_id'] for r in qs]);tracks=[];visible=[];hashes={};cost=0.
    specs=read_json(a.candidates)
    for candidate in specs['candidates']:
        folder=ROOT/candidate['output'];p=folder/'predictions.npz';z=np.load(p)
        assert list(z['point_ids'])==list(ids)
        np.testing.assert_allclose(q,z['queries'],atol=1e-5,rtol=0)
        assert z['tracks'].shape==(len(rgb),len(ids),2) and np.isfinite(z['tracks'][start:]).all()
        tracks.append(z['tracks'][start:]);visible.append(z['visible'][start:]);hashes[candidate['model']]=sha(p)
        cost+=candidate.get('process_end_to_end_seconds') or 0.
    assert len(tracks)==4
    torch.set_num_threads(4);torch.manual_seed(0);np.random.seed(0);torch.cuda.reset_peak_memory_stats();tic=time.perf_counter()
    checkpoint=ROOT/'checkpoints/verifier.pt';repo=ROOT/'external/track_on_r'
    model,cfg,backend,loading=load_verifier(repo,checkpoint);model=model.cuda()
    from verifier.utils import get_ensemble
    video=torch.from_numpy(np.array(rgb[start:])).permute(0,3,1,2)[None].float().cuda()
    tp=torch.from_numpy(np.stack(tracks,axis=2))[None].cuda();vp=torch.from_numpy(np.stack(visible,axis=2))[None].cuda()
    shifted=q.copy();shifted[:,0]-=start;queries=torch.from_numpy(shifted)[None].cuda()
    torch.cuda.synchronize();forward=time.perf_counter()
    with torch.inference_mode():
        ranks=model.efficient_forward(video,tp,queries,max_frames_per_pass=a.cnn_chunk)
        xy=get_ensemble(tp,ranks,max=True);vi=vp.float().mean(-1)>.5
    torch.cuda.synchronize();core=time.perf_counter()-forward
    assert backend['calls']>0 and torch.isfinite(ranks).all()
    xy=xy[0].cpu().numpy();vi=vi[0].cpu().numpy();assert xy.shape==(len(rgb)-start,len(q),2)
    np.savez_compressed(a.output/'predictions.npz',tracks=restore_timeline(xy,start,len(rgb)),visible=restore_timeline(vi,start,len(rgb),False),visibility_score=restore_timeline(vp[0].float().mean(-1).cpu().numpy(),start,len(rgb)),queries=q,point_ids=ids,selected_candidate=restore_timeline(ranks[0].argmax(-1).cpu().numpy(),start,len(rgb),-1))
    write_json(a.output/'run.json',dict(model='verifier_custom4',query_sha256=sha(a.clip/'queries.json'),source_sha256=meta['source_sha256'],metadata_sha256=sha(a.clip/'metadata.json'),checkpoint_sha256=sha(checkpoint),repo_commit=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip(),cnn_construction_repo_commit=subprocess.check_output(['git','-C',str(ROOT/'external/co-tracker'),'rev-parse','HEAD'],text=True).strip(),adapter_sha256=sha(__file__),checkpoint_loading=loading,config_sha256=loading['config_sha256'],architecture_parameters={k:cfg[k] for k in ['T','verifier_input_size','verifier_embedding_dim','verifier_num_layers','local_encoder_num_layers','query_critic']},attention_backend=backend,gpu=torch.cuda.get_device_name(),torch=torch.__version__,precision='FP32; no autocast or quantization',seed=0,job_id=os.environ.get('SLURM_JOB_ID'),cnn_chunk=a.cnn_chunk,temporal_access='full supplied sequence, bidirectional temporal attention; offline verifier even when some teachers are causal',candidate_scope='custom four-teacher subset, not official six-teacher benchmark',candidate_hashes=hashes,candidate_manifest_sha256=sha(a.candidates),cached_teacher_process_seconds_sum=cost,verifier_forward_seconds=core,wall_seconds=time.perf_counter()-tic,peak_gpu_gib=torch.cuda.max_memory_allocated()/2**30,frames_run=len(rgb)-start,query_start=start,visibility='official >0.5 majority across all teachers; independent from selected position candidate',scope='released CNN verifier, complete strict checkpoint load, native full-sequence ranking; inference reads RGB/query/cached predictions only, never GT after query'))
    print('VERIFIER COMPLETE',len(rgb)-start,core,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ['clip','candidates','output']:p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--cnn-chunk',type=int,default=16);run(p.parse_args())
