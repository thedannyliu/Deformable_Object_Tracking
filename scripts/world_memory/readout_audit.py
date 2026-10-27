"""Independent fixed-ID numerical readback of completed E4 and primary E5 caches."""
from collections import defaultdict
from pathlib import Path
import numpy as np
import torch
from .core import ROOT,read_json,write_json,sha256,code_version
from .probes import FrozenProbe,pooled,ordered_bank_features,action_features
from .generated_probes import GeneratedProbe
from .final_report import _effect,_holm,_csv


def windows(length):
    t=np.arange(64)
    result=dict(all32_95=np.ones(64,bool),early32_35=t<4,boundary36_40=(t>=4)&(t<9),
                late41_49=(t>=9)&(t<18),fixed50_71=(t>=18)&(t<40),fixed72_95=t>=40,
                first_unmasked5=(t>=length)&(t<length+5))
    if length:result['masked']=t<length
    return result


def measure(prediction,truth,visible,known,uv,length,scale,selected):
    """Independent arithmetic; never match IDs or gate position with predicted visibility."""
    points=truth.shape[1];assert prediction.shape==(64,points*4) and truth.shape==(64,points,3)
    xyz=prediction[:,:points*3].reshape(64,points,3)
    finite=np.isfinite(xyz).all(-1)
    distance=np.sqrt(np.sum(np.square(xyz-truth),axis=-1))/scale
    scored=np.where(finite,np.clip(distance,0,1),1.)
    covered=(uv[...,0]>=8)&(uv[...,0]<120)&(uv[...,1]>=8)&(uv[...,1]<120)&(np.arange(64)<length)[:,None]
    observed=visible&~covered;mask=np.broadcast_to(selected[:,None],finite.shape)
    def mean(array,keep):return float(array[keep].mean()) if keep.any() else None
    return dict(epe_normalized_clipped=mean(scored,mask),epe_normalized_unclipped=mean(distance,mask&finite),
                pck05=mean((distance<=.05)&finite,mask),coverage=mean(finite,mask),
                epe_visible_clean=mean(scored,mask&visible&known),epe_hidden_observed=mean(scored,mask&~observed&known),
                visibility_accuracy=mean((prediction[:,points*3:]>=.5)==observed,mask&known))


class Audit:
    def __init__(self):self.inputs={};self.maximum_delta=0.;self.scalar_checks=0
    def hash(self,path,expected=None):
        path=Path(path)
        if str(path) not in self.inputs:self.inputs[str(path)]=sha256(path)
        value=self.inputs[str(path)]
        if expected is not None:assert value==expected,f'Input hash mismatch: {path}'
        return value
    def completion(self,folder):
        record=read_json(folder/'completion.json');assert record['status']=='completed'
        self.hash(folder/'completion.json')
        for name,digest in record['artifacts'].items():
            assert name==Path(name).name
            self.hash(folder/name,digest)
        return record
    def matches(self,row,computed):
        actual=[];expected=[]
        for name,value in computed.items():
            assert (row[name] is None)==(value is None),f'Missing denominator mismatch: {name}'
            if value is not None:actual.append(row[name]);expected.append(value)
        actual=np.asarray(actual);expected=np.asarray(expected)
        assert np.isfinite(actual).all() and np.isfinite(expected).all()
        if len(actual):self.maximum_delta=max(self.maximum_delta,float(np.max(np.abs(actual-expected))))
        assert np.allclose(actual,expected,rtol=1e-6,atol=1e-7),f'Independent numeric mismatch: {row}, {computed}'
        self.scalar_checks+=len(actual)


