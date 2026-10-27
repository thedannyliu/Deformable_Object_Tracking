"""Frozen, resumable pretrained E1/E2 campaigns with paired noise and inputs."""
from __future__ import annotations

from pathlib import Path
import time

import numpy as np
import torch

from .core import ROOT, code_version, read_json, runtime, sha256, snapshot_package, specification_hash, write_json
from .acquire import TASKS
from .data import load_episode
from .evaluate import comparison_video, observation_metrics
from .iws import IWSAdapter, random_stream


def plan(config_path, output):
    output=Path(output).resolve()
    output.mkdir(parents=True,exist_ok=False)
    config=read_json(config_path)
    runs=[]
    for task in config['tasks']:
        for ep in config['episodes']:
            for seed in config['sampling_seeds']:
                for history in config['history_lengths']:
                    runs.append(dict(stage='E1a',task=task,episode=ep,seed=seed,history=history,condition=f'history{history}'))
                if ep in config['occlusion_episodes']:
                    for condition in config['read_interventions']:
                        runs.append(dict(stage='E1b',task=task,episode=ep,seed=seed,history=9,condition=condition))
                    runs.append(dict(stage='E2',task=task,episode=ep,seed=seed,history=9,condition='observed_clean',length=0))
                    for location in ['object','background']:
                        for length in config['occlusion_lengths']:
                            runs.append(dict(stage='E2',task=task,episode=ep,seed=seed,history=9,condition=f'observed_{location}',length=length))
    for run in runs:
        run['id']=f"{run['stage']}/{run['task']}/episode{run['episode']}/seed{run['seed']}/{run['condition']}"+(f"_L{run['length']}" if 'length' in run else '')
    sources={}
    for task in config['tasks']:
        for ep in config['episodes']:
            episode=load_episode(task,ep)
            sources[f'{task}/{ep}']=episode.metadata
    models={task:{'checkpoint_sha256':sha256(ROOT/f'checkpoints/iws/{TASKS[task]}/checkpoints/best.ckpt'),
                  'config_sha256':sha256(ROOT/f'checkpoints/iws/{TASKS[task]}/.hydra/config.yaml')}
            for task in config['tasks']}
    manifest={'protocol':config['protocol'],'config':config,'runs':runs,'sources':sources,'models':models,'code':code_version()}
    manifest['specification_sha256']=specification_hash(manifest)
    write_json(output/'manifest.json',manifest)
    snapshot_package(output/'code')
    print({stage:sum(r['stage']==stage for r in runs) for stage in ['E1a','E1b','E2']},flush=True)


def prefix(adapter, episode, seed, end):
    bank=adapter.encode(episode.rgb[0])[:,None]
    for frame in range(1,end):
        bank=bank[:,-9:]
        first=frame-bank.shape[1]
        result=adapter.step(bank,episode.conditioning[first:frame+1],seed,frame)
        bank=torch.cat([bank,result],dim=1)[:,-9:]
    return bank


def apply_read_intervention(bank, condition, count, seed, frame):
    value=bank.clone()
    original=value[:,:count].clone()
    if condition=='older_repeat':
        value[:,:count]=value[:,-1:]
    elif condition=='older_noise':
        replacement=value[:,-1:].expand_as(original)
        desired=(replacement-original).flatten(2).norm(dim=2)
        with random_stream(seed,frame,'read_intervention'):
            noise=torch.randn_like(original)
        noise=noise/(noise.flatten(2).norm(dim=2)[...,None,None,None]+1e-12)
        value[:,:count]=original+noise*desired[...,None,None,None]
        value[:,:count]=value[:,:count]/(value[:,:count].norm(dim=2,keepdim=True)+1e-8)
    elif condition!='sham':
        raise ValueError('Unknown intervention')
    return value, float((value[:,:count]-original).norm())


