"""Matched hidden worlds and causal interventions on the complete native IWS bank."""
from pathlib import Path
import hashlib
import numpy as np
import torch

from .core import code_version,read_json,sha256,write_json,specification_hash
from .forecast import read_forecast_inputs,native_forecast
from .iws import IWSAdapter
from .probes import FrozenProbe,resolve_probe
from .generated_probes import GeneratedProbe


def plan_counterfactual(config_path,output):
    from . import sim
    config=read_json(config_path);output=Path(output).resolve();output.mkdir(parents=True,exist_ok=False)
    sources=[];pairs=[]
    for kind in config['kinds']:
        for pair in range(config['pairs_per_kind']):
            regime=['static','moving'][pair%2];members=[]
            for member in range(2):
                seed=config['seed_start']+2*pair+member
                source=dict(kind=kind,regime=regime,seed=seed,split='test',output=str(output/'test'/kind/regime/f'seed{seed}'))
                sources.append(source);members.append(source)
            pairs.append(dict(kind=kind,pair=pair,regime=regime,members=members))
    write_json(output/'manifest.json',dict(config=config,sources=sources,pairs=pairs,generator_sha256=sha256(sim.__file__)))


def audit_counterfactual(manifest_path,output):
    manifest=read_json(manifest_path);rows=[]
    for pair in manifest['pairs']:
        observations=[];actions=[];positions=[]
        for source in pair['members']:
            root=Path(source['output']);meta=read_json(root/'metadata.json')
            assert sha256(root/'episode.npz')==meta['episode_sha256']
            with np.load(root/'episode.npz') as data:
                rgb=data['rgb_clean'][32:72].copy();rgb[:,8:120,8:120]=127
                observations.append(rgb);actions.append(data['robot_actions'][:96].copy())
                positions.append(data['material_positions_3d'][50].copy())
        row=dict(kind=pair['kind'],pair=pair['pair'],observations_identical=np.array_equal(*observations),
                 actions_identical=np.array_equal(*actions),physical_contrast50_m=float(np.linalg.norm(positions[0]-positions[1],axis=-1).mean()))
        rows.append(row)
    passed=all(r['observations_identical'] and r['actions_identical'] for r in rows)
    write_json(Path(output)/'audit.json',dict(status='passed' if passed else 'failed',pairs=len(rows),rows=rows,
               manifest_sha256=sha256(manifest_path),scope='Data protocol only; no model predictions, no pair selection/resampling',code=code_version()))
    assert passed,'Counterfactual observation/action equality failed'


def _resume(adapter,bank,inputs,seed,intervention,anchor,donor):
    bank=bank.clone();before=bank.clone();extra={}
    if intervention=='swap_old8':bank[:,:-1]=donor[:,:-1]
    elif intervention=='swap_latest1':bank[:,-1]=donor[:,-1]
    elif intervention=='normmatched_old8':
        delta=donor[:,:-1].double()-before[:,:-1].double()
        direction_seed=int.from_bytes(hashlib.sha256(inputs.rgb_prefix.tobytes()+f'{seed}/frame50/old8control'.encode()).digest()[:8],'little')%(2**63-1)
        generator=torch.Generator(device='cpu').manual_seed(direction_seed)
        signs=(torch.randint(0,2,delta.shape,generator=generator,dtype=torch.int8)*2-1).to(bank.device)
        norms=torch.linalg.vector_norm(delta.flatten(2),dim=-1)
        bank[:,:-1]=(before[:,:-1].double()+signs*delta).to(bank.dtype)
        actual=torch.linalg.vector_norm((bank[:,:-1].double()-before[:,:-1].double()).flatten(2),dim=-1)
        relative=(actual-norms).abs()/norms.clamp_min(1e-12)
        assert float(relative.max())<.005,'Applied generic perturbation does not match donor old-slot norms'
        extra.update(perturbation_rng_seed=direction_seed,perturbation_method='Independent Rademacher signs on donor delta, preserving support and per-slot L2',target_slot_l2_norms=norms.cpu().tolist(),
                     applied_slot_l2_norms=actual.cpu().tolist(),max_relative_norm_error=float(relative.max()))
    elif intervention=='swap_all9':bank=donor.clone()
    elif intervention in ['right_anchor31','wrong_anchor31']:bank[:,0]=anchor
    elif intervention=='roundtrip_all9':
        values=[]
        for index in range(9):
            image=adapter.decode(bank[:,index],seed,41+index)
            values.append(adapter.encode(np.clip(image*255,0,255).astype(np.uint8)))
        bank=torch.stack(values,dim=1)
    elif intervention!='sham':raise ValueError(intervention)
    if intervention in ['swap_old8','normmatched_old8']:assert torch.equal(bank[:,-1],before[:,-1])
    if intervention=='swap_latest1':assert torch.equal(bank[:,:-1],before[:,:-1])
    extra['intervention_bank_max_delta']=float((bank-before).abs().max())
    values=[]
    for frame in range(50,96):
        z=adapter.step(bank,inputs.controls[frame-9:frame+1],seed,frame)
        values.append(z[0,0].cpu().numpy());bank=torch.cat([bank,z],1)[:,-9:]
    return np.asarray(values),bank.cpu().numpy(),extra