def audit_readouts(config_path,output,kind,phase='both'):
    torch.set_num_threads(4);config=read_json(config_path);setting=config['cohorts'][kind];root=ROOT/config['output']
    output=Path(output);output.mkdir(parents=True,exist_ok=False);audit=Audit();audit.hash(config_path)
    probe_path=ROOT/setting['probe_file'];probe=FrozenProbe(probe_path);audit.hash(probe_path)
    assert probe.points==8 and probe.scale==(.36 if kind=='rigid' else .6)
    manifest=read_json(ROOT/setting['dataset_manifest']);audit.hash(ROOT/setting['dataset_manifest'])
    source_sets={split:{s['seed'] for s in manifest['sources'] if s['kind']==kind and s['split']==split} for split in ['train','val','test']}
    assert len(source_sets['train'])==600 and len(source_sets['val'])==len(source_sets['test'])==100
    assert not(source_sets['train']&source_sets['val'] or source_sets['train']&source_sets['test'] or source_sets['val']&source_sets['test'])
    fit=read_json(probe_path.with_name('fit.json'));audit.hash(probe_path.with_name('fit.json'));audit.hash(probe_path,fit['model_sha256'])
    for split,field in [('train','train_files'),('val','validation_files')]:
        groups=set()
        for record in fit[field]:
            path=Path(record['path']);audit.hash(path,record['sha256'])
            sidecar=read_json(path.with_suffix('.json'));audit.hash(path.with_suffix('.json'))
            assert sidecar['source']['split']==split and sidecar['source']['kind']==kind and sidecar['source']['seed'] in source_sets[split]
            groups.add(sidecar['source']['seed'])
        assert groups==source_sets[split]
    reference_cache={};source_cache={};h1=[];counts={}
    def source_data(source):
        folder=Path(source['output'])
        if str(folder) not in source_cache:
            meta=read_json(folder/'metadata.json');audit.hash(folder/'metadata.json');audit.hash(folder/'episode.npz',meta['episode_sha256'])
            with np.load(folder/'episode.npz') as data:
                source_cache[str(folder)]={name:data[name][:96].copy() for name in ['material_positions_3d','point_visible_clean','visibility_known','projected_points_2d','rgb_clean','object_mask','robot_actions']}
            assert len(meta['point_ids'])==8 and np.isfinite(source_cache[str(folder)]['material_positions_3d']).all()
        return source_cache[str(folder)]
    def reference(source):
        key=(source['split'],source['seed'])
        if key not in reference_cache:
            folder=ROOT/setting['reference_features']/kind/source['split']/source['regime']/f'seed{source["seed"]}'
            raw=source_data(source)
            for length in [0,40]:
                sidecar=read_json(folder/f'L{length}.json');audit.hash(folder/f'L{length}.json')
                audit.hash(folder/f'L{length}.npz',sidecar['sha256'])
                assert sidecar['source']==source and sidecar['source_sha256']==audit.hash(Path(source['output'])/'episode.npz')
            with np.load(folder/'L0.npz') as data:
                clean=data['latents'].copy();actions=data['robot_actions'].copy()
                np.testing.assert_array_equal(actions,raw['robot_actions'])
            with np.load(folder/'L40.npz') as data:masked=data['latents'][32:96].copy()
            last=probe.image(clean[30:32]);held=np.repeat(last[1:2],64,axis=0);velocity=held.copy()
            velocity[:,:24]+=(last[1,:24]-last[0,:24])[None]*np.arange(1,65)[:,None]
            reference_cache[key]=dict(clean=clean,masked=masked,actions=actions,held=held,velocity=velocity)
        return reference_cache[key]
    try:
        for seed in range(3):
            generated={};checkpoint_hashes={}
            for condition in ['clean','occlusion']:
                path=root/'e4/generated_probes'/kind/f'seed{seed}'/condition/'probes.pt'
                generated[condition]=GeneratedProbe(path);audit.hash(path)
                fit=read_json(path.with_name('fit.json'));audit.hash(path.with_name('fit.json'));audit.hash(path,fit['model_sha256'])
                assert fit['train_sources']==64 and fit['validation_sources']==100
                assert generated[condition].payload['kind']==kind and generated[condition].payload['seed']==seed and generated[condition].payload['condition']==condition
                checkpoint=ROOT/Path(setting['training_manifest']).parent/kind/f'seed{seed}/{condition}/attempt01/final.ckpt'
                checkpoint_hashes[condition]=audit.hash(checkpoint)
                for split,field in [('train','train_records'),('val','validation_records')]:
                    groups=set()
                    for record in fit[field]:
                        completion=Path(record['completion']);audit.hash(completion,record['sha256'])
                        run=read_json(completion.with_name('run.json'));source=run['source']
                        assert source['split']==split and source['seed'] in source_sets[split] and run['training_seed']==seed
                        assert read_json(completion)['model_sha256']==checkpoint_hashes[condition]
                        groups.add(source['seed'])
                    assert len(groups)==(64 if split=='train' else 100)
            if phase in ['E4','both']:
                total=0
                for split,lengths in [('val',[0,18]),('test',config['test_lengths'])]:
                    path=root/f'e4/{"validation" if split=="val" else "test"}'/kind/f'seed{seed}/report.json'
                    report=read_json(path);audit.hash(path)
                    assert report['status']=='completed' and report['kind']==kind and report['split']==split and report['training_seeds']==[seed]
                    assert report['cases']==2*100*len(lengths) and report['independent_sources']==100
                    assert report['probe_sha256']==audit.hash(probe_path)
                    for condition in generated:assert report['generated_probe_sha256'][condition]==audit.hash(root/'e4/generated_probes'/kind/f'seed{seed}'/condition/'probes.pt')
                    rows={};images={}
                    for row in report['rows']:
                        key=(row['physical_seed'],row['condition'],row['length'],row['method'],row['window']);assert key not in rows;rows[key]=row
                    for row in report['image_rows']:
                        key=(row['physical_seed'],row['condition'],row['length'],row['window']);assert key not in images;images[key]=row
                    seen_rows=set();seen_images=set()
                    for source in [s for s in manifest['sources'] if s['kind']==kind and s['split']==split]:
                        raw=source_data(source);ref=reference(source);truth=raw['material_positions_3d'][32:96]
                        for condition in ['clean','occlusion']:
                            for length in lengths:
                                folder=root/'e4'/('validation_forecasts' if split=='val' else 'test_forecasts')/kind/condition/f'trainseed{seed}/sampling0/{split}'/source['regime']/f'seed{source["seed"]}'/f'L{length}'
                                # Validation campaigns may be retained under the registered development root.
                                if split=='val':folder=ROOT/setting['development_campaigns'][str(seed)]/kind/condition/f'trainseed{seed}/sampling0/val'/source['regime']/f'seed{source["seed"]}'/f'L{length}'
                                completion=audit.completion(folder);assert completion['model_sha256']==checkpoint_hashes[condition]
                                run=read_json(folder/'run.json');assert run['source']==source and run['length']==length and run['training_seed']==seed
                                assert run['operation_counts']==dict(encoder=9,dynamics=64,attention=704,decoder=192)
                                with np.load(folder/'predictions.npz') as data:
                                    z=data['latents'];rgb=data['rgb'];np.testing.assert_array_equal(data['source_frame_ids'],np.arange(32,96))
                                with np.load(folder/'reference.npz') as data:np.testing.assert_array_equal(data['xyz'],truth);np.testing.assert_array_equal(data['source_frame_ids'],np.arange(32,96))
                                current=ref['clean'][32:96].copy();current[:length]=ref['masked'][:length]
                                history=np.concatenate([ref['clean'][23:32],z]);bank=ordered_bank_features(history)[9:]
                                oracle=np.c_[np.broadcast_to(raw['material_positions_3d'][31],(64,8,3)).reshape(64,24),np.ones((64,8))]
                                methods=dict(generated_current_latent=probe.image(z),generated_bank=probe.bank(history)[9:],current_observation=probe.image(current),
                                    action_only=probe.action(action_features(ref['actions'],length)[32:96]),shuffled_source_labels=probe.shuffled(z),last_seen_estimated=ref['held'],velocity_estimated=ref['velocity'],oracle_last_seen_GT=oracle,
                                    generated_current_trained_probe=generated[condition].predict('current',pooled(z)),generated_bank_trained_probe=generated[condition].predict('bank',bank),
                                    generated_shuffled_trained_probe=generated[condition].predict('shuffled',bank),action_matched64=generated[condition].predict('action',action_features(ref['actions'],length)[32:96]))
                                for method,prediction in methods.items():
                                    for window,selected in windows(length).items():
                                        key=(source['seed'],condition,length,method,window);row=rows[key]
                                        assert row['kind']==kind and row['source_id']==f'{kind}/{source["regime"]}/{source["seed"]}' and row['training_seed']==seed and row['split']==split and row['points']==8 and row['frames']==int(selected.sum())
                                        assert row['privileged']==method.startswith('oracle_')
                                        metrics=measure(prediction,truth,raw['point_visible_clean'][32:96],raw['visibility_known'][32:96],raw['projected_points_2d'][32:96],length,probe.scale,selected)
                                        audit.matches(row,metrics);seen_rows.add(key)
                                        if condition=='occlusion' and length==18 and window=='masked':h1.append(dict(kind=kind,split=split,seed=seed,source_id=row['source_id'],method=method,epe=metrics['epe_normalized_clipped']))
                                actual=raw['rgb_clean'][32:96].copy();actual[:length,8:120,8:120]=127
                                masks=raw['object_mask'][32:96].copy();masks[:length,8:120,8:120]=False
                                values=rgb.astype(float)/255;r,g,b=np.moveaxis(values,-1,0)
                                foreground=((r-g>.12)&(b-g>.12)) if kind=='rigid' else ((b-r>.10)&(b-g>.08))
                                union=np.count_nonzero(foreground|masks,axis=(1,2));intersection=np.count_nonzero(foreground&masks,axis=(1,2));iou=np.divide(intersection,union,out=np.ones(64),where=union>0)
                                for window,selected in windows(length).items():
                                    key=(source['seed'],condition,length,window)
                                    audit.matches(images[key],dict(rgb_mse=float((((rgb.astype(float)-actual)/255)**2)[selected].mean()),object_iou=float(iou[selected].mean()),predicted_presence=float(foreground[selected].any((1,2)).mean())))
                                    seen_images.add(key)
                                total+=1
                        print('E4 READBACK',kind,seed,split,source['seed'],flush=True)
                    assert seen_rows==set(rows) and seen_images==set(images)
                counts[f'E4_seed{seed}_cases']=total
            if phase in ['E5','both']:
                counts.update(_audit_e5(config,setting,root,kind,seed,generated,probe,checkpoint_hashes,audit,source_data))
        if h1:write_json(output/'h1_readback.json',dict(rows=h1,selection='Recomputed validation selection and test scores are separate; H1 control candidate list unchanged. Current-observation and oracle excluded.',code=code_version()))
        write_json(output/'report.json',dict(status='passed',kind=kind,phase=phase,counts=counts,scalar_checks=audit.scalar_checks,maximum_scalar_delta=audit.maximum_delta,
                   h1_readback_sha256=sha256(output/'h1_readback.json') if h1 else None,
                   config_sha256=sha256(config_path),input_hashes=audit.inputs,code=code_version(),
                   scope='Independent scalar recomputation from saved frozen readouts, native latents and physical references; fixed IDs and missing-prediction penalties, no new fitting. E4 includes visibility and image windows. E5 checks trajectory sham/donor equality and bank71 difference; unsaved bank31/49 cannot be independently reconstructed here. No claim E6 or extensions completed.'))
        print('READOUT AUDIT PASSED',kind,counts,flush=True)
    except Exception as error:
        write_json(output/'FAILED.json',dict(status='failed',error=repr(error),counts=counts,scalar_checks=audit.scalar_checks,code=code_version()));raise


