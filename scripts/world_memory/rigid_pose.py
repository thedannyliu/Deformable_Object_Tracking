"""Planar rigid pose metrics from fixed-ID point predictions, without correcting them."""
from collections import defaultdict
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation

from .core import ROOT,read_json,sha256,write_json,code_version
from .generated_probes import GeneratedProbe
from .probes import pooled,ordered_bank_features
from .final_report import _effect,_csv


def point_pose(canonical,predictions):
    """Fit XY/yaw and XYZ origin with all original point correspondences fixed."""
    canonical=np.asarray(canonical,dtype=np.float64);predictions=np.asarray(predictions,dtype=np.float64)
    if canonical.shape!=(8,3) or predictions.shape[-2:]!=(8,3):raise ValueError('Expected eight fixed material IDs')
    center=canonical.mean(0);centered=canonical[:,:2]-center[:2]
    finite=np.isfinite(predictions).all(axis=(-2,-1))
    safe=np.where(np.isfinite(predictions),predictions,0);mean=safe.mean(-2)
    xy=safe[...,:2]-mean[...,None,:2]
    a=np.sum(centered[:,0]*xy[...,0]+centered[:,1]*xy[...,1],axis=-1)
    b=np.sum(centered[:,0]*xy[...,1]-centered[:,1]*xy[...,0],axis=-1)
    valid=finite&(np.hypot(a,b)>1e-10)
    yaw=np.arctan2(b,a);c=np.cos(yaw);s=np.sin(yaw)
    rotated=np.stack([canonical[:,0]*c[...,None]-canonical[:,1]*s[...,None],
                      canonical[:,0]*s[...,None]+canonical[:,1]*c[...,None],
                      np.broadcast_to(canonical[:,2],safe.shape[:-1])],axis=-1)
    origin=mean-rotated.mean(-2)
    fitted=rotated+origin[...,None,:]
    residual=np.linalg.norm(fitted-safe,axis=-1).mean(-1)
    return origin,yaw,residual,valid


def pose_errors(canonical,predictions,truth,scale=.36):
    origin,yaw,residual,valid=point_pose(canonical,predictions)
    rotation=Rotation.from_quat(truth[:,[4,5,6,3]]).as_matrix()
    assert np.max(np.abs(rotation[:,2,:2]))<1e-8 and np.allclose(rotation[:,2,2],1,atol=1e-8),'Planar pose metric requires V3 XY/yaw GT'
    target_yaw=np.arctan2(rotation[:,1,0],rotation[:,0,0])
    translation=np.linalg.norm(origin-truth[:,:3],axis=-1)/scale
    angle=np.abs(np.arctan2(np.sin(yaw-target_yaw),np.cos(yaw-target_yaw)))*180/np.pi
    return dict(translation_epe_normalized=np.where(valid,np.minimum(translation,1),1),
                yaw_error_degrees=np.where(valid,angle,180),
                shape_fit_residual_normalized=np.where(valid,np.minimum(residual/scale,1),1),
                pose_coverage=valid.astype(float))


