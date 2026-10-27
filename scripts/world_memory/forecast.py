"""History-conditioned native simulation forecasts with reference isolation."""
from dataclasses import dataclass
from pathlib import Path
import time

import numpy as np
import torch

from .core import code_version,read_json,runtime,sha256,write_json
from .iws import IWSAdapter


@dataclass(frozen=True)
class ForecastInputs:
    rgb_prefix: np.ndarray
    controls: np.ndarray
    prefix_frames: np.ndarray


def read_forecast_inputs(source,length):
    with np.load(Path(source)/'episode.npz') as data:
        prefix=data['rgb_clean'][:32].copy()
        robot=data['robot_actions'][:96].copy()
    controls=np.concatenate([robot,np.zeros((len(robot),1))],axis=1).astype(np.float32)
    controls[32:32+length,-1]=1
    return ForecastInputs(prefix,controls,np.arange(32))


def native_forecast(adapter,inputs,*,sampling_seed=0,end=96,intervention=None):
    assert inputs.rgb_prefix.shape==(32,128,128,3)
    assert np.array_equal(inputs.prefix_frames,np.arange(32))
    bank=torch.stack([adapter.encode(image)[0] for image in inputs.rgb_prefix[-9:]])[None]
    predictions=[];banks={31:bank.detach().cpu().numpy()}
    for frame in range(32,end):
        bank=bank[:,-9:]
        if intervention:bank=intervention(bank,frame)
        first=frame-bank.shape[1]
        z=adapter.step(bank,inputs.controls[first:frame+1],sampling_seed,frame)
        predictions.append(z[0,0].detach().cpu().numpy())
        bank=torch.cat([bank,z],dim=1)[:,-9:]
        if frame in [35,40,49,50,71]:banks[frame]=bank.detach().cpu().numpy()
    return np.asarray(predictions),banks


def cache_forecasts(dataset_manifest,checkpoint,output,kind,condition,training_seed,splits,lengths,
                    source_limit=None,sampling_seed=0):
    manifest=read_json(dataset_manifest)
    selected=[]
    for split in splits:
        values=[s for s in manifest['sources'] if s['split']==split and s['kind']==kind]
        selected.extend(values[:source_limit] if source_limit else values)
    adapter=IWSAdapter(f'sim_{kind}_{condition}',checkpoint=checkpoint)
    model_hash=sha256(checkpoint)
    output=Path(output)/kind/condition/f'trainseed{training_seed}'/f'sampling{sampling_seed}'
    output.mkdir(parents=True,exist_ok=True)
    completed=[]
    for source in selected:
        for length in lengths:
            target=output/source['split']/source['regime']/f'seed{source["seed"]}'/f'L{length}'
            if (target/'completion.json').exists():
                record=read_json(target/'completion.json')
                assert record['model_sha256']==model_hash
                assert all(sha256(target/n)==v for n,v in record['artifacts'].items())
                completed.append(str(target));continue
            target.mkdir(parents=True,exist_ok=False)
            try:
                inputs=read_forecast_inputs(source['output'],length)
                before=dict(adapter.counts);torch.cuda.synchronize();started=time.perf_counter()
                z,banks=native_forecast(adapter,inputs,sampling_seed=sampling_seed)
                images=np.stack([np.clip(adapter.decode(torch.from_numpy(value)[None,None].to(adapter.device),sampling_seed,frame)*255,0,255).astype(np.uint8)
                                 for value,frame in zip(z,range(32,96))])
                torch.cuda.synchronize();elapsed=time.perf_counter()-started
                np.savez_compressed(target/'predictions.npz',latents=z,rgb=images,source_frame_ids=np.arange(32,96))
                np.savez_compressed(target/'banks.npz',**{f'frame{t}':v for t,v in banks.items()})
                # Reference is opened only after all predictions have been saved.
                with np.load(Path(source['output'])/'episode.npz') as data:
                    np.savez_compressed(target/'reference.npz',xyz=data['material_positions_3d'][32:96],
                                        visible_clean=data['point_visible_clean'][32:96],
                                        visibility_known=data['visibility_known'][32:96],
                                        source_frame_ids=np.arange(32,96))
                write_json(target/'run.json',dict(source=source,length=length,training_seed=training_seed,sampling_seed=sampling_seed,
                           model=adapter.metadata,code=code_version(),runtime=runtime(),
                           temporal_protocol='observed_visible_history0..31; native prediction32..95; no future RGB/state',
                           actual_direct_prefix_frames=list(range(23,32)),elapsed_seconds=elapsed,
                           operation_counts={k:adapter.counts[k]-before.get(k,0) for k in adapter.counts}))
                artifacts={name:sha256(target/name) for name in ['predictions.npz','banks.npz','reference.npz','run.json']}
                write_json(target/'completion.json',dict(status='completed',model_sha256=model_hash,artifacts=artifacts))
            except Exception as error:
                write_json(target/'failure.json',dict(error=str(error),source=source,length=length,**runtime()))
                raise
            completed.append(str(target))
        write_json(output/f'worker_{"_".join(splits)}.json',dict(status='running',completed=len(completed),planned=len(selected)*len(lengths)))
        print(f'FORECAST {kind} {condition} seed{training_seed} {source["split"]}/{source["seed"]}',flush=True)
    write_json(output/f'worker_{"_".join(splits)}.json',dict(status='completed',completed=len(completed),planned=len(selected)*len(lengths)))