def _audit_e5(config,setting,root,kind,seed,generated,probe,checkpoints,audit,source_data):
    manifest=read_json(ROOT/config['counterfactual_manifest']);audit.hash(ROOT/config['counterfactual_manifest'])
    pairs=[p for p in manifest['pairs'] if p['kind']==kind];assert len(pairs)==40
    seen_sources=[s['seed'] for pair in pairs for s in pair['members']];assert len(set(seen_sources))==80
    count=0
    for condition in ['clean','occlusion']:
        for length in [0,40]:
            folder=root/'e5'/kind/condition/f'trainseed{seed}'/f'L{length}';report=read_json(folder/'report.json');audit.hash(folder/'report.json')
            assert report['status']=='completed' and report['pairs']==40 and report['model_sha256']==checkpoints[condition]
            assert report['manifest_sha256']==audit.hash(ROOT/config['counterfactual_manifest'])
            assert report['probe_sha256']==audit.hash(ROOT/setting['probe_file']) and report['generated_probe_sha256']==audit.hash(root/'e4/generated_probes'/kind/f'seed{seed}'/condition/'probes.pt')
            index={(r['pair'],r['member'],r['intervention']):r for r in report['rows']};seen=set()
            for pair in pairs:
                target=folder/f'pair{pair["pair"]:02d}';completion=audit.completion(target);assert completion['model_sha256']==checkpoints[condition]
                details=read_json(target/'scores.json');assert details['pair']==pair and details['length']==length and details['sham_exact']
                raw=[source_data(s) for s in pair['members']];np.testing.assert_array_equal(raw[0]['robot_actions'],raw[1]['robot_actions'])
                observations=[r['rgb_clean'][32:72].copy() for r in raw]
                for rgb in observations:rgb[:,8:120,8:120]=127
                np.testing.assert_array_equal(*observations)
                if length:assert details['masked_observations_identical'] and details['controls_identical']
                assert details['operation_counts']==dict(encoder=38,dynamics=680 if length else 312,attention=(680 if length else 312)*11,decoder=54)
                audit.matches(details,dict(physical_state_contrast50_m=float(np.sqrt(np.sum((raw[0]['material_positions_3d'][50]-raw[1]['material_positions_3d'][50])**2,axis=-1)).mean())))
                natives=[]
                for member in range(2):
                    with np.load(target/f'member{member}_native.npz') as data:natives.append(data['latents'].copy())
                for row in details['rows']:
                    member=row['member'];name=row['intervention'];key=(pair['pair'],member,name);assert index[key]==row and key not in seen;seen.add(key)
                    assert row['source_seed']==pair['members'][member]['seed'] and row['condition']==condition and row['training_seed']==seed and row['length']==length
                    with np.load(target/f'member{member}_{name}.npz') as data:
                        z=data['latents'];np.testing.assert_array_equal(data['source_frame_ids'],np.arange(50,96));assert z.shape==(46,4,32,32)
                    if name=='sham':np.testing.assert_array_equal(z,natives[member])
                    if name=='swap_all9':np.testing.assert_array_equal(z,natives[1-member])
                    predicted=generated[condition].predict('current',pooled(z))[:,:24].reshape(46,8,3);reference=probe.image(z)[:,:24].reshape(46,8,3)
                    def errors(x,truth):
                        distance=np.sqrt(np.sum((x-truth)**2,axis=-1))/probe.scale
                        return np.where(np.isfinite(x).all(-1),np.minimum(distance,1),1.)
                    e=errors(predicted,raw[member]['material_positions_3d'][50:96]);donor=errors(predicted,raw[1-member]['material_positions_3d'][50:96])
                    legacy=errors(reference,raw[member]['material_positions_3d'][50:96])
                    audit.matches(row,dict(epe50_71=float(e[:22].mean()),epe72_95=float(e[22:].mean()),donor_epe50_71=float(donor[:22].mean()),reference_domain_epe50_71=float(legacy[:22].mean()),latent_difference_from_native=float(np.abs(z-natives[member]).mean())))
                audit.matches({'bank71':details['bank_mean_absolute_differences']['71']},dict(bank71=float(np.abs(natives[0][13:22]-natives[1][13:22]).mean())))
                count+=1
            assert seen==set(index)
    print('E5 READBACK',kind,seed,count,'pair cases',flush=True)
    return {f'E5_seed{seed}_pair_cases':count}