def execute(manifest_path, task, stages, shard=0, shards=1):
    manifest_path=Path(manifest_path).resolve()
    root=manifest_path.parent
    manifest=read_json(manifest_path)
    if code_version()['package_sha256']!=manifest['code']['package_sha256']:
        raise ValueError('Execute from the frozen code snapshot; source changed')
    config=manifest['config'];start=config['forecast_start'];end=config['forecast_end_exclusive']
    chosen=[r for r in manifest['runs'] if r['task']==task and r['stage'] in stages and (r['episode']*len(config['sampling_seeds'])+r['seed'])%shards==shard]
    chosen.sort(key=lambda r:(['E1a','E1b','E2'].index(r['stage']),r['episode'],r['seed'],r['condition']))
    if not chosen:
        raise ValueError('Empty campaign shard')
    adapter=IWSAdapter(task)
    if any(adapter.metadata[k]!=v for k,v in manifest['models'][task].items()):
        raise ValueError('Checkpoint/config changed since manifest freezing')
    cache={}
    worker=root/f'worker_{task}_{shard}of{shards}_{"_".join(stages)}.json'
    completed=[]
    for spec in chosen:
        target=root/'runs'/spec['id']
        signature=specification_hash({'manifest':manifest['specification_sha256'],'run':spec})
        if (target/'completion.json').exists():
            old=read_json(target/'completion.json')
            if old['signature']!=signature or any(sha256(target/n)!=v for n,v in old['artifacts'].items()):
                raise ValueError('Cached run changed')
            completed.append(spec['id'])
            continue
        if target.exists():
            raise ValueError(f'Incomplete attempt retained; choose a fresh campaign or reconcile {target}')
        target.mkdir(parents=True)
        write_json(target/'status.json',dict(status='running',spec=spec,**runtime()))
        try:
            key=(spec['episode'],spec['seed'])
            if key not in cache:
                episode=load_episode(task,spec['episode'])
                if episode.metadata!=manifest['sources'][f'{task}/{spec["episode"]}']:
                    raise ValueError('Source metadata changed')
                cache[key]=(episode,prefix(adapter,episode,spec['seed'],start))
            episode,initial=cache[key]
            counts=dict(adapter.counts);torch.cuda.synchronize();began=time.perf_counter()
            bank=initial.clone()[:,-spec['history']:]
            frames=range(start,start+1) if spec['stage']=='E1b' else range(start,end)
            intervention_norm=None
            if spec['stage']=='E1b':
                bank,intervention_norm=apply_read_intervention(bank,spec['condition'],config['read_slots'],spec['seed'],start)
            predicted=[];latent=[];source_frames=[]
            for frame in frames:
                bank=bank[:,-spec['history']:]
                first=frame-bank.shape[1]
                z=adapter.step(bank,episode.conditioning[first:frame+1],spec['seed'],frame)
                predicted.append(adapter.decode(z[:,0],spec['seed'],frame))
                latent.append(z[0,0].detach().cpu().numpy());source_frames.append(frame)
                update=z
                if spec['stage']=='E2':
                    # Prediction is saved before arrival of the observation at t.
                    image=np.array(episode.rgb[frame],copy=True)
                    if start<=frame<start+spec['length'] and spec['condition']!='observed_clean':
                        location=spec['condition'].removeprefix('observed_')
                        x0,y0,x1,y1=config['rectangles_xyxy'][task][location]
                        image[y0:y1,x0:x1]=config['mask_value']
                    update=adapter.encode(image)[:,None]
                bank=torch.cat([bank,update],dim=1)[:,-spec['history']:]
            torch.cuda.synchronize()
            elapsed=time.perf_counter()-began
            predicted=np.asarray(predicted);source_frames=np.asarray(source_frames)
            np.savez_compressed(target/'predictions.npz',latents=np.asarray(latent),source_frame_ids=source_frames)
            np.save(target/'predicted_rgb.npy',predicted)
            scores=observation_metrics(predicted,episode.rgb[source_frames])
            if spec['stage']=='E2' and spec['length']:
                reveal=start+spec['length']
                scores['first_reveal_frame']=reveal
                scores['first_reveal_mse']=scores['per_frame_mse'][reveal-start]
                scores['first_reveal_scored_before_injection']=True
            write_json(target/'metrics.json',scores)
            comparison_video(target/'comparison.mp4',predicted,episode.rgb[source_frames],source_frames)
            write_json(target/'run.json',dict(spec=spec,signature=signature,model=adapter.metadata,
                       source=episode.metadata,code=manifest['code'],runtime=runtime(),
                       prefix='native frame0 initialization; generated frames1..31; no future RGB',
                       temporal_protocol='prediction_then_observation_injection' if spec['stage']=='E2' else 'native_autoregressive',
                       intervention_l2=intervention_norm,elapsed_seconds=elapsed,
                       operation_counts={k:adapter.counts[k]-counts.get(k,0) for k in adapter.counts}))
            artifacts={n:sha256(target/n) for n in ['predictions.npz','predicted_rgb.npy','metrics.json','run.json','comparison.mp4']}
            write_json(target/'completion.json',dict(status='completed',signature=signature,artifacts=artifacts))
            write_json(target/'status.json',dict(status='completed',spec=spec,**runtime()))
        except Exception as error:
            write_json(target/'status.json',dict(status='failed',spec=spec,error=str(error),**runtime()))
            raise
        completed.append(spec['id'])
        write_json(worker,dict(status='running',planned=len(chosen),completed=completed,**runtime()))
        print(f"COMPLETED {spec['id']} mse={scores['mse']:.6f}",flush=True)
    write_json(worker,dict(status='completed',planned=len(chosen),completed=completed,**runtime()))
