"""Registered observation-ratio and WM-to-tracker controls, separate from primary claims."""
from collections import Counter
from pathlib import Path
import gc,sys,time,hashlib
import numpy as np
import torch
from .core import ROOT,read_json,write_json,sha256,code_version,specification_hash
from .iws import IWSAdapter,model_identity
from .probes import FrozenProbe
from .physical_metrics import recovery_after_unmask


def _recovery_fields(error,finite,visible,known,length,threshold):
    result=recovery_after_unmask(error,finite,visible,known,length,threshold)
    eligible=result['eligible']
    return dict(recovery_eligible_point_fraction=float(eligible.mean()),
                sustained_accurate_fraction=float(result['recovered'][eligible].mean()) if eligible.any() else None,
                restricted_delay10_frames=float(result['restricted_delay_frames'][eligible].mean()) if eligible.any() else None)


def online_prediction(adapter,rgb,controls,length,ratio):
    bank=torch.stack([adapter.encode(image)[0] for image in rgb[23:32]])[None];latents=[];images=[]
    width=round(112*ratio)
    for frame in range(32,96):
        z=adapter.step(bank,controls[frame-9:frame+1],0,frame)
        latents.append(z[0,0].cpu().numpy())
        images.append(np.clip(adapter.decode(z[:,0],0,frame)*255,0,255).astype(np.uint8))
        observation=rgb[frame].copy()
        if 32<=frame<32+length:observation[8:120,8:8+width]=127
        written=adapter.encode(observation)[:,None]
        bank=torch.cat([bank,written],dim=1)[:,-9:]
    return np.asarray(latents),np.asarray(images)


def ratio_experiment(config_path,output,kind):
    config=read_json(config_path);setting=config['cohorts'][kind];manifest=read_json(ROOT/setting['dataset_manifest'])
    sources=[s for s in manifest['sources'] if s['kind']==kind and s['split']=='test'][:20]
    assert len(sources)==20
    probe=FrozenProbe(ROOT/setting['probe_file']);output=Path(output)/kind;output.mkdir(parents=True,exist_ok=True);rows=[]
    version=code_version();probe_hash=sha256(ROOT/setting['probe_file'])
    for condition in ['clean','occlusion']:
        checkpoint=ROOT/setting['training_manifest'].rsplit('/',1)[0]/kind/f'seed0/{condition}/attempt01/final.ckpt'
        adapter=IWSAdapter(f'sim_{kind}_{condition}',checkpoint=checkpoint)
        for source in sources:
            source_root=Path(source['output']);source_hash=sha256(source_root/'episode.npz')
            assert source_hash==read_json(source_root/'metadata.json')['episode_sha256']
            with np.load(Path(source['output'])/'episode.npz') as data:
                rgb=data['rgb_clean'][:96].copy();robot=data['robot_actions'][:96].copy()
            for ratio,length in [(0.,0)]+[(r,l) for r in [.25,.5,.75,1.] for l in [5,10,20,40]]:
                target=output/condition/source['regime']/f'seed{source["seed"]}'/f'ratio{ratio}_L{length}'
                signature=specification_hash(dict(source_sha256=source_hash,model=model_identity(adapter.metadata),probe_sha256=probe_hash,
                            code=version,config_sha256=sha256(config_path),ratio=ratio,length=length))
                if (target/'completion.json').exists():
                    record=read_json(target/'completion.json');assert all(sha256(target/n)==h for n,h in record['artifacts'].items())
                    assert record.get('inputs_signature')==signature,'Changed ratio inputs; use a new attempt root'
                    rows.append(read_json(target/'run.json')['score']);continue
                target.mkdir(parents=True,exist_ok=False)
                controls=np.concatenate([robot,np.zeros((96,1))],axis=1).astype(np.float32);controls[32:32+length,-1]=1
                counts=dict(adapter.counts);z,images=online_prediction(adapter,rgb,controls,length,ratio)
                np.savez_compressed(target/'predictions.npz',latents=z,rgb=images,source_frame_ids=np.arange(32,96))
                prediction=probe.image(z)[:,:24].reshape(64,8,3)
                with np.load(Path(source['output'])/'episode.npz') as data:
                    gt=data['material_positions_3d'][32:96];masks=data['object_mask'][32:96];uv=data['projected_points_2d'][32:96]
                    visible=data['point_visible_clean'][32:96];known=data['visibility_known'][32:96]
                width=round(112*ratio);active=np.arange(64)<length
                coverage=np.zeros_like(masks);coverage[active,8:120,8:8+width]=True
                visible_pixels=(masks&coverage).sum((1,2));object_pixels=masks.sum((1,2))
                fractions=np.divide(visible_pixels,object_pixels,out=np.zeros(64),where=object_pixels>0)
                error=np.linalg.norm(prediction-gt,axis=-1)/probe.scale;finite=np.isfinite(prediction).all(-1)
                error=np.where(finite,np.minimum(error,1),1.)
                row=dict(kind=kind,condition=condition,physical_seed=source['seed'],regime=source['regime'],source_id=f'{kind}/{source["regime"]}/{source["seed"]}',
                         training_seed=0,sampling_seed=0,workspace_fraction=ratio,length=length,epe_all=float(error.mean()),
                         epe_masked=float(error[active].mean()) if length else None,
                         first_unmasked5_epe=float(error[length:length+5].mean()),coverage=float(finite.mean()),
                         first_unmasked15_epe=float(error[length:length+15].mean()),
                         unmask_event=bool(length),
                         **_recovery_fields(error,finite,visible,known,length,.05),
                         actual_object_pixel_occlusion=float(fractions[active].mean()) if length else 0.)
                rows.append(row);write_json(target/'run.json',dict(score=row,source=source,model=adapter.metadata,code=code_version(),
                     operation_counts={k:adapter.counts[k]-counts.get(k,0) for k in adapter.counts},
                     protocol='Predict current frame first, then inject current observation; fixed exogenous left workspace strip, no future GT placement',
                     interpretation='P1 observation-clamping stress; nominal workspace area is not actual object coverage. Partial masks differ from full-mask training; no native-forecast memory claim'))
                write_json(target/'completion.json',dict(status='completed',inputs_signature=signature,artifacts={n:sha256(target/n) for n in ['predictions.npz','run.json']}))
            print('RATIO',kind,condition,source['seed'],flush=True)
        del adapter;gc.collect();torch.cuda.empty_cache()
    write_json(output/'report.json',dict(status='completed',kind=kind,independent_sources=20,training_seeds=1,cases=680,rows=rows,code=code_version()))