def evaluate_rigid_pose(config_path,output):
    config=read_json(config_path);setting=config['cohorts']['rigid'];root=ROOT/config['output']
    manifest=read_json(ROOT/setting['dataset_manifest']);output=Path(output);output.mkdir(parents=True,exist_ok=False)
    train=next(s for s in manifest['sources'] if s['kind']=='rigid' and s['split']=='train')
    with np.load(Path(train['output'])/'episode.npz') as data:
        initial=data['rigid_pose'][0];r=Rotation.from_quat(initial[[4,5,6,3]]).as_matrix()
        canonical=(data['material_positions_3d'][0]-initial[:3])@r
    ids=read_json(Path(train['output'])/'metadata.json')['point_ids']
    sources=[s for s in manifest['sources'] if s['kind']=='rigid' and s['split']=='test'];assert len(sources)==100
    target_cache={};prefix_cache={};groups=defaultdict(lambda:defaultdict(list));cases=[]
    for source in sources:
        with np.load(Path(source['output'])/'episode.npz') as data:
            pose=data['rigid_pose'];p0=data['material_positions_3d'][0]
            r0=Rotation.from_quat(pose[0,[4,5,6,3]]).as_matrix()
            assert np.allclose((p0-pose[0,:3])@r0,canonical,atol=1e-9)
            target_cache[source['seed']]=pose[32:96].copy()
        assert read_json(Path(source['output'])/'metadata.json')['point_ids']==ids
        with np.load(ROOT/setting['reference_features']/'rigid/test'/source['regime']/f'seed{source["seed"]}'/'L0.npz') as data:
            prefix_cache[source['seed']]=data['latents'][23:32].copy()
    for seed in range(3):
        for condition in ['clean','occlusion']:
            probe_path=root/'e4/generated_probes/rigid'/f'seed{seed}'/condition/'probes.pt';probe=GeneratedProbe(probe_path)
            for source in sources:
                for length in config['test_lengths']:
                    folder=root/'e4/test_forecasts/rigid'/condition/f'trainseed{seed}/sampling0/test'/source['regime']/f'seed{source["seed"]}'/f'L{length}'
                    completion=read_json(folder/'completion.json');assert sha256(folder/'predictions.npz')==completion['artifacts']['predictions.npz']
                    with np.load(folder/'predictions.npz') as data:z=data['latents']
                    features={'current':pooled(z),'bank':ordered_bank_features(np.concatenate([prefix_cache[source['seed']],z]))[9:]}
                    for name,x in features.items():
                        points=probe.predict(name,x)[:,:24].reshape(64,8,3)
                        metrics=pose_errors(canonical,points,target_cache[source['seed']])
                        _append(groups,metrics,source,seed,condition,'native_'+name,length)
                    cases.append(dict(case=str(folder),completion_sha256=sha256(folder/'completion.json'),probe_sha256=sha256(probe_path)))
        for method in ['ff','gru','slots']:
            for source in sources:
                for length in config['test_lengths']:
                    folder=root/'e6/forecasts/rigid'/f'seed{seed}/{method}/test'/source['regime']/f'seed{source["seed"]}'/f'L{length}'
                    completion=read_json(folder/'completion.json');assert sha256(folder/'predictions.npz')==completion['artifacts']['predictions.npz']
                    with np.load(folder/'predictions.npz') as data:
                        points=data['xyz'];assert data['point_ids'].tolist()==ids
                    _append(groups,pose_errors(canonical,points,target_cache[source['seed']]),source,seed,'occlusion',method,length)
                    cases.append(dict(case=str(folder),completion_sha256=sha256(folder/'completion.json'),probe_sha256=None))
    rows=[]
    for key,sources_group in sorted(groups.items()):
        assert len(sources_group)==100 and all(len(v)==3 for v in sources_group.values())
        effect=_effect([np.mean(v) for v in sources_group.values()])
        rows.append(dict(condition=key[0],method=key[1],length=key[2],window=key[3],metric=key[4],sources=100,model_training_seeds=3,
                         mean=effect['mean_difference'],ci95_low=effect['ci95_low'],ci95_high=effect['ci95_high']))
    _csv(output/'RIGID_POSE_SUMMARY.csv',rows)
    write_json(output/'report.json',dict(status='completed',cases=len(cases),canonical_points=canonical.tolist(),point_ids=ids,
               canonical_geometry_from_train_source=train,rows=rows,case_audits=cases,code=code_version(),
               scope='Fixed-ID planar rigid fitting for pose measurement only; raw point predictions/EPE never corrected or aligned to GT; degenerate/missing poses count as failures; no6DoF claim'))


def _append(groups,metrics,source,seed,condition,method,length):
    windows={'all32_95':np.ones(64,bool),'first_unmasked5':(np.arange(64)>=length)&(np.arange(64)<length+5),
             'first_unmasked15':(np.arange(64)>=length)&(np.arange(64)<length+15)}
    if length:windows['masked']=np.arange(64)<length
    for window,selected in windows.items():
        for metric,values in metrics.items():groups[(condition,method,length,window,metric)][source['seed']].append(float(values[selected].mean()))
