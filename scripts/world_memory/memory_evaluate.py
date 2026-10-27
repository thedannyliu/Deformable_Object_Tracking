"""Closed-loop memory interventions with native dynamics and fixed physical identities."""
from pathlib import Path
from collections import Counter
import time
import numpy as np
import torch

from .core import code_version,read_json,sha256,write_json,runtime
from .forecast import read_forecast_inputs
from .iws import IWSAdapter
from .memory import load_memory
from .state_evaluate import position_errors
from .sim_evaluate import color_mask


@torch.no_grad()
def memory_forecast(adapter,memory,inputs):
    state=None;prefix=[]
    controls=torch.from_numpy(inputs.controls).to(adapter.device)
    for frame,image in enumerate(inputs.rgb_prefix):
        z=adapter.encode(image);prefix.append(z)
        _,_,state=memory(memory.features(z,controls[frame:frame+1])[:,None],state)
    bank=torch.stack(prefix[-9:],dim=1);latents=[];heads=[]
    for frame in range(32,96):
        base=adapter.step(bank,inputs.controls[frame-9:frame+1],0,frame)
        residual,head,state=memory(memory.features(base[:,0],controls[frame:frame+1])[:,None],state)
        z=base+residual
        if not torch.isfinite(z).all():raise RuntimeError('Nonfinite closed-loop residual latent')
        bank=torch.cat([bank,z],dim=1)[:,-9:]
        latents.append(z[0,0].cpu().numpy());heads.append(head[0,0].cpu().numpy())
    return np.asarray(latents),np.asarray(heads)


