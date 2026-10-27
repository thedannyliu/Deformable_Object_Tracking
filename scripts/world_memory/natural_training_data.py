"""Board-on RGB/actions only for codec training; physical GT remains separate."""
from pathlib import Path
import os
import hashlib
import numpy as np
from .core import ROOT,read_json,write_json,sha256,code_version,runtime


def export(physics_path,output,split):
    os.environ.setdefault('MUJOCO_GL','egl')
    import mujoco
    physics_path,output=Path(physics_path),Path(output)
    physical=read_json(physics_path/'report.json');assert physical['status']=='completed_development_measurements'
    if split not in ['train','val']:raise ValueError('Codec source split must be train or val')
    assert physical['settings']['split']==split
    output.mkdir(parents=True,exist_ok=False)
    report=dict(status='running',split=split,source_report_sha256=sha256(physics_path/'report.json'),
                planned_sources=len(physical['rows']),sources=[],code=code_version(),**runtime())
    write_json(output/'manifest.json',report)
    for row in physical['rows']:
        # Keep every requested source; failed admissibility aborts, never filters.
        assert row['finite'] and row['bounds'] and not any(row['warnings'])
        assert row['maximum_clean_occluded_physics_delta']<=1e-12
        kind,candidate,seed=row['kind'],row['candidate'],row['seed']
        folder=physics_path/kind/candidate/f'seed{seed}'
        assert sha256(folder/'trajectory.npz')==row['trajectory_sha256'] and sha256(folder/'scene.xml')==row['scene_sha256']
        with np.load(folder/'trajectory.npz') as a:trajectory={k:a[k].copy() for k in a.files}
        model=mujoco.MjModel.from_xml_path(str(folder/'scene.xml'));data=mujoco.MjData(model)
        images=[];maximum_delta=0.
        with mujoco.Renderer(model,128,128) as renderer:
            option=mujoco.MjvOption();option.geomgroup[5]=1
            for frame in range(len(trajectory['qpos'])):
                data.qpos[:]=trajectory['qpos'][frame];data.qvel[:]=trajectory['qvel'][frame]
                data.mocap_pos[:]=trajectory['actions'][frame].reshape(2,3);mujoco.mj_forward(model,data)
                ids=trajectory['material_geom_ids'];points=data.geom_xpos[ids]+np.einsum('nij,nj->ni',data.geom_xmat[ids].reshape(-1,3,3),trajectory['material_local_offsets'])
                delta=float(np.max(np.abs(points-trajectory['xyz'][frame])));maximum_delta=max(maximum_delta,delta);assert delta<=1e-12
                renderer.update_scene(data,camera='view',scene_option=option);images.append(renderer.render().copy())
        images=np.asarray(images);controls=trajectory['actions'];assert images.shape==(160,128,128,3) and controls.shape==(160,6)
        destination=output/split/kind/f'seed{seed}';destination.mkdir(parents=True)
        # This training archive contains no hidden state, clean counterfactual,
        # masks, depth, visibility, or material identities.
        np.savez_compressed(destination/'episode.npz',rgb_observed=images,robot_actions=controls,
                            source_frame_ids=trajectory['source_frame_ids'],timestamps=trajectory['timestamps'])
        digest=hashlib.sha256(images.tobytes()+controls.astype(np.float32).tobytes()).hexdigest()
        rgb_digest=hashlib.sha256(images.tobytes()).hexdigest()
        metadata=dict(protocol='natural-codec-observed-input-v1',split=split,kind=kind,physical_seed=seed,frames=160,
                      source_group=f'natural_codec/{split}/{kind}/seed{seed}',observation_key='rgb_observed',
                      observation_protocol='Actual board-on RGB. No synthetic mask or occluder control. Seventh model channel is unused constant zero padding.',
                      action_seconds=.1,render_wh=[128,128],pixel_convention='Integer center; principal point63.5,63.5',
                      source_trajectory=str(folder/'trajectory.npz'),source_trajectory_sha256=row['trajectory_sha256'],
                      source_scene_sha256=row['scene_sha256'],source_physics_query_gate_passed=row['passed'],
                      physics_gate_scope='No source filtering for codec image reconstruction; physics stable/bounded/paired-invariant required, memory-event gate separate',
                      maximum_material_replay_delta=maximum_delta,input_float32_fingerprint=digest,
                      rgb_sequence_sha256=rgb_digest,
                      episode_sha256=sha256(destination/'episode.npz'),code=code_version(),**runtime())
        write_json(destination/'metadata.json',metadata)
        report['sources'].append(dict(split=split,kind=kind,regime='natural',seed=seed,output=str(destination),observation_key='rgb_observed',
                                      source_group=metadata['source_group'],input_float32_fingerprint=digest,
                                      rgb_sequence_sha256=rgb_digest))
        write_json(output/'manifest.json',report);print('NATURAL TRAIN RGB',split,seed,flush=True)
    report['status']='completed_observation_export';write_json(output/'manifest.json',report)


def combine(config_path,output):
    config=read_json(config_path);output=Path(output);output.mkdir(parents=True,exist_ok=False)
    sources=[];inputs={}
    for split,paths in config['cohort_manifests'].items():
        for path in paths:
            path=str((ROOT/path).resolve())
            d=read_json(path);assert d['status']=='completed_observation_export'
            assert len(d['sources'])==d['planned_sources']
            assert all(s['split']==split for s in d['sources'])
            inputs[path]=sha256(path);sources.extend(d['sources'])
    assert len({s['source_group'] for s in sources})==len(sources)
    assert len({(s['kind'],s['seed']) for s in sources})==len(sources), 'Physical source reused across splits'
    assert len({s['input_float32_fingerprint'] for s in sources})==len(sources), 'Duplicate model inputs within/across splits'
    assert len({s['rgb_sequence_sha256'] for s in sources})==len(sources), 'Duplicate AE-only RGB sequences within/across splits'
    for split,expected in config['splits'].items():
        selected=[s for s in sources if s['split']==split]
        assert len(selected)==expected['sources']
        assert sorted(s['seed'] for s in selected)==list(range(expected['seed_start'],expected['seed_start']+expected['sources']))
    for source in sources:
        folder=Path(source['output']);meta=read_json(folder/'metadata.json');assert sha256(folder/'episode.npz')==meta['episode_sha256']
        with np.load(folder/'episode.npz') as data:
            assert set(data.files)=={'rgb_observed','robot_actions','source_frame_ids','timestamps'}, 'Unexpected training fields'
            rgb=data['rgb_observed'];actions=data['robot_actions']
            assert rgb.shape==(160,128,128,3) and rgb.dtype==np.uint8 and actions.shape==(160,6) and np.isfinite(actions).all()
            np.testing.assert_array_equal(data['source_frame_ids'],np.arange(160))
            np.testing.assert_allclose(data['timestamps'],(np.arange(160)+1)*.1,rtol=0,atol=1e-12)
            rgb_hash=hashlib.sha256(rgb.tobytes()).hexdigest()
            joint_hash=hashlib.sha256(rgb.tobytes()+actions.astype(np.float32).tobytes()).hexdigest()
        assert rgb_hash==source['rgb_sequence_sha256']==meta['rgb_sequence_sha256']
        assert joint_hash==source['input_float32_fingerprint']==meta['input_float32_fingerprint']
        assert source['source_group']==meta['source_group'] and source['seed']==meta['physical_seed']
        assert source['kind']==meta['kind'] and source['split']==meta['split']
    write_json(output/'manifest.json',dict(status='completed_codec_dataset',config=config,sources=sources,
                                         input_manifests=inputs,code=code_version(),**runtime()))
