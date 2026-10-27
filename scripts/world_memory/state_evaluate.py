"""Evaluate frozen physical readouts without changing the forecast or point identity."""
from pathlib import Path
import numpy as np
import torch

from .core import code_version,read_json,sha256,write_json
from .probes import FrozenProbe,action_features,reference_sources,resolve_probe
from .sim_evaluate import color_mask
from .generated_probes import GeneratedProbe
from .probes import pooled,ordered_bank_features


def _mean(values,mask):
    return float(values[mask].mean()) if np.any(mask) else None


def position_errors(prediction,target,scale):
    finite=np.isfinite(prediction).all(-1)
    error=np.linalg.norm(prediction-target,axis=-1)/scale
    return error,finite,np.where(finite,np.minimum(error,1),1.)


def evaluate_states(campaign,reference,probes,output,kind,split,seeds,generated_probes=None,expected_sources=100):
    torch.set_num_threads(4)
    probe_file=resolve_probe(probes,kind)
    probe=FrozenProbe(probe_file);rows=[];image_rows=[];audits=[]
    generated_models={c:GeneratedProbe(Path(generated_probes)/c/'probes.pt') for c in ['clean','occlusion']} if generated_probes else {}
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    selected=[]
    for completion in Path(campaign).glob(f'{kind}/*/trainseed*/sampling0/{split}/*/seed*/L*/completion.json'):
        folder=completion.parent;run=read_json(folder/'run.json')
        if run['training_seed'] in seeds:selected.append((folder,run))
    if not selected:raise ValueError('No completed forecast cases')
    lengths=[0,18] if split=='val' else [0,4,5,9,10,18,20,36,40]
    sources=reference_sources(reference,kind,split)
    assert len(sources)==expected_sources,'Evaluation requires the registered physical source count'
    expected={(int(p.parent.name.removeprefix('seed')),seed,condition,length)
              for p in sources for seed in seeds for condition in ['clean','occlusion'] for length in lengths}
    actual={(run['source']['seed'],run['training_seed'],run['model']['task'].removeprefix(f'sim_{kind}_'),run['length']) for _,run in selected}
    assert len(actual)==len(selected) and actual==expected,'Missing, duplicate or unexpected forecast cases'
    for folder,run in selected:
        completion=read_json(folder/'completion.json')
        assert all(sha256(folder/n)==v for n,v in completion['artifacts'].items())
        assert run['operation_counts']['dynamics']==64 and run['operation_counts']['attention']==704
        assert run['operation_counts']['decoder']==192
        source=run['source'];length=run['length'];source_id=f'{kind}/{source["regime"]}/{source["seed"]}'
        refdir=Path(reference)/kind/split/source['regime']/f'seed{source["seed"]}'
        with np.load(refdir/'L0.npz') as data:
            clean_z=data['latents'];controls=data['robot_actions']
        with np.load(refdir/'L40.npz') as data:masked_z=data['latents'][32:96].copy()
        active=(np.arange(32,96)<32+length)
        current=clean_z[32:96].copy();current[active]=masked_z[active]
        with np.load(folder/'predictions.npz') as data:
            z=data['latents'];rgb=data['rgb']
            assert z.shape==(64,4,32,32) and np.array_equal(data['source_frame_ids'],np.arange(32,96))
        with np.load(Path(source['output'])/'episode.npz') as data:
            target=data['material_positions_3d'][32:96];visible=data['point_visible_clean'][32:96]
            known=data['visibility_known'][32:96];uv=data['projected_points_2d'][32:96]
            actual=data['rgb_clean'][32:96].copy();masks=data['object_mask'][32:96]
            oracle=data['material_positions_3d'][31].copy()
        observed_visible=visible.copy()
        covered=(uv[:,:,0]>=8)&(uv[:,:,0]<120)&(uv[:,:,1]>=8)&(uv[:,:,1]<120)&active[:,None]
        observed_visible&=~covered
        last=probe.image(clean_z[30:32]);points=probe.points
        lastseen=np.repeat(last[1:2],64,axis=0)
        velocity=lastseen.copy()
        velocity[:,:points*3]+=(last[1,:points*3]-last[0,:points*3])[None]*np.arange(1,65)[:,None]
        methods={'generated_current_latent':probe.image(z),
                 'generated_bank':probe.bank(np.concatenate([clean_z[23:32],z]))[9:],
                 'current_observation':probe.image(current),'action_only':probe.action(action_features(controls,length)[32:96]),
                 'shuffled_source_labels':probe.shuffled(z),'last_seen_estimated':lastseen,'velocity_estimated':velocity,
                 'oracle_last_seen_GT':np.concatenate([np.broadcast_to(oracle,(64,points,3)).reshape(64,-1),np.ones((64,points))],axis=1)}
        if generated_probes:
            condition=run['model']['task'].removeprefix(f'sim_{kind}_')
            generated=generated_models[condition]
            bank=ordered_bank_features(np.concatenate([clean_z[23:32],z]))[9:]
            methods.update(generated_current_trained_probe=generated.predict('current',pooled(z)),
                           generated_bank_trained_probe=generated.predict('bank',bank),
                           generated_shuffled_trained_probe=generated.predict('shuffled',bank),
                           action_matched64=generated.predict('action',action_features(controls,length)[32:96]))
        windows={'all32_95':np.ones(64,bool),'early32_35':np.arange(64)<4,
                 'boundary36_40':(np.arange(64)>=4)&(np.arange(64)<9),
                 'late41_49':(np.arange(64)>=9)&(np.arange(64)<18),
                 'fixed50_71':(np.arange(64)>=18)&(np.arange(64)<40),'fixed72_95':np.arange(64)>=40,
                 'first_unmasked5':(np.arange(64)>=length)&(np.arange(64)<length+5)}
        if length:windows['masked']=active
        identity=dict(kind=kind,regime=source['regime'],physical_seed=source['seed'],source_id=source_id,
                      training_seed=run['training_seed'],condition=run['model']['task'].removeprefix(f'sim_{kind}_'),length=length,split=split)
        for name,prediction in methods.items():
            xyz=prediction[:,:points*3].reshape(64,points,3)
            error,finite,scored=position_errors(xyz,target,probe.scale)
            for window,frames in windows.items():
                mask=np.broadcast_to(frames[:,None],finite.shape)
                rows.append(dict(**identity,method=name,window=window,frames=int(frames.sum()),points=points,
                     epe_normalized_clipped=float(scored[mask].mean()),epe_normalized_unclipped=_mean(error,mask&finite),
                     pck05=float(((error<=.05)&finite)[mask].mean()),coverage=float(finite[mask].mean()),
                     epe_visible_clean=_mean(scored,mask&visible&known),
                     epe_hidden_observed=_mean(scored,mask&~observed_visible&known),
                     visibility_accuracy=_mean((prediction[:,points*3:]>=.5)==observed_visible,mask&known),
                     privileged=name.startswith('oracle_')))
        expected=actual.copy();expected[active,8:120,8:120]=127
        for window,frames in windows.items():
            predicted_mask=color_mask(rgb.astype(float)/255,kind)
            expected_mask=masks.copy();expected_mask[active,8:120,8:120]=False
            intersection=(predicted_mask&expected_mask).sum((1,2));union=(predicted_mask|expected_mask).sum((1,2))
            iou=np.divide(intersection,union,out=np.ones_like(intersection,dtype=float),where=union>0)
            image_rows.append(dict(**identity,window=window,rgb_mse=float((((rgb.astype(float)-expected)/255)**2)[frames].mean()),
                                   object_iou=float(iou[frames].mean()),predicted_presence=float(predicted_mask[frames].any((1,2)).mean())))
        prediction_path=output/'points'/f'{source_id.replace("/","_")}_trainseed{run["training_seed"]}_{identity["condition"]}_L{length}.npz'
        prediction_path.parent.mkdir(parents=True,exist_ok=True)
        np.savez_compressed(prediction_path,xyz=methods['generated_current_latent'][:,:points*3].reshape(64,points,3),
                            visible_probability=methods['generated_current_latent'][:,points*3:],source_frame_ids=np.arange(32,96),
                            point_ids=np.asarray(read_json(Path(source['output'])/'metadata.json')['point_ids']))
        audits.append(dict(forecast=str(folder),completion_sha256=sha256(folder/'completion.json'),points_sha256=sha256(prediction_path)))
    write_json(output/'report.json',dict(status='completed',kind=kind,split=split,training_seeds=seeds,cases=len(selected),
               independent_sources=len({r['source_id'] for r in rows}),rows=rows,image_rows=image_rows,audits=audits,
               probe_sha256=sha256(probe_file),generated_probe_sha256={c:sha256(Path(generated_probes)/c/'probes.pt') for c in generated_models},code=code_version(),
               position_scope='Fixed material IDs; all physical points scored including observation-hidden; missing/nonfinite count as clipped error1',
               visibility_scope='Learned readout probability separately compared with known observed visibility; never gates position',
               uncertainty_unit='Physical source; training seeds/durations/frames are repeated measures, not independent n'))
    print(f'STATE EVALUATION {kind} {split}: {len(selected)} cases',flush=True)
