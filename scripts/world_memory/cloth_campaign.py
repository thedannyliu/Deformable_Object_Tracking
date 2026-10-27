"""Cloth extension reuses native training/readout/memory interfaces with its own cohort."""
from pathlib import Path
import gc
import torch
from .core import ROOT,read_json,write_json,sha256,code_version
from .sim_audit import audit_sim
from .training import train
from .training_campaign import plan_training
from .features import encode_reference
from .probes import fit_probes
from .sim_evaluate import ae_check


def prepare_ae(config_path):
    config=read_json(config_path);root=ROOT/config['output'];dataset=ROOT/config['cohorts']['cloth']['dataset_manifest']
    audit=audit_sim(dataset,root/'data_audit');assert audit['status']=='passed'
    previous=ROOT/'results/world_memory/e3/ae_pilot500/final.ckpt'
    selected=None
    for total in [500,1000]:
        target=root/f'ae{total}'
        train(dataset,target,stage=1,kind='cloth',condition='occlusion',seed=0,steps=500,batch_size=8,source_limit=64,ae_checkpoint=previous)
        previous=target/'final.ckpt';gc.collect();torch.cuda.empty_cache()
        ae_check(dataset,root/f'ae{total}_calibration',previous,40)
        result=read_json(root/f'ae{total}_calibration/report.json')
        if result['summary']['cloth']['color_readout_iou']>=.7:selected=previous;break
    if selected is None:raise RuntimeError('Cloth codec calibration failed prescribed500/1000step attempts; no test selection')
    from .features import encoder_parity
    gc.collect();torch.cuda.empty_cache();encoder_parity(selected,root/'encoder_parity')
    write_json(root/'selected_ae.json',dict(status='passed',checkpoint=str(selected),sha256=sha256(selected),selection='First prescribed500/1000step codec with validationIoU>=.7',code=code_version()))


def prepare_features(config_path):
    config=read_json(config_path);root=ROOT/config['output'];setting=config['cohorts']['cloth'];ae=read_json(root/'selected_ae.json')
    assert ae['status']=='passed'
    encode_reference(ROOT/setting['dataset_manifest'],ae['checkpoint'],ROOT/setting['reference_features'],'cloth',['train','val','test'],[0,18,40])
    fit_probes(ROOT/setting['reference_features'],'cloth',Path(ROOT/setting['probe_file']).parent)
    training=read_json(ROOT/'configs/world_memory/dynamics_rigid_v3.json')
    training.update(protocol='cloth-native-dynamics-v1',kinds=['cloth'],dataset_manifest=setting['dataset_manifest'],
                    dataset_audit=setting['physical_audit'],autoencoder_checkpoint=ae['checkpoint'],autoencoder_sha256=ae['sha256'])
    write_json(root/'training_config.json',training)
    plan_training(root/'training_config.json',Path(ROOT/setting['training_manifest']).parent)


def collect_cloth(config_path,output):
    from collections import defaultdict
    from .final_report import _source_summary,_effect,_holm,_csv
    from .pipeline import stage_names
    config=read_json(config_path);root=ROOT/config['output'];output=Path(output);output.mkdir(parents=True,exist_ok=False)
    grouped=defaultdict(lambda:defaultdict(list));values={};hypotheses=[]
    for seed in range(3):
        for stage in stage_names(False):assert read_json(root/'stages'/f'cloth_seed{seed}_{stage}.json')['status']=='completed'
        native=read_json(root/'e4/test/cloth'/f'seed{seed}/report.json');assert native['cases']==720 and native['independent_sources']==40
        for method in ['ff','gru','slots']:
            report=read_json(root/f'e6/forecasts/cloth/seed{seed}/{method}/test/report.json');assert report['independent_sources']==40
            for row in report['rows']:
                if row['window'] not in ['all32_95','masked','first_unmasked5']:continue
                grouped[('cloth','occlusion',method,row['length'],row['window'])][row['source_id']].append(row['epe_normalized_clipped'])
                values[(seed,method,row['length'],row['window'],row['source_id'])]=row['epe_normalized_clipped']
    sources=sorted(grouped[('cloth','occlusion','ff',18,'masked')])
    for method in ['gru','slots']:
        for length in [18,40]:
            effects=[sum(values[(seed,method,length,'masked',s)]-values[(seed,'ff',length,'masked',s)] for seed in range(3))/3 for s in sources]
            hypotheses.append(dict(method=method,length=length,comparison='ff',**_effect(effects)))
    _holm(hypotheses);summary=_source_summary(grouped,40)
    _csv(output/'CLOTH_MEMORY_SUMMARY.csv',summary);_csv(output/'CLOTH_PRIMARY_EFFECTS.csv',hypotheses)
    write_json(output/'report.json',dict(status='measured_complete_cloth_extension',test_sources=40,model_seeds=3,effects=hypotheses,
               scope='Independent source unit; inextensible zero-bending triangular sheet, not calibrated textile; fixed material vertices and exact self-occlusion geometry',code=code_version()))
