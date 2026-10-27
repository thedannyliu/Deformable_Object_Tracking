"""Finish original L18 first-reappearance and multi-sampling-seed requirements."""
from pathlib import Path
import gc
import torch
from .core import ROOT,read_json,write_json,sha256,code_version
from .counterfactual import run_counterfactual


def _protocol_path():
    frozen=Path(__file__).resolve().parents[2]/'counterfactual_supplement.json'
    return frozen if frozen.exists() else ROOT/'configs/world_memory/counterfactual_supplement.json'


def supplement(config_path,output,kind,training_seed):
    protocol=read_json(_protocol_path())
    assert protocol['source_pairs_per_kind']==40 and protocol['sampling_seeds']==[0,1,2] and protocol['lengths']==[0,18,40]
    config=read_json(config_path);setting=config['cohorts'][kind];primary=ROOT/config['output']
    training=ROOT/setting['training_manifest'];root=training.parent/kind/f'seed{training_seed}'
    completed=[]
    for condition in ['clean','occlusion']:
        generated=primary/'e4/generated_probes'/kind/f'seed{training_seed}'/condition/'probes.pt'
        for sampling_seed in [0,1,2]:
            for length in [0,18,40]:
                if sampling_seed==0 and length in [0,40]:
                    old=primary/'e5'/kind/condition/f'trainseed{training_seed}'/f'L{length}/report.json'
                    record=read_json(old)
                    assert record['status']=='completed' and record['pairs']==40
                    completed.append(dict(condition=condition,sampling_seed=0,length=length,reused_report=str(old),sha256=sha256(old)))
                    continue
                run_counterfactual(ROOT/config['counterfactual_manifest'],root/condition/'attempt01/final.ckpt',
                       ROOT/setting['probe_file'],output,kind,condition,training_seed,length,generated,sampling_seed,extra_controls=True)
                gc.collect();torch.cuda.empty_cache()
                completed.append(dict(condition=condition,sampling_seed=sampling_seed,length=length,reused_report=None))
    write_json(Path(output)/f'{kind}_trainseed{training_seed}_supplement.json',dict(status='completed',cells=completed,
               physical_pairs=40,model_training_seed=training_seed,sampling_seeds=[0,1,2],lengths=[0,18,40],
               protocol_sha256=sha256(_protocol_path()),code=code_version()))