def run_counterfactual(manifest_path,checkpoint,probes,output,kind,condition,training_seed,length=40,generated_probe=None,sampling_seed=0,extra_controls=False):
    if length not in [0,18,40]:raise ValueError('Registered counterfactual lengths are0/18/40')
    manifest=read_json(manifest_path);pairs=[p for p in manifest['pairs'] if p['kind']==kind]
    assert len(pairs)==manifest['config']['pairs_per_kind']
    probe_file=resolve_probe(probes,kind)
    probe=FrozenProbe(probe_file)
    generated=GeneratedProbe(generated_probe) if generated_probe else None
    output=Path(output)/kind/condition/f'trainseed{training_seed}'
    if sampling_seed:output=output/f'sampling{sampling_seed}'
    output=output/f'L{length}';output.mkdir(parents=True,exist_ok=True)
    adapter=IWSAdapter(f'sim_{kind}_{condition}',checkpoint=checkpoint);model_hash=sha256(checkpoint)
    source_hashes={}
    for pair in pairs:
        for source in pair['members']:
            root=Path(source['output']);digest=sha256(root/'episode.npz')
            assert digest==read_json(root/'metadata.json')['episode_sha256']
            source_hashes[str(root)]=digest
    inputs_signature=specification_hash(dict(model_sha256=model_hash,config_sha256=adapter.metadata['config_sha256'],
            manifest_sha256=sha256(manifest_path),probe_sha256=sha256(probe_file),generated_probe_sha256=sha256(generated_probe) if generated_probe else None,
            kind=kind,condition=condition,training_seed=training_seed,sampling_seed=sampling_seed,length=length,
            extra_controls=extra_controls,
            source_sha256=source_hashes,code=code_version()['package_sha256']))
    rows=[]
    for pair in pairs:
        target=output/f'pair{pair["pair"]:02d}'
        if (target/'completion.json').exists():
            record=read_json(target/'completion.json');assert record['model_sha256']==model_hash
            assert record.get('inputs_signature')==inputs_signature,'Changed or legacy inputs: use the original frozen package or a new output root'
            assert all(sha256(target/n)==v for n,v in record['artifacts'].items())
            rows.extend(read_json(target/'scores.json')['rows']);continue
        target.mkdir(parents=True,exist_ok=False)
        inputs=[read_forecast_inputs(source['output'],length) for source in pair['members']]
        assert np.array_equal(inputs[0].controls,inputs[1].controls),'Counterfactual actions differ'
        observed=[];truth=[]
        for source in pair['members']:
            with np.load(Path(source['output'])/'episode.npz') as data:
                image=data['rgb_clean'][32:32+length].copy();image[:,8:120,8:120]=127;observed.append(image)
                truth.append(data['material_positions_3d'][32:96].copy())
        identical=np.array_equal(*observed)
        if length and not identical:
            write_json(target/'failure.json',dict(reason='actual masked observations differ',max_pixel_difference=int(np.max(np.abs(observed[0].astype(int)-observed[1].astype(int))))))
            raise ValueError('Counterfactual observation equality failed; no posthoc mask adjustment')
        before=dict(adapter.counts)
        baselines=[];banks=[]
        for value in inputs:
            z,bank=native_forecast(adapter,value,sampling_seed=sampling_seed);baselines.append(z);banks.append(bank)
        anchors=[adapter.encode(value.rgb_prefix[31]) for value in inputs]
        pair_rows=[];artifacts=[]
        for member in range(2):
            base=baselines[member];other=1-member
            interventions=(['native','sham','swap_old8','swap_all9','roundtrip_all9','right_anchor31','wrong_anchor31']
                           if length else ['native','sham','roundtrip_all9'])
            if extra_controls and length:interventions+=['swap_latest1','normmatched_old8']
            for intervention in interventions:
                if intervention=='native':
                    values=base[18:];final=banks[member][71];extra={}
                else:
                    values,final,extra=_resume(adapter,torch.from_numpy(banks[member][49]).to(adapter.device),inputs[member],sampling_seed,
                            intervention,anchors[other if intervention=='wrong_anchor31' else member],
                            torch.from_numpy(banks[other][49]).to(adapter.device))
                if intervention=='sham':assert np.array_equal(values,base[18:]),'Sham replay differs'
                if intervention=='swap_all9':assert np.array_equal(values,baselines[other][18:]),'Complete state swap does not reproduce donor'
                reference_prediction=probe.image(values)[:,:probe.points*3].reshape(46,probe.points,3)
                if generated:
                    from .probes import pooled
                    prediction=generated.predict('current',pooled(values))[:,:24].reshape(46,8,3)
                else:prediction=reference_prediction
                error=np.linalg.norm(prediction-truth[member][18:],axis=-1)/probe.scale
                donor_error=np.linalg.norm(prediction-truth[other][18:],axis=-1)/probe.scale
                # Physical reference is exclusively a scoring target, never an intervention value.
                row=dict(pair=pair['pair'],member=member,source_seed=pair['members'][member]['seed'],regime=pair['regime'],
                         intervention=intervention,condition=condition,training_seed=training_seed,sampling_seed=sampling_seed,length=length,
                         epe50_71=float(np.minimum(error[:22],1).mean()),epe72_95=float(np.minimum(error[22:],1).mean()),
                         donor_epe50_71=float(np.minimum(donor_error[:22],1).mean()),
                         post_intervention5_epe=float(np.minimum(error[:5],1).mean()),
                         one_step50_epe=float(np.minimum(error[0],1).mean()),
                         first_unmasked5_epe=float(np.minimum(error[32+length-50:32+length-45],1).mean()) if 32+length>=50 else None,
                         reference_domain_epe50_71=float(np.minimum(np.linalg.norm(reference_prediction[:22]-truth[member][18:40],axis=-1)/probe.scale,1).mean()),
                         latent_difference_from_native=float(np.abs(values-base[18:]).mean()),**extra)
                pair_rows.append(row)
                path=target/f'member{member}_{intervention}.npz'
                np.savez_compressed(path,latents=values,source_frame_ids=np.arange(50,96))
                artifacts.append(path.name)
        bank_distance={str(frame):float(np.mean(np.abs(banks[0][frame]-banks[1][frame]))) for frame in [31,35,40,49,50,71]}
        write_json(target/'scores.json',dict(rows=pair_rows,kind=kind,pair=pair,length=length,sampling_seed=sampling_seed,masked_observations_identical=identical if length else None,
                   controls_identical=True,bank_mean_absolute_differences=bank_distance,
                   physical_state_contrast50_m=float(np.linalg.norm(truth[0][18]-truth[1][18],axis=-1).mean()),
                   intervention_frame=50,sham_exact=True,model=adapter.metadata,code=code_version(),
                   operation_counts={k:adapter.counts[k]-before.get(k,0) for k in adapter.counts},
                   primary_readout_domain='generated native states' if generated else 'observed/reference images',
                   access=f'Visible RGB0..31 then native forecasting; external masked observations[32,{32+length}) audited but never injected; L0 is codec control',
                   intervention_scope='swap_old8/normmatched_old8 fix latest/actions/slots/noise; swap_latest1 fixes older8/actions/noise; swap_all9 and roundtrip change latest too; anchors are observed frame31 RGB only'))
        artifacts.append('scores.json')
        write_json(target/'completion.json',dict(status='completed',model_sha256=model_hash,inputs_signature=inputs_signature,artifacts={n:sha256(target/n) for n in artifacts}))
        rows.extend(pair_rows)
        write_json(output/'worker.json',dict(status='running',completed_pairs=pair['pair']+1,planned_pairs=len(pairs)))
        print(f'COUNTERFACTUAL {kind} {condition} seed{training_seed} pair{pair["pair"]}',flush=True)
    write_json(output/'report.json',dict(status='completed',kind=kind,condition=condition,training_seed=training_seed,
               pairs=len(pairs),length=length,sampling_seed=sampling_seed,extra_controls=extra_controls,rows=rows,manifest_sha256=sha256(manifest_path),model_sha256=model_hash,
               probe_sha256=sha256(probe_file),generated_probe_sha256=sha256(generated_probe) if generated_probe else None,source_sha256=source_hashes,code=code_version(),
               independent_unit='Disjoint physical source pair; two members, interventions, model seeds and sampling seeds are repeated measures'))
    write_json(output/'worker.json',dict(status='completed',completed_pairs=len(pairs),planned_pairs=len(pairs)))
