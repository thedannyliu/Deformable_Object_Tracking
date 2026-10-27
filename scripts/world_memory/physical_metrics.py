"""Fixed-ID trajectory readback and secondary shape/reappearance diagnostics."""
from collections import defaultdict
from pathlib import Path
import numpy as np
from .core import ROOT,read_json,write_json,sha256,code_version
from .generated_probes import GeneratedProbe
from .probes import pooled,ordered_bank_features
from .final_report import _csv


def iter_xyz_cases(config_path,kind):
    """Read saved predictions only; GT is an evaluator reference, never model input."""
    config=read_json(config_path);setting=config['cohorts'][kind];root=ROOT/config['output']
    manifest=read_json(ROOT/setting['dataset_manifest'])
    sources=[s for s in manifest['sources'] if s['kind']==kind and s['split']=='test']
    assert len(sources)==config.get('test_sources_per_kind',100)
    references={};prefixes={}
    for source in sources:
        folder=Path(source['output']);meta=read_json(folder/'metadata.json')
        assert sha256(folder/'episode.npz')==meta['episode_sha256']
        with np.load(folder/'episode.npz') as data:
            reference={name:data[name][32:96].copy() for name in ['material_positions_3d','point_visible_clean','visibility_known','projected_points_2d']}
            if kind=='rigid':reference['rigid_pose']=data['rigid_pose'][32:96].copy()
        reference.update(point_ids=meta['point_ids'],metadata_sha256=sha256(folder/'metadata.json'))
        references[source['seed']]=reference
        feature=ROOT/setting['reference_features']/kind/'test'/source['regime']/f'seed{source["seed"]}'/'L0.npz'
        assert sha256(feature)==read_json(feature.with_suffix('.json'))['sha256']
        with np.load(feature) as data:prefixes[source['seed']]=data['latents'][23:32].copy()
    def load(folder,source,seed,condition,method,length):
        completion=read_json(folder/'completion.json');assert completion['status']=='completed'
        assert sha256(folder/'predictions.npz')==completion['artifacts']['predictions.npz']
        with np.load(folder/'predictions.npz') as data:
            np.testing.assert_array_equal(data['source_frame_ids'],np.arange(32,96))
            names=['latents'] if method=='native' else ['xyz','point_ids']
            values={name:data[name].copy() for name in names}
        if 'point_ids' in values:assert values['point_ids'].tolist()==references[source['seed']]['point_ids']
        case=dict(source=source,training_seed=seed,condition=condition,method=method,length=length,
                  reference=references[source['seed']],input_audit=dict(path=str(folder),completion_sha256=sha256(folder/'completion.json')))
        return values,case
    for seed in range(3):
        for condition in ['clean','occlusion']:
            probe_path=root/'e4/generated_probes'/kind/f'seed{seed}'/condition/'probes.pt';probe=GeneratedProbe(probe_path)
            probe_hash=sha256(probe_path)
            assert probe.payload['kind']==kind and probe.payload['seed']==seed and probe.payload['condition']==condition
            for source in sources:
                for length in config['test_lengths']:
                    folder=root/'e4/test_forecasts'/kind/condition/f'trainseed{seed}/sampling0/test'/source['regime']/f'seed{source["seed"]}'/f'L{length}'
                    values,case=load(folder,source,seed,condition,'native',length);z=values['latents']
                    features={'current':pooled(z),'bank':ordered_bank_features(np.concatenate([prefixes[source['seed']],z]))[9:]}
                    for name,x in features.items():
                        yield dict(case,method='native_'+name,xyz=probe.predict(name,x)[:,:24].reshape(64,8,3),
                                   probe_sha256=probe_hash)
        for method in config['memory_methods']:
            for source in sources:
                for length in config['test_lengths']:
                    folder=root/'e6/forecasts'/kind/f'seed{seed}/{method}/test'/source['regime']/f'seed{source["seed"]}'/f'L{length}'
                    values,case=load(folder,source,seed,'occlusion',method,length)
                    yield dict(case,xyz=values['xyz'],probe_sha256=None)


def recovery_after_unmask(errors,finite,visible,known,length,threshold=.05):
    """10-frame horizon, five consecutive correct steps, 15 known-visible GT steps."""
    assert 0<=length<=40 and errors.shape==finite.shape==visible.shape==known.shape and errors.shape[0]==64
    eligible=(visible[length:length+15]&known[length:length+15]).all(0)
    points=errors.shape[1];delay=np.full(points,np.nan);recovered=np.zeros(points,bool)
    for point in np.flatnonzero(eligible):
        for start in range(11):
            selected=slice(length+start,length+start+5)
            if ((errors[selected,point]<=threshold)&finite[selected,point]).all():
                delay[point]=start;recovered[point]=True;break
        if not recovered[point]:delay[point]=10 # restricted delay min(T,10), right-censored
    return dict(eligible=eligible,recovered=recovered,restricted_delay_frames=delay)


