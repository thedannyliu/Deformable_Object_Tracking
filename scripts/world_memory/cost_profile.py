"""Matched-device generation/readout latency and inference VRAM on one validation case."""
from pathlib import Path
import gc,hashlib,time
import numpy as np
import torch
from .core import ROOT,read_json,write_json,sha256,code_version,runtime
from .iws import IWSAdapter
from .forecast import read_forecast_inputs,native_forecast
from .memory import load_memory
from .memory_evaluate import memory_forecast
from .generated_probes import GeneratedProbe
from .probes import ordered_bank_features


def profile(config_path,output,kind):
    config=read_json(config_path);setting=config['cohorts'][kind];root=ROOT/config['output']
    sources=[s for s in read_json(ROOT/setting['dataset_manifest'])['sources'] if s['kind']==kind and s['split']=='val' and s['regime']=='moving']
    source=min(sources,key=lambda s:s['seed']);folder=Path(source['output']);metadata=read_json(folder/'metadata.json')
    assert sha256(folder/'episode.npz')==metadata['episode_sha256']
    output=Path(output)/kind;output.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter();inputs=read_forecast_inputs(folder,18);input_seconds=time.perf_counter()-started
    checkpoint=ROOT/setting['training_manifest'].rsplit('/',1)[0]/kind/'seed0/occlusion/attempt01/final.ckpt'
    rows=[];models=[]
    for method in ['native_bank','ff','gru','slots']:
        gc.collect();torch.cuda.empty_cache();start=time.perf_counter()
        adapter=IWSAdapter(f'sim_{kind}_occlusion',checkpoint=checkpoint)
        memory=None;probe=None;updates=[0]
        if method=='native_bank':
            readout=root/'e4/generated_probes'/kind/'seed0/occlusion/probes.pt';probe=GeneratedProbe(readout)
        else:
            readout=root/'e6/models'/kind/f'seed0/{method}/memory.pt';memory,payload=load_memory(readout)
            def count(module,args,result):updates[0]+=1
            memory.register_forward_hook(count)
        torch.cuda.synchronize();load_seconds=time.perf_counter()-start
        models.append(dict(method=method,adapter=adapter.metadata,readout_path=str(readout),readout_sha256=sha256(readout),
                           model_load_seconds=load_seconds,readout_parameters=sum(p.numel() for p in memory.parameters()) if memory else None))
        digest=None
        for repeat in [-1,0,1,2]: # first full run is warmup; three timed repeats use identical sampling0
            before=dict(adapter.counts);before_updates=updates[0];torch.cuda.reset_peak_memory_stats()
            resident=torch.cuda.memory_allocated();torch.cuda.synchronize();begin=time.perf_counter()
            if memory is None:z,banks=native_forecast(adapter,inputs);head=None
            else:z,head=memory_forecast(adapter,memory,inputs)
            torch.cuda.synchronize();forecast_seconds=time.perf_counter()-begin;start=time.perf_counter()
            rgb=np.stack([np.clip(adapter.decode(torch.from_numpy(value)[None].to(adapter.device),0,frame)*255,0,255).astype(np.uint8)
                          for value,frame in zip(z,range(32,96))])
            torch.cuda.synchronize();render_seconds=time.perf_counter()-start;start=time.perf_counter()
            if probe:head=probe.predict('bank',ordered_bank_features(np.concatenate([banks[31][0],z]))[9:])
            readout_seconds=time.perf_counter()-start
            total_seconds=time.perf_counter()-begin
            ops={key:adapter.counts[key]-before.get(key,0) for key in adapter.counts}
            assert ops==dict(encoder=9 if memory is None else 32,dynamics=64,attention=704,decoder=192)
            assert updates[0]-before_updates==(0 if memory is None else 96)
            prediction_hash=hashlib.sha256(z.tobytes()+head.tobytes()+rgb.tobytes()).hexdigest()
            if digest is None:digest=prediction_hash
            assert digest==prediction_hash,'Timing repetitions changed fixed-noise predictions'
            if repeat>=0:
                rows.append(dict(kind=kind,method=method,repeat=repeat,core_forecast_seconds=forecast_seconds,
                    render_seconds=render_seconds,cpu_readout_seconds=readout_seconds,inference_total_seconds=total_seconds,
                    seconds_per_new_frame=total_seconds/64,resident_allocated_bytes=resident,
                    peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved(),
                    native_operations=ops,memory_updates=updates[0]-before_updates,prediction_sha256=prediction_hash))
            del z,head,rgb
        del adapter,memory,probe;gc.collect();torch.cuda.empty_cache()
    write_json(output/'report.json',dict(status='passed',kind=kind,validation_source=source,source_sha256=metadata['episode_sha256'],
               input_prepare_seconds=input_seconds,sampling_seed=0,training_seed=0,length=18,warmup_repetitions=1,timed_repetitions=3,
               models=models,rows=rows,code=code_version(),**runtime(),
               timing_scope='GPU synchronized after forecast and rendering; CPU readout included in total; excludes model/input load, file writing and GT evaluation. Native bank readout on CPU; memory state heads in core forecast. Resident model included in VRAM peak.',
               interpretation='Engineering cost on one predetermined validation moving source, one GPU class per job. Three repeated timings are not three independent sources or sampling seeds; no accuracy/speed significance claim. FP32 math SDPA, TF32disabled; all native attention executed.'))