def evaluate_memory(manifest_path,checkpoint,memory_checkpoint,output,kind,seed,split,lengths,source_limit=None):
    manifest=read_json(manifest_path)
    sources=[s for s in manifest['sources'] if s['kind']==kind and s['split']==split]
    if source_limit:sources=sources[:source_limit]
    memory,payload=load_memory(memory_checkpoint)
    memory_counts=Counter()
    def count_memory(module,args,result):memory_counts['forward']+=1
    memory.register_forward_hook(count_memory)
    assert payload['kind']==kind and payload['seed']==seed
    method=payload['method'];scale=payload['scale']
    adapter=IWSAdapter(f'sim_{kind}_occlusion',checkpoint=checkpoint)
    model_hash=sha256(checkpoint);memory_hash=sha256(memory_checkpoint)
    output=Path(output)/kind/f'seed{seed}'/method/split;output.mkdir(parents=True,exist_ok=True)
    rows=[]
    for source in sources:
        for length in lengths:
            target=output/source['regime']/f'seed{source["seed"]}'/f'L{length}'
            if (target/'completion.json').exists():
                record=read_json(target/'completion.json')
                assert record['model_sha256']==model_hash and record['memory_sha256']==memory_hash
                assert all(sha256(target/n)==v for n,v in record['artifacts'].items())
                rows.extend(read_json(target/'scores.json')['rows']);continue
            target.mkdir(parents=True,exist_ok=False)
            inputs=read_forecast_inputs(source['output'],length);before=dict(adapter.counts);memory_before=memory_counts['forward']
            torch.cuda.synchronize();started=time.perf_counter()
            z,heads=memory_forecast(adapter,memory,inputs)
            rgb=np.stack([np.clip(adapter.decode(torch.from_numpy(value)[None].to(adapter.device),0,frame)*255,0,255).astype(np.uint8)
                          for value,frame in zip(z,range(32,96))])
            torch.cuda.synchronize();elapsed=time.perf_counter()-started
            xyz=heads[:,:24].reshape(64,8,3)*scale;prob=1/(1+np.exp(-np.clip(heads[:,24:],-80,80)))
            point_ids=read_json(Path(source['output'])/'metadata.json')['point_ids']
            np.savez_compressed(target/'predictions.npz',latents=z,rgb=rgb,xyz=xyz,visible_probability=prob,
                                source_frame_ids=np.arange(32,96),point_ids=np.asarray(point_ids))
            # Open physical targets only after saving predictions.
            with np.load(Path(source['output'])/'episode.npz') as data:
                gt=data['material_positions_3d'][32:96];visible=data['point_visible_clean'][32:96]
                known=data['visibility_known'][32:96];uv=data['projected_points_2d'][32:96]
                actual=data['rgb_clean'][32:96].copy();mask=data['object_mask'][32:96].copy()
            active=np.arange(64)<length
            covered=(uv[:,:,0]>=8)&(uv[:,:,0]<120)&(uv[:,:,1]>=8)&(uv[:,:,1]<120)&active[:,None]
            observed_visible=visible&~covered
            actual[active,8:120,8:120]=127;mask[active,8:120,8:120]=False
            error,finite,scored=position_errors(xyz,gt,scale)
            estimated_mask=color_mask(rgb.astype(float)/255,kind)
            intersection=(estimated_mask&mask).sum((1,2));union=(estimated_mask|mask).sum((1,2))
            iou=np.divide(intersection,union,out=np.ones_like(union,dtype=float),where=union>0)
            windows=dict(all32_95=np.ones(64,bool),early32_35=np.arange(64)<4,
                         boundary36_40=(np.arange(64)>=4)&(np.arange(64)<9),late41_49=(np.arange(64)>=9)&(np.arange(64)<18),
                         fixed50_71=(np.arange(64)>=18)&(np.arange(64)<40),fixed72_95=np.arange(64)>=40,
                         first_unmasked5=(np.arange(64)>=length)&(np.arange(64)<length+5))
            if length:windows['masked']=active
            case_rows=[]
            for window,frames in windows.items():
                selection=np.broadcast_to(frames[:,None],finite.shape);visible_selection=selection&visible&known
                row=dict(kind=kind,method=method,training_seed=seed,regime=source['regime'],physical_seed=source['seed'],
                         source_id=f'{kind}/{source["regime"]}/{source["seed"]}',split=split,length=length,window=window,
                         epe_normalized_clipped=float(scored[selection].mean()),coverage=float(finite[selection].mean()),
                         epe_visible_clean=float(scored[visible_selection].mean()) if visible_selection.any() else None,
                         pck05=float(((error<=.05)&finite)[selection].mean()),
                         visibility_accuracy=float(((prob>=.5)==observed_visible)[selection&known].mean()) if (selection&known).any() else None,
                         rgb_mse=float((((rgb.astype(float)-actual)/255)**2)[frames].mean()),object_iou=float(iou[frames].mean()))
                rows.append(row);case_rows.append(row)
            actual_counts={k:adapter.counts[k]-before.get(k,0) for k in adapter.counts}
            assert actual_counts['encoder']==32 and actual_counts['dynamics']==64 and actual_counts['attention']==704 and actual_counts['decoder']==192
            assert memory_counts['forward']-memory_before==96
            write_json(target/'scores.json',dict(rows=case_rows,source=source,length=length,model=adapter.metadata,
                       memory_checkpoint=str(memory_checkpoint),precision='FP32;TF32disabled',elapsed_seconds=elapsed,
                       native_operation_counts=actual_counts,
                       memory_updates=memory_counts['forward']-memory_before,memory_burn_in_visible_frames=list(range(32)),code=code_version(),**runtime(),
                       supervision='All three methods share train-only XYZ/visibility/latent targets; no GT state initialization',
                       access='Visible0..31 then native64-step closed-loop, corrected latents enter subsequent IWS bank; future RGB/GT excluded'))
            write_json(target/'completion.json',dict(status='completed',model_sha256=model_hash,memory_sha256=memory_hash,
                       artifacts={n:sha256(target/n) for n in ['predictions.npz','scores.json']}))
        print(f'MEMORY FORECAST {kind} {method} seed{seed} {split}/{source["seed"]}',flush=True)
    write_json(output/'report.json',dict(status='completed',kind=kind,method=method,seed=seed,split=split,lengths=lengths,
               independent_sources=len(sources),rows=rows,memory_sha256=memory_hash,model_sha256=model_hash,code=code_version()))