def h1_effect(kind,rows):
    """The frozen validation-only control rule, with training seeds averaged inside source."""
    candidates=['action_only','action_matched64','last_seen_estimated','velocity_estimated','generated_shuffled_trained_probe']
    index={};selections={};sources={}
    for row in rows:
        assert row['kind']==kind
        assert row['split'] in ['val','test'] and row['seed'] in range(3) and 0<=row['epe']<=1
        key=(row['split'],row['seed'],row['source_id'],row['method']);assert key not in index
        index[key]=row['epe'];sources.setdefault(row['split'],set()).add(row['source_id'])
    assert len(sources['val'])==len(sources['test'])==100 and not sources['val']&sources['test']
    for seed in range(3):
        scores={method:float(np.mean([index['val',seed,source,method] for source in sorted(sources['val'])])) for method in candidates}
        assert np.isfinite(list(scores.values())).all()
        selections[str(seed)]=dict(selected=min(scores,key=scores.get),validation_scores=scores)
    effects=[]
    for source in sorted(sources['test']):
        effects.append(float(np.mean([index['test',seed,source,'generated_bank_trained_probe']-
                                      index['test',seed,source,selections[str(seed)]['selected']] for seed in range(3)])))
    return dict(hypothesis='H1',kind=kind,method='generated_bank_trained_probe',comparison='validation_selected_control',length=18,window='masked',**_effect(effects)),selections


