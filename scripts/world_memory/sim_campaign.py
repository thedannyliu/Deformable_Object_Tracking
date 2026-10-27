"""Paired checkpoint forecasting with explicit development/test phase selection."""
from pathlib import Path
import gc
import torch

from .core import read_json,write_json,code_version
from .forecast import cache_forecasts


def forecast_pair(training_manifest,dataset_manifest,output,kind,seed,phase):
    training=read_json(training_manifest)
    root=Path(training_manifest).parent
    lengths=[0,18] if phase=='development' else [0,4,5,9,10,18,20,36,40]
    splits=[('train',64),('val',None)] if phase=='development' else [('test',None)]
    for condition in ['clean','occlusion']:
        model=root/kind/f'seed{seed}'/condition/'attempt01'
        status=read_json(model/'status.json')
        assert status['status']=='completed' and status['steps']==3000
        for split,limit in splits:
            cache_forecasts(dataset_manifest,model/'final.ckpt',output,kind,condition,seed,[split],lengths,limit)
            gc.collect();torch.cuda.empty_cache()
    write_json(Path(output)/f'pair_{kind}_seed{seed}_{phase}.json',dict(status='completed',kind=kind,seed=seed,
               phase=phase,lengths=lengths,splits=splits,training_manifest=str(training_manifest),
               training_specification=training.get('specification_hash'),code=code_version()))
