"""Matched codec/persistence controls for the released-weight PushT black-bar pilot."""
from __future__ import annotations

import argparse
from pathlib import Path
import time

import numpy as np

from .core import ROOT, code_version, read_json, runtime, sha256, snapshot_package, write_json
from .partial_occlusion import mask_image, movie


def codec_sequences(adapter, observed, seed):
    """Encode once; decode current oracle and previous-only baseline with target RNG."""
    current, persistence, latents = [], [], []
    previous = None
    for t, image in enumerate(observed):
        latent = adapter.encode(image)
        current.append(adapter.decode(latent, seed, t))
        latents.append(latent[0].detach().cpu().numpy())
        if previous is not None:
            persistence.append(adapter.decode(previous, seed, t))
        previous = latent
    return np.asarray(current), np.asarray(persistence), np.asarray(latents)


def plan(config_path, output):
    config = read_json(config_path)
    parent_path = ROOT/config['parent_manifest']; parent = read_json(parent_path)
    audit_path = ROOT/config['parent_audit']; audit = read_json(audit_path)
    assert audit['status'] == 'passed_partial_pusht_numeric_media_audit'
    assert audit['manifest_sha256'] == sha256(parent_path)
    output = Path(output).resolve(); output.mkdir(parents=True, exist_ok=False)
    selected = [dict(c, parent_index=i) for i,c in enumerate(parent['cases']) if c['condition']!='native_clean']
    inputs = {}
    for spec in selected:
        case = parent_path.parent/'runs'/spec['id']; completion = read_json(case/'completion.json')
        assert completion['status']=='completed'
        assert all(sha256(case/name)==digest for name,digest in completion['artifacts'].items())
        inputs[spec['id']] = dict(completion_sha256=sha256(case/'completion.json'), **completion['artifacts'])
    manifest = dict(config=config, config_sha256=sha256(config_path), parent_manifest_sha256=sha256(parent_path),
                    parent_audit_sha256=sha256(audit_path), parent=parent, parent_inputs=inputs,
                    cases=selected, code=code_version())
    write_json(output/'manifest.json',manifest); snapshot_package(output/'code')


def run(manifest_path, shard, shards):
    import torch
    from .data import load_episode
    from .iws import IWSAdapter
    manifest_path = Path(manifest_path).resolve(); root=manifest_path.parent
    manifest=read_json(manifest_path)
    assert code_version()['package_sha256']==manifest['code']['package_sha256']
    parent_root=(ROOT/manifest['config']['parent_manifest']).parent
    assert sha256(parent_root/'manifest.json')==manifest['parent_manifest_sha256']
    adapter=IWSAdapter('pusht'); parent=manifest['parent']
    assert adapter.metadata['checkpoint_sha256']==parent['models']['checkpoints/best.ckpt']
    assert adapter.metadata['config_sha256']==parent['models']['.hydra/config.yaml']
    selected=[c for c in manifest['cases'] if c['parent_index']%shards==shard]
    completed=[];worker=root/f'worker_{shard}of{shards}.json'
    for spec in selected:
        target=root/'runs'/spec['id'];target.mkdir(parents=True,exist_ok=False)
        write_json(target/'status.json',dict(status='running',spec=spec,**runtime()))
        try:
            ep=load_episode('pusht',spec['episode']);n=spec['frames']
            assert ep.metadata==parent['sources'][str(spec['episode'])]
            source=parent_root/'runs'/spec['id'];inputs=manifest['parent_inputs'][spec['id']]
            assert sha256(source/'observed_rgb.npy')==inputs['observed_rgb.npy']
            observed=np.load(source/'observed_rgb.npy')
            assert np.array_equal(observed,np.stack([mask_image(im,spec['bounds_y']) for im in ep.rgb[:n]]))
            counts=dict(adapter.counts);torch.cuda.synchronize();started=time.perf_counter()
            current,persistence,latents=codec_sequences(adapter,observed,manifest['config']['seed'])
            torch.cuda.synchronize();elapsed=time.perf_counter()-started
            assert current.shape==(n,128,128,3) and persistence.shape==(n-1,128,128,3)
            assert np.isfinite(current).all() and np.isfinite(persistence).all() and np.isfinite(latents).all()
            np.save(target/'current_AE.npy',current);np.save(target/'previous_AE.npy',persistence)
            np.savez_compressed(target/'latents.npz',latents=latents,current_source_frame_ids=np.arange(n),
                                persistence_target_frame_ids=np.arange(1,n),persistence_input_frame_ids=np.arange(n-1),
                                source_timestamps=ep.timestamps[:n])
            operations={k:adapter.counts[k]-counts.get(k,0) for k in adapter.counts}
            assert operations['encoder']==n and operations['decoder']==3*(2*n-1)
            assert operations.get('dynamics',0)==0
            write_json(target/'run.json',dict(spec=spec,model=adapter.metadata,source=ep.metadata,code=manifest['code'],
                       operation_counts=operations,elapsed_seconds=elapsed,seed=manifest['config']['seed'],
                       current_AE='Privileged: encode real masked RGB(t), decode with RNG(seed,t,decoder). No dynamics.',
                       persistence='Encode only RGB(t-1), decode cached previous latent with RNG(seed,t,decoder); no action or dynamics.',**runtime()))
            write_json(target/'completion.json',dict(status='completed',artifacts={name:sha256(target/name)
                       for name in ['current_AE.npy','previous_AE.npy','latents.npz','run.json']}))
            write_json(target/'status.json',dict(status='completed',spec=spec,**runtime()))
        except Exception as error:
            write_json(target/'status.json',dict(status='failed',error=str(error),spec=spec,**runtime()));raise
        completed.append(spec['id']);write_json(worker,dict(status='running',completed=completed,planned=len(selected),**runtime()))
        print('COMPLETED CODEC',spec['id'],elapsed,operations,flush=True)
    write_json(worker,dict(status='completed',completed=completed,planned=len(selected),**runtime()))