def tracker_pipeline(config_path,output,kind):
    torch.set_num_threads(4)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    sys.path.insert(0,str(ROOT/'scripts'))
    from run_rgb_tracker import cotracker,bootstapir
    config=read_json(config_path);setting=config['cohorts'][kind];root=ROOT/config['output']
    sources=[s for s in read_json(ROOT/setting['dataset_manifest'])['sources'] if s['kind']==kind and s['split']=='test'][:20]
    output=Path(output)/kind;output.mkdir(parents=True,exist_ok=True);rows=[]
    version=code_version();adapter_hash=sha256(ROOT/'scripts/run_rgb_tracker.py')
    for source in sources:
        source_root=Path(source['output']);source_hash=sha256(source_root/'episode.npz')
        assert source_hash==read_json(source_root/'metadata.json')['episode_sha256']
        with np.load(Path(source['output'])/'episode.npz') as data:
            prefix=data['rgb_clean'][31:32].copy();actual=data['rgb_clean'][31:96].copy()
            uv=data['projected_points_2d'][31:96].copy();visible=data['point_visible_clean'][31:96].copy();known=data['visibility_known'][31:96].copy()
        chosen=np.flatnonzero(visible[0]&known[0]);assert len(chosen)>0,'No valid initial query; do not select another source'
        queries=np.concatenate([np.zeros((len(chosen),1)),uv[0,chosen]],axis=1).astype(np.float32)
        videos={'actual_RGB_future_control':actual,'output_mask18_actual_RGB':actual.copy()}
        videos['output_mask18_actual_RGB'][1:19,8:120,8:120]=127
        dependencies={}
        for length in [0,18]:
            path=root/'e4/test_forecasts'/kind/'occlusion/trainseed0/sampling0/test'/source['regime']/f'seed{source["seed"]}'/f'L{length}/predictions.npz'
            with np.load(path) as data:videos[f'WM_L{length}']=np.concatenate([prefix,data['rgb']])
            dependencies[f'WM_L{length}']=dict(path=str(path),sha256=sha256(path))
        videos['WM_L0_outputmask18']=videos['WM_L0'].copy()
        videos['WM_L0_outputmask18'][1:19,8:120,8:120]=127
        dependencies['WM_L0_outputmask18']=dependencies['WM_L0']
        for method in ['ff','gru','slots']:
            path=root/'e6/forecasts'/kind/f'seed0/{method}/test'/source['regime']/f'seed{source["seed"]}'/'L18/predictions.npz'
            with np.load(path) as data:videos[f'WM_{method}_L18']=np.concatenate([prefix,data['rgb']])
            dependencies[f'WM_{method}_L18']=dict(path=str(path),sha256=sha256(path))
        for model,function,checkpoint in [('cotracker3_online',cotracker,ROOT/'checkpoints/scaled_online.pth'),('bootstapir_offline',bootstapir,ROOT/'checkpoints/bootstapir_checkpoint_v2.pt')]:
            checkpoint_hash=sha256(checkpoint)
            for condition,video in videos.items():
                target=output/model/source['regime']/f'seed{source["seed"]}'/condition
                video_hash=hashlib.sha256(np.ascontiguousarray(video).tobytes()).hexdigest()
                signature=specification_hash(dict(source_sha256=source_hash,dependency=dependencies.get(condition),
                            input_video_sha256=video_hash,
                            checkpoint_sha256=checkpoint_hash,adapter_sha256=adapter_hash,code=version,condition=condition,
                            config_sha256=sha256(config_path),torch_version=torch.__version__,query_indices=chosen.tolist()))
                if (target/'completion.json').exists():
                    record=read_json(target/'completion.json');assert all(sha256(target/n)==v for n,v in record['artifacts'].items())
                    assert record.get('inputs_signature')==signature,'Changed tracker inputs; use a new attempt root'
                    rows.append(read_json(target/'run.json')['score']);continue
                target.mkdir(parents=True,exist_ok=False);counts=Counter();original=torch.nn.Module._call_impl
                torch.manual_seed(0);np.random.seed(0)
                def audited(module,*args,**kwargs):
                    counts[module.__class__.__name__]+=1
                    return original(module,*args,**kwargs)
                torch.cuda.synchronize();started=time.perf_counter()
                try:
                    torch.nn.Module._call_impl=audited
                    tracks,pred_visible,confidence,details,extra=function(video,queries,checkpoint)
                finally:torch.nn.Module._call_impl=original
                torch.cuda.synchronize();elapsed=time.perf_counter()-started
                assert hashlib.sha256(np.ascontiguousarray(video).tobytes()).hexdigest()==video_hash,'Tracker mutated its input video'
                assert tracks.shape==(65,len(chosen),2) and counts['Linear']>0
                gt=uv[1:,chosen];estimate=tracks[1:];valid=np.isfinite(estimate).all(-1)
                error=np.linalg.norm(estimate-gt,axis=-1);mask=visible[1:,chosen]&known[1:,chosen]
                assert mask.any()
                pck=(error<=4)&valid
                covered=(uv[1:,chosen,0]>=8)&(uv[1:,chosen,0]<120)&(uv[1:,chosen,1]>=8)&(uv[1:,chosen,1]<120)&(np.arange(64)<18)[:,None]
                artificial_occlusion=condition not in ['actual_RGB_future_control','WM_L0']
                expected_visible=visible[1:,chosen]&~(covered&artificial_occlusion)
                visibility_valid=known[1:,chosen]
                def window_pck(start,stop):
                    selected=mask[start:stop]
                    return float(pck[start:stop][selected].mean()) if selected.any() else None
                row=dict(kind=kind,model=model,condition=condition,source_id=f'{kind}/{source["regime"]}/{source["seed"]}',physical_seed=source['seed'],
                         queries=len(chosen),pck4_clean_visible=float(pck[mask].mean()),pck4_all_physical=float(pck.mean()),
                         epe_pixels_capped=float(np.where(valid,np.minimum(error,np.sqrt(2)*128),np.sqrt(2)*128)[mask].mean()),
                         coverage=float(valid[mask].mean()),elapsed_seconds=elapsed,
                         first_unmasked5_pck4=window_pck(18,23),first_unmasked15_pck4=window_pck(18,33),
                         covered_pck4=float(pck[covered&mask].mean()) if (covered&mask).any() else None,
                         visibility_accuracy=float((np.isfinite(pred_visible[1:])&(pred_visible[1:]==expected_visible))[visibility_valid].mean()) if visibility_valid.any() else None,
                         artificial_occlusion=artificial_occlusion,evaluation_event_source_frame=50,
                         **_recovery_fields(error,valid,visible[1:,chosen],known[1:,chosen],18,4.))
                np.savez_compressed(target/'predictions.npz',tracks=tracks,visible=pred_visible,confidence=confidence,point_indices=chosen,queries=queries,source_frame_ids=np.arange(31,96))
                write_json(target/'run.json',dict(score=row,source=source,details=details,module_forward_counts=dict(counts),
                     checkpoint_sha256=sha256(checkpoint),adapter_sha256=sha256(ROOT/'scripts/run_rgb_tracker.py'),dependencies=dependencies.get(condition),code=code_version(),input_video_sha256=video_hash,
                     precision='FP32;TF32disabled',sampling_seed=0,torch_version=torch.__version__,gpu=torch.cuda.get_device_name(),
                     query_protocol='Fixed physical IDs, initial frame31 visible/known 2D queries only; no future reference refinement',
                     access='Actual-RGB control sees real future observations; WM arms see generated futures only. Tracker online-window/offline access kept explicit; no causal-WM equivalence',
                     position_protocol='GT clean-visible points scored even during artificial occlusion; predicted visibility never gates position',
                     recovery_protocol='Frame50-aligned final-track threshold statistic, five consecutive PCK4-correct frames; eligibility15known clean-visible GT frames, restricted delay censored at10startframes. Does not measure online availability or real-time recovery; offline/window future access is retained.',
                     scope='2D downstream error,20predetermined sources/kind,base training seed0 only; not independent3D or manipulation validation'))
                write_json(target/'completion.json',dict(status='completed',inputs_signature=signature,artifacts={n:sha256(target/n) for n in ['predictions.npz','run.json']}))
                rows.append(row);gc.collect();torch.cuda.empty_cache()
        print('TRACKER PIPELINE',kind,source['seed'],flush=True)
    write_json(output/'report.json',dict(status='completed',kind=kind,independent_sources=20,cases=320,rows=rows,code=code_version()))
