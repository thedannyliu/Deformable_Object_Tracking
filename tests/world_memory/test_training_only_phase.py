import pytest
from scripts.world_memory import pipeline
from scripts.world_memory.core import write_json,read_json,sha256,specification_hash


@pytest.mark.parametrize('method',['ff','gru','slots'])
def test_training_only_preserves_registered_steps_and_never_evaluates(tmp_path,monkeypatch,method):
    monkeypatch.setattr(pipeline,'ROOT',tmp_path)
    dataset=tmp_path/'dataset.json';write_json(dataset,dict(sources=[]))
    training=tmp_path/'models/manifest.json';write_json(training,{})
    for condition in ['clean','occlusion']:
        folder=training.parent/f'rope/seed0/{condition}/attempt01';folder.mkdir(parents=True)
        (folder/'final.ckpt').write_bytes(condition.encode())
        write_json(folder/'status.json',dict(status='completed',steps=3000,checkpoint_sha256=sha256(folder/'final.ckpt')))
    write_json(tmp_path/'physical.json',dict(status='passed',manifest_sha256=sha256(dataset)))
    probe=tmp_path/'probe/probes.pt';probe.parent.mkdir();probe.write_bytes(b'fixture')
    write_json(probe.parent/'fit.json',dict(selected_image='ridge',ridge_selection=dict(image=dict(validation_source_macro_epe_normalized=0.))))
    config=dict(output='output',memory_methods=['ff','gru','slots'],memory_steps=2000,maximum_reference_probe_validation_epe=.1,
                cohorts=dict(rope=dict(dataset_manifest='dataset.json',training_manifest='models/manifest.json',
                    reference_features='features',probe_file='probe/probes.pt',physical_audit='physical.json',development_campaigns={'0':'development'})))
    config_path=tmp_path/'config.json';write_json(config_path,config)
    for name in pipeline.stage_names(False)[:6]:
        write_json(tmp_path/f'output/stages/rope_seed0_{name}.json',dict(status='completed',specification_sha256=specification_hash(config)))
    calls=[]
    def fit(campaign,reference,kind,seed,selected,output,steps):
        calls.append((selected,steps));output.mkdir(parents=True);(output/'memory.pt').write_bytes(b'trained fixture')
    def evaluate(*args,**kwargs):raise AssertionError('Training-only phase started evaluation')
    monkeypatch.setattr(pipeline,'fit_memory',fit);monkeypatch.setattr(pipeline,'evaluate_memory',evaluate)
    monkeypatch.setattr(pipeline,'code_version',lambda:dict(commit='test'))
    pipeline.formal_pair(config_path,'rope',0,phase=f'E6-train-{method}')
    assert calls==[(method,2000)]
    assert read_json(tmp_path/f'output/stages/rope_seed0_E6_train_{method}.json')['status']=='completed'
    assert not list((tmp_path/'output/stages').glob('*E6_validate*')) and not list((tmp_path/'output/stages').glob('*E6_test*'))
    worker=read_json(tmp_path/f'output/workers/rope_seed0_E6-train-{method}.json')
    assert worker['status']=='phase_completed'