def analyze(manifest_path, output, ffmpeg):
    from .data import load_episode
    manifest_path=Path(manifest_path).resolve();root=manifest_path.parent;manifest=read_json(manifest_path)
    parent_root=(ROOT/manifest['config']['parent_manifest']).parent
    output=Path(output);output.mkdir(parents=True,exist_ok=False);rows=[];videos=[]
    for spec in manifest['cases']:
        target=root/'runs'/spec['id'];complete=read_json(target/'completion.json')
        assert complete['status']=='completed' and all(sha256(target/n)==h for n,h in complete['artifacts'].items())
        n=spec['frames'];ep=load_episode('pusht',spec['episode']);truth=ep.rgb[1:n].astype(float)/255
        source=parent_root/'runs'/spec['id'];observed=np.load(source/'observed_rgb.npy')
        assert sha256(source/'predicted_rgb.npy')==manifest['parent_inputs'][spec['id']]['predicted_rgb.npy']
        values=dict(current_AE_privileged=np.load(target/'current_AE.npy')[1:],
                    previous_AE_persistence=np.load(target/'previous_AE.npy'),
                    raw_previous_persistence=observed[:-1].astype(float)/255,
                    IWS_P1_cached=np.load(source/'predicted_rgb.npy')[1:])
        mask=np.zeros((128,128),bool)
        if spec['bounds_y']:mask[slice(*spec['bounds_y'])]=True
        diagnostics=dict(source_frame_ids=np.arange(1,n))
        clean_id=f"episode{spec['episode']}_p1_clean";clean=root/'runs'/clean_id
        clean_values=dict(current_AE_privileged=np.load(clean/'current_AE.npy')[1:],
                          previous_AE_persistence=np.load(clean/'previous_AE.npy'),
                          raw_previous_persistence=ep.rgb[:n-1].astype(float)/255,
                          IWS_P1_cached=np.load(parent_root/'runs'/clean_id/'predicted_rgb.npy')[1:])
        for method,images in values.items():
            assert images.shape==truth.shape and np.isfinite(images).all()
            error=(images.astype(float)-truth)**2;outside=error[:,~mask].mean((1,2))
            matched=((clean_values[method].astype(float)-truth)**2)[:,~mask].mean((1,2))
            observed_error=((images.astype(float)-observed[1:].astype(float)/255)**2).mean((1,2,3))
            diagnostics[method+'_outside_mse']=outside;diagnostics[method+'_matched_clean_outside_mse']=matched
            diagnostics[method+'_observed_target_mse']=observed_error
            rows.append(dict(id=spec['id'],episode=spec['episode'],condition=spec['condition'],method=method,
                             frames=n-1,bounds_y=spec['bounds_y'],outside_mse=float(outside.mean()),
                             matched_clean_outside_mse=float(matched.mean()),outside_ratio=float(outside.mean()/matched.mean()),
                             clean_all_mse=float(error.mean()),observed_target_mse=float(observed_error.mean()),
                             privileged=method=='current_AE_privileged'))
        np.savez_compressed(output/(spec['id']+'_diagnostics.npz'),**diagnostics)
        panels=[observed[1:]]+[np.clip(values[m]*255,0,255).astype(np.uint8) for m in
               ['current_AE_privileged','previous_AE_persistence','IWS_P1_cached']]
        name=spec['id']+'.mp4'
        movie(output/name,panels,['Observed RGB(t)','AE(t): PRIVILEGED / no dynamics','AE(t-1): persistence / no dynamics','IWS P1 prediction(t)'],
              np.arange(1,n),ep.timestamps[1:n],10,ffmpeg,f"{spec['id']} / seed0 / AE and P1 use same target-frame decoder RNG")
        videos.append(dict(video=name,sha256=sha256(output/name),frames=n-1))
    write_json(output/'report.json',dict(status='completed_codec_diagnostics',rows=rows,videos=videos,
               manifest_sha256=sha256(manifest_path),independent_development_sources=2,sampling_seeds=[0],
               scope=manifest['config']['scope'],analysis_code_sha256=sha256(__file__)))


def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('mode',choices=['plan','run','analyze'])
    p.add_argument('--config');p.add_argument('--manifest');p.add_argument('--output');p.add_argument('--ffmpeg')
    p.add_argument('--shard',type=int,default=0);p.add_argument('--shards',type=int,default=1);a=p.parse_args()
    if a.mode=='plan':plan(a.config,a.output)
    elif a.mode=='run':run(a.manifest,a.shard,a.shards)
    else:analyze(a.manifest,a.output,a.ffmpeg)


if __name__=='__main__':main()
