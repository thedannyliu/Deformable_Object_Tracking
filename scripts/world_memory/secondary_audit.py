"""Independent read-back of secondary predictions, identities, scores and operations."""
from pathlib import Path
import cv2,h5py
import numpy as np
from .core import ROOT,read_json,sha256
from .probes import FrozenProbe


def _matches(row,**computed):
    for name,value in computed.items():assert np.isclose(row[name],value,rtol=1e-6,atol=1e-7),f'Independent {name} mismatch'


def audit_ratio(root,config_path,kind):
    config=read_json(config_path);probe=FrozenProbe(ROOT/config['cohorts'][kind]['probe_file']);count=0;sources=set()
    selected=[s for s in read_json(ROOT/config['cohorts'][kind]['dataset_manifest'])['sources'] if s['kind']==kind and s['split']=='test'][:20]
    for path in sorted(Path(root).glob('**/run.json')):
        run=read_json(path);row=run['score'];source=Path(run['source']['output'])
        assert sha256(source/'episode.npz')==read_json(source/'metadata.json')['episode_sha256']
        with np.load(source/'episode.npz') as data:
            truth=data['material_positions_3d'][32:96];mask=data['object_mask'][32:96]
        with np.load(path.parent/'predictions.npz') as data:
            np.testing.assert_array_equal(data['source_frame_ids'],np.arange(32,96))
            prediction=probe.image(data['latents'])[:,:24].reshape(64,8,3)
        finite=np.isfinite(prediction).all(-1);distance=np.linalg.norm(prediction-truth,axis=-1)/probe.scale
        distance=np.where(finite,np.minimum(distance,1),1)
        length=row['length'];width=round(112*row['workspace_fraction'])
        intersection=mask[:length,8:120,8:8+width].sum((1,2));area=mask[:length].sum((1,2))
        fractions=np.divide(intersection,area,out=np.zeros(length),where=area>0)
        _matches(row,epe_all=distance.mean(),coverage=finite.mean(),first_unmasked5_epe=distance[length:length+5].mean(),
                 actual_object_pixel_occlusion=fractions.mean() if length else 0)
        if length:_matches(row,epe_masked=distance[:length].mean())
        assert run['operation_counts']==dict(encoder=73,dynamics=64,attention=704,decoder=192)
        count+=1;sources.add(str(source))
    assert count==680 and sources=={s['output'] for s in selected}
    return dict(status='passed',cases=count,independent_sources=len(sources),position_recomputed=True,object_coverage_recomputed=True)


def audit_tracker(root,config_path,kind):
    count=0;sources=set()
    config=read_json(config_path)
    selected=[s for s in read_json(ROOT/config['cohorts'][kind]['dataset_manifest'])['sources'] if s['kind']==kind and s['split']=='test'][:20]
    for path in sorted(Path(root).glob('**/run.json')):
        run=read_json(path);row=run['score'];source=Path(run['source']['output'])
        assert sha256(source/'episode.npz')==read_json(source/'metadata.json')['episode_sha256']
        with np.load(source/'episode.npz') as data:
            uv=data['projected_points_2d'][31:96];visible=data['point_visible_clean'][31:96];known=data['visibility_known'][31:96]
        with np.load(path.parent/'predictions.npz') as data:
            chosen=data['point_indices'];np.testing.assert_array_equal(chosen,np.flatnonzero(visible[0]&known[0]))
            np.testing.assert_array_equal(data['source_frame_ids'],np.arange(31,96))
            np.testing.assert_allclose(data['queries'],np.c_[np.zeros(len(chosen)),uv[0,chosen]],atol=1e-5)
            estimate=data['tracks'][1:];assert estimate.shape==(64,len(chosen),2)
        reference=uv[1:,chosen];mask=visible[1:,chosen]&known[1:,chosen]
        finite=np.isfinite(estimate).all(-1);distance=np.linalg.norm(estimate-reference,axis=-1)
        correct=(distance<=4)&finite
        _matches(row,pck4_clean_visible=correct[mask].mean(),pck4_all_physical=correct.mean(),coverage=finite[mask].mean(),
                 epe_pixels_capped=np.where(finite,np.minimum(distance,np.sqrt(2)*128),np.sqrt(2)*128)[mask].mean())
        assert run['sampling_seed']==0 and run['module_forward_counts']['Linear']>0
        assert sha256(ROOT/'scripts/run_rgb_tracker.py')==run['adapter_sha256']
        checkpoint='scaled_online.pth' if row['model']=='cotracker3_online' else 'bootstapir_checkpoint_v2.pt'
        assert sha256(ROOT/'checkpoints'/checkpoint)==run['checkpoint_sha256']
        dependency=run['dependencies']
        if dependency:assert sha256(dependency['path'])==dependency['sha256']
        count+=1;sources.add(str(source))
    assert count==280 and sources=={s['output'] for s in selected}
    return dict(status='passed',cases=count,independent_sources=len(sources),queries_and_material_ids_preserved=True,
                position_recomputed_without_predicted_visibility_gate=True)


def audit_transfer(root):
    count=0;sources=set()
    for path in sorted(Path(root).glob('**/run.json')):
        run=read_json(path);row=run['score'];source=run['source'];source_path=Path(source['source_path'])
        assert sha256(source_path)==source['source_sha256']
        assert source['camera']==run['model']['effective_algorithm']['obs_keys'][0]
        with h5py.File(source_path) as data:images=data[f'obs/images/{source["camera"]}'][32:96]
        height,width=images.shape[1:3];side=min(height,width);y=(height-side)//2;x=(width-side)//2
        truth=np.stack([cv2.resize(image[y:y+side,x:x+side],(128,128),interpolation=cv2.INTER_AREA) for image in images])
        with np.load(path.parent/'predictions.npz') as data:
            np.testing.assert_array_equal(data['source_frame_ids'],np.arange(32,96));prediction=data['rgb']
        distance=((prediction.astype(float)-truth)/255)**2
        _matches(row,rgb_mse=distance.mean(),first_reveal50_54_mse=distance[18:23].mean())
        condition=row['condition'];history=1 if condition=='native_h1' else 9
        dynamics=65 if condition=='native_h9' else 64
        expected=dict(encoder=history+(64 if condition.startswith('online') else 0),dynamics=dynamics,attention=dynamics*11,decoder=192)
        assert run['operation_counts']==expected
        count+=1;sources.add(source['source_group'])
    assert count==60 and len(sources)==5
    return dict(status='passed',cases=count,independent_sources=len(sources),rgb_scores_recomputed=True,executed_operations_verified=True)
