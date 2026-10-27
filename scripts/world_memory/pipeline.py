"""Execute registered E4 -> E5 -> E6 stages with immutable evidence and explicit gates."""
from pathlib import Path
import gc
import time
import torch

from .core import ROOT,code_version,read_json,sha256,specification_hash,write_json,runtime
from .sim_campaign import forecast_pair
from .state_evaluate import evaluate_states
from .counterfactual import run_counterfactual
from .memory import fit_memory
from .memory_evaluate import evaluate_memory
from .generated_probes import fit_generated_probes


def stage_names(include_counterfactual=True):
    return (['E4_development_forecasts','E4_fit_generated_probe_clean','E4_fit_generated_probe_occlusion','E4_validation','E4_test_forecasts','E4_test']+
            ([f'E5_{condition}_L{length}' for condition in ['clean','occlusion'] for length in [40,0]] if include_counterfactual else [])+
            [f'E6_{operation}_{method}' for method in ['ff','gru','slots'] for operation in ['train','validate','test']])


def formal_pair(config_path,kind,seed,phase='all'):
    config=read_json(config_path);setting=config['cohorts'][kind]
    resolve=lambda value:ROOT/value
    output=resolve(config['output']);output.mkdir(parents=True,exist_ok=True)
    worker=output/'workers'/f'{kind}_seed{seed}{"" if phase=="all" else "_"+phase}.json'
    completed=[];spec_hash=specification_hash(config)
    include_counterfactual=bool(config.get('counterfactual_manifest'));names=stage_names(include_counterfactual)
    for name in names:
        path=output/'stages'/f'{kind}_seed{seed}_{name}.json'
        if path.exists():
            previous=read_json(path);assert previous['status']=='completed' and previous['specification_sha256']==spec_hash
            completed.append(name)
    before_memory=10 if include_counterfactual else 6
    required={'all':[], 'E4-development':[], 'E4-test':names[:4], 'E5':names[:6],
              **{name:names[:before_memory] for method in ['ff','gru','slots'] for name in [f'E6-{method}',f'E6-train-{method}']}}[phase]
    assert set(required)<=set(completed),f'Phase prerequisites missing: {set(required)-set(completed)}'
    dataset=resolve(setting['dataset_manifest']);training=resolve(setting['training_manifest'])
    reference=resolve(setting['reference_features']);probes=resolve(setting['probe_file'])
    development=resolve(setting['development_campaigns'][str(seed)])
    modelroot=training.parent/kind/f'seed{seed}'
    for condition in ['clean','occlusion']:
        status=read_json(modelroot/condition/'attempt01/status.json')
        assert status['status']=='completed' and status['steps']==3000
        assert status['checkpoint_sha256']==sha256(modelroot/condition/'attempt01/final.ckpt')
    physical=read_json(resolve(setting['physical_audit']))
    audited_manifest=resolve(setting.get('physical_audit_manifest',setting['dataset_manifest']))
    assert physical['status']=='passed' and physical['manifest_sha256']==sha256(audited_manifest)
    actual_sources={s['output'] for s in read_json(dataset)['sources'] if s['kind']==kind}
    assert actual_sources=={s['output'] for s in read_json(audited_manifest)['sources'] if s['kind']==kind}
    if include_counterfactual:
        counterfactual_audit=read_json(resolve(config['counterfactual_physical_audit']))
        assert counterfactual_audit['status']=='passed'
        assert {r['source']['output'] for r in counterfactual_audit['rows']}=={s['output'] for s in read_json(resolve(config['counterfactual_manifest']))['sources']}
    probe_fit=read_json(probes.parent/'fit.json')
    selected=probe_fit['selected_image']
    calibration=(probe_fit['mlp_validation_source_macro_epe_normalized'] if selected=='mlp' else
                 probe_fit['ridge_selection']['image']['validation_source_macro_epe_normalized'])
    calibration=probe_fit.get('visible_calibration_source_macro_epe',calibration)
    assert calibration<config['maximum_reference_probe_validation_epe'], 'Readout calibration gate failed'
    provenance=dict(config_sha256=sha256(config_path),specification_sha256=spec_hash,probe_sha256=sha256(probes),
                    dataset_sha256=sha256(dataset),training_manifest_sha256=sha256(training),code=code_version(),**runtime())
    def stage(name,operation):
        record=output/'stages'/f'{kind}_seed{seed}_{name}.json'
        if record.exists():
            previous=read_json(record)
            assert previous['status']=='completed' and previous['specification_sha256']==spec_hash
            if name not in completed:completed.append(name)
            return
        write_json(worker,dict(status='running',stage=name,completed=completed,**provenance))
        start=time.perf_counter();operation();gc.collect();torch.cuda.empty_cache()
        write_json(record,dict(status='completed',stage=name,elapsed_seconds=time.perf_counter()-start,**provenance))
        completed.append(name)
    try:
        generated=output/'e4/generated_probes'/kind/f'seed{seed}'
        if phase in ['all','E4-development']:
            stage('E4_development_forecasts',lambda:forecast_pair(training,dataset,development,kind,seed,'development'))
            for condition in ['clean','occlusion']:
                stage(f'E4_fit_generated_probe_{condition}',lambda c=condition:fit_generated_probes(development,reference,kind,seed,c,generated/c))
            stage('E4_validation',lambda:evaluate_states(development,reference,probes,output/'e4/validation'/kind/f'seed{seed}',kind,'val',[seed],generated,config.get('validation_sources_per_kind',100)))
        if phase in ['all','E4-test']:
            stage('E4_test_forecasts',lambda:forecast_pair(training,dataset,output/'e4/test_forecasts',kind,seed,'test'))
            stage('E4_test',lambda:evaluate_states(output/'e4/test_forecasts',reference,probes,output/'e4/test'/kind/f'seed{seed}',kind,'test',[seed],generated,config.get('test_sources_per_kind',100)))
        if include_counterfactual and phase in ['all','E5']:
            for condition in ['clean','occlusion']:
                checkpoint=modelroot/condition/'attempt01/final.ckpt'
                for length in [40,0]:
                    stage(f'E5_{condition}_L{length}',lambda c=condition,l=length,p=checkpoint:run_counterfactual(
                          resolve(config['counterfactual_manifest']),p,probes,output/'e5',kind,c,seed,l,generated/c/'probes.pt'))
        checkpoint=modelroot/'occlusion/attempt01/final.ckpt'
        for method in config['memory_methods']:
            if phase not in ['all',f'E6-{method}',f'E6-train-{method}']:continue
            memory=output/'e6/models'/kind/f'seed{seed}'/method
            stage(f'E6_train_{method}',lambda m=method,p=memory:fit_memory(development,reference,kind,seed,m,p,config['memory_steps']))
            if phase==f'E6-train-{method}':continue
            stage(f'E6_validate_{method}',lambda p=memory:evaluate_memory(dataset,checkpoint,p/'memory.pt',output/'e6/forecasts',
                  kind,seed,'val',[0,18]))
            stage(f'E6_test_{method}',lambda p=memory:evaluate_memory(dataset,checkpoint,p/'memory.pt',output/'e6/forecasts',
                  kind,seed,'test',config['test_lengths']))
        write_json(worker,dict(status='completed' if len(completed)==len(names) else 'phase_completed',phase=phase,completed=completed,**provenance))
    except Exception as error:
        write_json(worker,dict(status='failed',error=str(error),completed=completed,**provenance));raise