def collect_supplement(config_path,supplement_root,output):
    """Recompute fixed-ID errors; combine noise/model repeats inside physical pairs."""
    from collections import defaultdict
    import numpy as np
    from .generated_probes import GeneratedProbe
    from .final_report import _effect,_holm,_csv
    config=read_json(config_path);primary=ROOT/config['output'];manifest=read_json(ROOT/config['counterfactual_manifest'])
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    grouped=defaultdict(lambda:defaultdict(list));audit=[]
    for kind in ['rigid','rope']:
        scale=.36 if kind=='rigid' else .6
        pairs=[p for p in manifest['pairs'] if p['kind']==kind];assert len(pairs)==40
        for seed in range(3):
            completed=read_json(Path(supplement_root)/f'{kind}_trainseed{seed}_supplement.json')
            assert completed['status']=='completed' and completed['protocol_sha256']==sha256(_protocol_path())
            for condition in ['clean','occlusion']:
                probe_path=primary/'e4/generated_probes'/kind/f'seed{seed}'/condition/'probes.pt';probe=GeneratedProbe(probe_path)
                for noise in range(3):
                    for length in [0,18,40]:
                        folder=(primary/'e5' if noise==0 and length in [0,40] else Path(supplement_root))/kind/condition/f'trainseed{seed}'
                        if noise:folder=folder/f'sampling{noise}'
                        folder=folder/f'L{length}';report=read_json(folder/'report.json')
                        assert report['status']=='completed' and report['pairs']==40
                        assert report['generated_probe_sha256']==sha256(probe_path)
                        for pair in pairs:
                            target=folder/f'pair{pair["pair"]:02d}';completion=read_json(target/'completion.json')
                            assert completion['status']=='completed'
                            assert all(sha256(target/n)==digest for n,digest in completion['artifacts'].items())
                            details=read_json(target/'scores.json');assert details['sham_exact']
                            assert length==0 or details['masked_observations_identical']
                            by_member={}
                            for member,source in enumerate(pair['members']):
                                source_root=Path(source['output']);metadata=read_json(source_root/'metadata.json')
                                assert sha256(source_root/'episode.npz')==metadata['episode_sha256']
                                with np.load(source_root/'episode.npz') as data:truth=data['material_positions_3d'][50:96]
                                with np.load(Path(pair['members'][1-member]['output'])/'episode.npz') as data:donor_truth=data['material_positions_3d'][50:96]
                                predictions={};metrics={}
                                rows=[r for r in details['rows'] if r['member']==member]
                                expected=3 if length==0 else (7 if noise==0 and length==40 else 9);assert len(rows)==expected
                                for row in rows:
                                    name=row['intervention']
                                    with np.load(target/f'member{member}_{name}.npz') as data:
                                        z=data['latents'];np.testing.assert_array_equal(data['source_frame_ids'],np.arange(50,96))
                                    predictions[name]=z
                                    from .probes import pooled
                                    xyz=probe.predict('current',pooled(z))[:,:24].reshape(46,8,3)
                                    error=np.linalg.norm(xyz-truth,axis=-1)/scale
                                    error=np.where(np.isfinite(error),np.minimum(error,1),1)
                                    donor_error=np.linalg.norm(xyz-donor_truth,axis=-1)/scale
                                    donor_error=np.where(np.isfinite(donor_error),np.minimum(donor_error,1),1)
                                    assert np.isclose(error[:22].mean(),row['epe50_71'],atol=1e-6)
                                    metrics[name]={'one_step50':float(error[0].mean()),'post_intervention5':float(error[:5].mean()),'late72_95':float(error[22:].mean())}
                                    metrics[name].update(donor_margin_one_step50=float((donor_error[0]-error[0]).mean()),
                                                         donor_margin_first5=float((donor_error[:5]-error[:5]).mean()))
                                    if length:metrics[name]['first_unmasked5']=float(error[32+length-50:32+length-45].mean())
                                np.testing.assert_array_equal(predictions['native'],predictions['sham'])
                                by_member[member]=predictions
                                for name,windows in metrics.items():
                                    for window,value in windows.items():
                                        grouped[(kind,condition,length,name,window)][pair['pair']].append(value-metrics['native'][window])
                                if length:
                                    for window in metrics['right_anchor31']:
                                        grouped[(kind,condition,length,'right_minus_wrong_anchor',window)][pair['pair']].append(
                                            metrics['right_anchor31'][window]-metrics['wrong_anchor31'][window])
                                if 'normmatched_old8' in metrics:
                                    control=next(r for r in rows if r['intervention']=='normmatched_old8')
                                    assert control['max_relative_norm_error']<.005
                                    for window in metrics['normmatched_old8']:
                                        grouped[(kind,condition,length,'old8_swap_minus_generic',window)][pair['pair']].append(
                                            metrics['swap_old8'][window]-metrics['normmatched_old8'][window])
                            if length:
                                for member in range(2):np.testing.assert_array_equal(by_member[member]['swap_all9'],by_member[1-member]['native'])
                            audit.append(dict(path=str(target),completion_sha256=sha256(target/'completion.json'),
                                              kind=kind,condition=condition,training_seed=seed,sampling_seed=noise,length=length))
    rows=[];primary_rows=[]
    for key,pairs_group in sorted(grouped.items()):
        expected_repeats=12 if key[2]==40 and key[3] in ['swap_latest1','normmatched_old8','old8_swap_minus_generic'] else 18
        assert len(pairs_group)==40 and all(len(values)==expected_repeats for values in pairs_group.values())
        row=dict(kind=key[0],condition=key[1],length=key[2],intervention=key[3],window=key[4],
                 measurements_per_pair=expected_repeats,sampling_seed_count=expected_repeats//6,
                 **_effect([sum(values)/len(values) for values in pairs_group.values()]))
        rows.append(row)
        if key[2:]==(18,'swap_old8','first_unmasked5'):primary_rows.append(dict(row))
    assert len(primary_rows)==4;_holm(primary_rows)
    _csv(output/'E5_SUPPLEMENT_PAIRED_EFFECTS.csv',rows);_csv(output/'E5_L18_NOISE_CONTROLS.csv',primary_rows)
    write_json(output/'report.json',dict(status='passed',case_audits=audit,physical_pairs_per_kind=40,
               model_training_seeds=3,sampling_seeds=3,rows=rows,primary_contrasts=primary_rows,
               protocol_sha256=sha256(_protocol_path()),code=code_version(),
               scope='Original L18 first-unmasked and sampling-noise requirements; same visible prefix and no future RGB injection; paired source bootstrap, Holm across4 L18 old-bank contrasts; old L40 primary results retained'))