def collect_readout_audits(config_path,audit_root,output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False);results=[];selections={};proofs=[]
    for kind in ['rigid','rope']:
        folder=Path(audit_root)/kind;report=read_json(folder/'report.json')
        assert report['status']=='passed' and report['phase']=='both' and report['config_sha256']==sha256(config_path)
        assert report['counts']=={name:value for seed in range(3) for name,value in [(f'E4_seed{seed}_cases',2200),(f'E5_seed{seed}_pair_cases',160)]}
        assert sha256(folder/'h1_readback.json')==report['h1_readback_sha256']
        # Revalidate the frozen selection reports and model weights; full arrays were hashed during the immediately preceding independent audit.
        for name,digest in report['input_hashes'].items():
            if name.endswith(('/report.json','/probes.pt','/final.ckpt','/metadata.json')) or str(config_path)==name:
                assert sha256(name)==digest
        result,selection=h1_effect(kind,read_json(folder/'h1_readback.json')['rows']);results.append(result);selections[kind]=selection
        proofs.append(dict(kind=kind,report_path=str(folder/'report.json'),report_sha256=sha256(folder/'report.json'),scalar_checks=report['scalar_checks'],maximum_scalar_delta=report['maximum_scalar_delta']))
    _holm(results);_csv(output/'H1_AUDITED_EFFECTS.csv',results)
    write_json(output/'H1_AUDITED_RESULTS.json',dict(status='passed_E4_E5_readback_H1_family_complete',h1=results,validation_control_selection=selections,audits=proofs,code=code_version(),
               scope='Both primary H1 tests,100independent physical test sources/kind,3training seeds averaged within source; complete E4val/test scalar and primary E5 readback. E6/H2/H3/extensions not completed by this report. Future physical GT used only as evaluator reference; current-observation and oracle excluded from control selection. Negative probe result is not proof no latent information exists.'))
    lines=['# E4／E5獨立重算與H1結果','',
           '兩類全部E4 validation／test與主E5 caches已獨立重算。H1的兩個primary contrasts採原凍結規則：validation選控制、training seeds先在source內平均，再對100個獨立test sources作10,000次bootstrap／sign-permutation，跨兩類Holm校正。',
           '', '| 類別 | Bank減validation所選控制 | 95% CI | Holm p |','|---|---:|---|---:|']
    for row in results:lines.append(f'| {row["kind"]} | {row["mean_difference"]:+.6f} | [{row["ci95_low"]:+.6f}, {row["ci95_high"]:+.6f}] | {row["holm_adjusted_p"]:.6f} |')
    lines.extend(['','差值為方法減控制，正值代表bank probe較差。結論限於這些凍結readout／訓練budget與資料；不證明任何讀出器都不可能成功，也不把失準單獨歸因於memory capacity。',
                  '', 'E4核對所有位置／visibility／影像視窗、缺失預測分母、source／model／probe hashes與split。E5重算物理EPE、recipient／donor誤差、reference-domain讀出、物理A/B差距、sham／full-swap逐值一致與bank71距離。未保存的bank31／49未由本CPU工作獨立重建，介入定義另以已執行frozen code與其assertions為證。',
                  '', '這不是E0–E6整體完成；E6、H2／H3及延伸仍分開驗收。'])
    (output/'H1_AUDITED_RESULTS_zh_TW.md').write_text('\n'.join(lines)+'\n')
    print('H1 AUDITED FAMILY PASSED',results,flush=True)
