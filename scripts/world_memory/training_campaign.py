"""Prespecified paired simulation training, with immutable failed attempts."""
import gc
from pathlib import Path

import torch

from .core import ROOT,code_version,read_json,sha256,snapshot_package,specification_hash,write_json,runtime
from .precision_audit import precision_audit
from .training import train


def plan_training(config_path,output):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=False)
    config=read_json(config_path)
    if config.get('retired_reason'):raise ValueError(f'Historical configuration: {config["retired_reason"]}; use its original frozen manifest')
    ae=ROOT/config['autoencoder_checkpoint']
    if sha256(ae)!=config['autoencoder_sha256']:raise ValueError('AE checkpoint changed')
    dataset=ROOT/config['dataset_manifest']
    audit=read_json(ROOT/config.get('dataset_audit','results/world_memory/e3/data_audit/audit.json'))
    assert audit['status']=='passed' and audit['audited']==len(read_json(dataset)['sources'])
    assert audit['manifest_sha256']==sha256(dataset)
    models=[]
    for kind in config['kinds']:
        for seed in config['training_seeds']:
            for condition in config['conditions']:
                models.append(dict(kind=kind,seed=seed,condition=condition,
                                   output=str(output/kind/f'seed{seed}'/condition/'attempt01')))
    manifest=dict(config=config,models=models,code=code_version(),dataset_manifest_sha256=sha256(dataset))
    manifest['specification_sha256']=specification_hash(manifest)
    write_json(output/'manifest.json',manifest)
    snapshot_package(output/'code')
    print(f'PLANNED {len(models)} matched dynamics models',flush=True)


def train_pair(manifest_path,kind,seed):
    manifest_path=Path(manifest_path).resolve();manifest=read_json(manifest_path);config=manifest['config']
    if code_version()['package_sha256']!=manifest['code']['package_sha256']:
        raise ValueError('Training worker must use frozen source package')
    ae=ROOT/config['autoencoder_checkpoint'];dataset=ROOT/config['dataset_manifest']
    if sha256(ae)!=config['autoencoder_sha256'] or sha256(dataset)!=manifest['dataset_manifest_sha256']:
        raise ValueError('Training inputs changed')
    models=[m for m in manifest['models'] if m['kind']==kind and m['seed']==seed]
    if len(models)!=2:raise ValueError('Expected one clean/occluded pair')
    worker=manifest_path.parent/kind/f'seed{seed}'
    worker.mkdir(parents=True,exist_ok=True)
    status_path=worker/'pair.json'
    write_json(status_path,dict(status='validating',models=models,**runtime()))
    try:
        if not (worker/'kernel_audit/audit.json').exists():
            precision_audit(dataset,ae,worker/'kernel_audit')
            gc.collect();torch.cuda.empty_cache()
        completed=[]
        for item in models:
            output=Path(item['output'])
            if (output/'status.json').exists() and read_json(output/'status.json')['status']=='completed':
                old=read_json(output/'status.json');spec=read_json(output/'specification.json')
                assert old['steps']==config['optimizer_steps'] and old['checkpoint_sha256']==sha256(output/'final.ckpt')
                assert spec['gpu']==torch.cuda.get_device_name(),'Paired hardware class changed'
                assert spec['code']['package_sha256']==manifest['code']['package_sha256']
            else:
                train(dataset,output,stage=2,kind=kind,condition=item['condition'],seed=seed,
                      steps=config['optimizer_steps'],batch_size=config['batch_size'],ae_checkpoint=ae,
                      precision=config['precision'],attention_backend=config['attention_backend'])
            completed.append(dict(item,checkpoint_sha256=sha256(output/'final.ckpt')))
            write_json(status_path,dict(status='running',completed=completed,models=models,**runtime()))
            gc.collect();torch.cuda.empty_cache()
        write_json(status_path,dict(status='completed',completed=completed,models=models,**runtime()))
    except Exception as error:
        write_json(status_path,dict(status='failed',error=str(error),models=models,**runtime()))
        raise