def trajectory_values(prediction,reference,length,scale):
    target=reference['material_positions_3d'];assert prediction.shape==target.shape==(64,8,3)
    finite=np.isfinite(prediction).all(-1);raw=np.linalg.norm(prediction-target,axis=-1)/scale
    error=np.where(finite,np.minimum(raw,1),1)
    a,b=np.triu_indices(8,1)
    true_distance=np.linalg.norm(target[:,a]-target[:,b],axis=-1)
    estimated_distance=np.linalg.norm(prediction[:,a]-prediction[:,b],axis=-1)
    pair_finite=finite[:,a]&finite[:,b]
    shape=np.where(pair_finite,np.minimum(np.abs(estimated_distance-true_distance)/scale,1),1)
    windows={'all32_95':np.ones(64,bool),'first_unmasked5':(np.arange(64)>=length)&(np.arange(64)<length+5),
             'first_unmasked15':(np.arange(64)>=length)&(np.arange(64)<length+15)}
    if length:windows['masked']=np.arange(64)<length
    rows=[]
    for window,selected in windows.items():
        metrics=dict(epe_clipped=float(error[selected].mean()),coverage=float(finite[selected].mean()),
                     pair_distance_error=float(shape[selected].mean()),pck05=float(((raw<=.05)&finite)[selected].mean()))
        for index,point_id in enumerate(reference['point_ids']):metrics['point_epe:'+point_id]=float(error[selected,index].mean())
        rows.extend((window,name,value) for name,value in metrics.items())
    recovery=recovery_after_unmask(raw,finite,reference['point_visible_clean'],reference['visibility_known'],length)
    eligible=recovery['eligible'];rows.append(('after_unmask','eligible_point_fraction',float(eligible.mean())))
    if eligible.any():
        rows.extend([('after_unmask','sustained_accuracy_fraction',float(recovery['recovered'][eligible].mean())),
                     ('after_unmask','restricted_delay10_frames',float(recovery['restricted_delay_frames'][eligible].mean()))])
    return rows,recovery


def evaluate_trajectories(config_path,output):
    config=read_json(config_path);output=Path(output);output.mkdir(parents=True,exist_ok=False)
    grouped=defaultdict(lambda:defaultdict(list));audits={};events=[];cases=0
    for kind in config['cohorts']:
        for case in iter_xyz_cases(config_path,kind):
            source=case['source'];source_id=f'{kind}/{source["regime"]}/{source["seed"]}'
            rows,recovery=trajectory_values(case['xyz'],case['reference'],case['length'],.36 if kind=='rigid' else .6)
            for window,metric,value in rows:
                grouped[(kind,case['condition'],case['method'],case['length'],window,metric)][source_id].append(value)
            audits[case['input_audit']['path']]=dict(case['input_audit'],probe_sha256=case['probe_sha256'],
                                                     reference_metadata_sha256=case['reference']['metadata_sha256']);cases+=1
            events.append(dict(source_id=source_id,training_seed=case['training_seed'],condition=case['condition'],
                               method=case['method'],length=case['length'],unmask_event=bool(case['length']),evaluation_start_source_frame=32+case['length'],eligible=recovery['eligible'].tolist(),
                               recovered=recovery['recovered'].tolist(),restricted_delay_frames=[float(v) if np.isfinite(v) else None for v in recovery['restricted_delay_frames']]))
    rows=[]
    for key,sources in sorted(grouped.items()):
        assert all(len(values)==3 for values in sources.values())
        total=config.get('test_sources_per_kind',100)
        if key[5] not in ['sustained_accuracy_fraction','restricted_delay10_frames']:assert len(sources)==total
        rows.append(dict(kind=key[0],condition=key[1],method=key[2],length=key[3],window=key[4],metric=key[5],
                         total_physical_sources=total,sources_with_value=len(sources),model_training_seeds=3,
                         mean=float(np.mean([np.mean(values) for values in sources.values()]))))
    _csv(output/'TRAJECTORY_DIAGNOSTICS.csv',rows)
    write_json(output/'report.json',dict(status='completed',trajectory_series=cases,case_audits=list(audits.values()),
               config_sha256=sha256(config_path),code=code_version(),
               interpretation='Secondary descriptive source-level means, no new significance claims; fixed IDs without alignment/reassignment. Pair-distance error is geometry only. Native/memory forecasts receive no real RGB after31, so threshold delay after occluder-bit removal is not sensor-based recovery. Eligibility requires15known clean-visible GT frames; five accurate predictions within10start frames, unrecovered events right-censored at10. Position denominators retain all eight material points.'))
    write_json(output/'events.json',events)
