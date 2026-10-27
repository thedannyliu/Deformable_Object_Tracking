"""Reproducible native replay and engineering audits before research campaigns."""
from dataclasses import replace
from pathlib import Path
import time

import numpy as np
import torch

from .core import code_version, runtime, sha256, write_json
from .data import load_episode
from .evaluate import comparison_video, observation_metrics
from .iws import IWSAdapter, random_stream


def trajectory(adapter, episode, *, steps, history=9, seed=0, decode=True,display_transform=None):
    if not 1 <= history <= adapter.context or steps >= len(episode.rgb):
        raise ValueError('Invalid history/horizon')
    counts_before = dict(adapter.counts)
    torch.cuda.reset_peak_memory_stats()
    torch.cuda.synchronize()
    started = time.perf_counter()
    initial = adapter.encode(episode.rgb[0])[:,None]
    bank = initial
    latents = [initial[0,0].detach().cpu().numpy()]
    rgb = []
    traces = []
    if decode:
        image=adapter.decode(initial[:,0],seed,0)
        rgb.append(display_transform(image,0) if display_transform else image)
    for frame in range(1, steps+1):
        bank = bank[:,-history:]
        first = frame-bank.shape[1]
        actions = episode.conditioning[first:frame+1]
        result = adapter.step(bank,actions,seed,frame)
        bank = torch.cat([bank,result],dim=1)[:,-history:]
        latents.append(result[0,0].detach().cpu().numpy())
        if decode:
            image=adapter.decode(result[:,0],seed,frame)
            rgb.append(display_transform(image,frame) if display_transform else image)
        traces.append({'prediction_frame':frame,'history_frames':list(range(first,frame)),
                       'conditioning_frames':list(range(first,frame+1))})
    torch.cuda.synchronize()
    elapsed=time.perf_counter()-started
    metadata={'seed':seed,'history':history,'steps':steps,'timing_scope':'encode + dynamics + optional decode + device transfers; excludes load/save',
              'core_pipeline_seconds':elapsed,'seconds_per_step':elapsed/steps,
              'peak_allocated_bytes':torch.cuda.max_memory_allocated(),
              'operation_counts':{k:adapter.counts[k]-counts_before.get(k,0) for k in adapter.counts},
              'timeline':traces,'temporal_protocol':'native_autoregressive_from_frame0',
              'observed_rgb_frames':[0],'conditioning_kind':episode.metadata['conditioning_kind']}
    return np.asarray(latents),np.asarray(rgb) if decode else None,metadata


def save_run(root, adapter, episode, latents, rgb, record):
    root=Path(root)
    root.mkdir(parents=True,exist_ok=False)
    frame_ids=np.arange(len(latents))
    np.savez_compressed(root/'predictions.npz',latents=latents,source_frame_ids=frame_ids)
    artifacts={'predictions.npz':sha256(root/'predictions.npz')}
    if rgb is not None:
        np.save(root/'predicted_rgb.npy',rgb)
        artifacts['predicted_rgb.npy']=sha256(root/'predicted_rgb.npy')
        score=observation_metrics(rgb[1:],episode.rgb[1:len(rgb)])
        write_json(root/'metrics.json',score)
        comparison_video(root/'comparison.mp4',rgb,episode.rgb[:len(rgb)],frame_ids)
    write_json(root/'run.json',dict(status='completed',model=adapter.metadata,source=episode.metadata,
                                  code=code_version(),runtime=runtime(),run=record,artifacts=artifacts))


def replay(args):
    episode=load_episode(args.task,args.episode)
    adapter=IWSAdapter(args.task)
    latents,rgb,record=trajectory(adapter,episode,steps=args.steps,history=args.history,seed=args.seed,decode=not args.no_decode)
    save_run(args.output,adapter,episode,latents,rgb,record)
    print(f'COMPLETED {args.output}',flush=True)


def audit(args):
    root=Path(args.output)
    root.mkdir(parents=True,exist_ok=False)
    write_json(root/'status.json',{'status':'running','task':args.task,**runtime()})
    try:
        episode=load_episode(args.task,0)
        adapter=IWSAdapter(args.task)
        runs=[]
        for repeat in range(2):
            latents,rgb,record=trajectory(adapter,episode,steps=64,seed=0)
            save_run(root/f'repeat{repeat}',adapter,episode,latents,rgb,record)
            runs.append((latents,rgb,record))
        latent_delta=float(np.max(np.abs(runs[0][0]-runs[1][0])))
        rgb_delta=float(np.max(np.abs(runs[0][1]-runs[1][1])))
        assert latent_delta<1e-5 and rgb_delta<1e-5
        plain=trajectory(adapter,episode,steps=4,seed=0,decode=False)[0]
        assert np.max(np.abs(plain-runs[0][0][:5]))<1e-5,'Decoder RNG changed dynamics'
        future=episode.rgb.copy();future[5:]=255-future[5:]
        changed=trajectory(adapter,replace(episode,rgb=future),steps=4,seed=0,decode=False)[0]
        assert np.max(np.abs(changed-plain))<1e-5,'Future RGB changed prefix'
        future_actions=episode.conditioning.copy();future_actions[5:]+=.03
        changed=trajectory(adapter,replace(episode,conditioning=future_actions),steps=4,seed=0,decode=False)[0]
        assert np.max(np.abs(changed-plain))<1e-5,'Future actions changed prefix'
        history=torch.from_numpy(runs[0][0][21:31]).to(adapter.device)[None]
        first=adapter.step(history,episode.conditioning[21:32],0,31)
        cropped=adapter.step(history[:,1:],episode.conditioning[22:32],0,31)
        slice_delta=float((first-cropped).abs().max())
        assert slice_delta<1e-5,'Effective nine-history equivalence failed'
        action=adapter.normalized_actions(episode.conditioning[22:32])
        with random_stream(0,31,'dynamics'):
            original=adapter.model.dynamics_forward(history[:,1:].clone(),action.clone())
        parity=float((original-cropped).abs().max())
        assert parity<1e-5
        assert runs[0][2]['operation_counts'].get('dynamics')==64
        assert runs[0][2]['operation_counts'].get('attention',0)>0
        write_json(root/'audit.json',dict(status='passed',task=args.task,repeat_latent_max_error=latent_delta,
                   repeat_rgb_max_error=rgb_delta,upstream_forward_max_error=parity,
                   ten_buffer_vs_nine_effective_max_error=slice_delta,decoder_rng_isolated=True,
                   future_rgb_prefix_unchanged=True,future_actions_prefix_unchanged=True,
                   effective_history=adapter.context,operation_counts=runs[0][2]['operation_counts'],
                   scope='Runtime replay/operation audit. FK/crop and scientific metrics require separate data checks.'))
        write_json(root/'status.json',{'status':'completed','task':args.task,**runtime()})
        print(f'AUDIT PASSED {args.task}',flush=True)
    except Exception as error:
        write_json(root/'status.json',{'status':'failed','task':args.task,'error':str(error),**runtime()})
        raise
