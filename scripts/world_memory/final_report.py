"""Source-level, complete-cohort E4–E6 tables; never turn submitted jobs into results."""
from collections import defaultdict
from pathlib import Path
import csv
import numpy as np

from .core import ROOT,read_json,sha256,write_json,code_version


def _effect(values):
    values=np.asarray(values,dtype=float);assert len(values)>=2 and np.isfinite(values).all()
    rng=np.random.default_rng(20261027)
    bootstrap=values[rng.integers(0,len(values),(10000,len(values)))].mean(1)
    permuted=(values[None]*rng.choice([-1,1],(10000,len(values)))).mean(1)
    return dict(independent_sources=len(values),mean_difference=float(values.mean()),
                ci95_low=float(np.quantile(bootstrap,.025)),ci95_high=float(np.quantile(bootstrap,.975)),
                permutation_p=float((np.count_nonzero(np.abs(permuted)>=abs(values.mean()))+1)/10001))


def _holm(rows):
    order=sorted(range(len(rows)),key=lambda index:rows[index]['permutation_p']);last=0.
    for rank,index in enumerate(order):
        last=max(last,min(1.,rows[index]['permutation_p']*(len(rows)-rank)))
        rows[index]['holm_adjusted_p']=last


def _csv(path,rows):
    if not rows:raise ValueError('Empty result table')
    with Path(path).open('w') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)


def _source_summary(grouped,expected_sources=100):
    output=[]
    for key,values in sorted(grouped.items()):
        assert len(values)==expected_sources and all(len(v)==3 for v in values.values()),'Source/seed completeness failed'
        per_source=np.asarray([np.mean(v) for _,v in sorted(values.items())]);effect=_effect(per_source)
        output.append(dict(kind=key[0],condition=key[1],method=key[2],length=key[3],window=key[4],
                           sources=expected_sources,model_seeds=3,mean=effect['mean_difference'],ci95_low=effect['ci95_low'],ci95_high=effect['ci95_high']))
    return output


def _h2(config,e4,e6):
    covariates={};strata=defaultdict(lambda:defaultdict(list))
    for kind in ['rigid','rope']:
        manifest=read_json(ROOT/config['cohorts'][kind]['dataset_manifest']);scale=.36 if kind=='rigid' else .6
        for source in manifest['sources']:
            if source['kind']!=kind or source['split']!='test':continue
            name=f'{kind}/{source["regime"]}/{source["seed"]}'
            with np.load(Path(source['output'])/'episode.npz') as data:
                displacement=float(np.linalg.norm(data['material_positions_3d'][50]-data['material_positions_3d'][31],axis=-1).mean()/scale)
                known=data['visibility_known'][32:72];vis=data['point_visible_clean'][32:72]
                fraction=float(vis[known].mean()) if known.any() else 0.
                contacts=int(np.count_nonzero(data['contact_count'][32:72]))
            key=(source['regime'],int(np.digitize(displacement,[.01,.05,.15])),int(np.digitize(fraction,[.25,.75])),int(np.digitize(contacts,[1,6])))
            covariates[name]=dict(source=source,normalized_displacement31_50=displacement,known_clean_visibility=fraction,contact_steps32_72=contacts,stratum=key)
            strata[key][kind].append(name)
    common={key:value for key,value in strata.items() if min(len(value.get(k,[])) for k in ['rigid','rope'])>=3}
    rows=[]
    for method in ['native_generated_bank_probe','ff','gru','slots']:
        grouped=e4 if method=='native_generated_bank_probe' else e6
        model='generated_bank_trained_probe' if grouped is e4 else method
        for length in [18,40]:
            deltas={kind:{name:float(np.mean(v)-np.mean(grouped[(kind,'occlusion',model,0,'all32_95')][name]))
                         for name,v in grouped[(kind,'occlusion',model,length,'all32_95')].items()} for kind in ['rigid','rope']}
            rng=np.random.default_rng(20261027);bootstrap={}
            for kind in ['rigid','rope']:
                values=np.asarray(list(deltas[kind].values()));assert len(values)==100
                bootstrap[kind]=values[rng.integers(0,100,(10000,100))].mean(1)
            difference=bootstrap['rope']-bootstrap['rigid']
            row=dict(method=method,length=length,unmatched_rope_minus_rigid=float(np.mean(list(deltas['rope'].values()))-np.mean(list(deltas['rigid'].values()))),
                     unmatched_ci95_low=float(np.quantile(difference,.025)),unmatched_ci95_high=float(np.quantile(difference,.975)),
                     common_support_strata=len(common),matched_rigid_sources=sum(len(v['rigid']) for v in common.values()),
                     matched_rope_sources=sum(len(v['rope']) for v in common.values()),matched_rope_minus_rigid=None,matched_ci95_low=None,matched_ci95_high=None)
            if common:
                actual=0.;samples=np.zeros(10000);weight_sum=0
                for values in common.values():
                    weight=min(len(values[k]) for k in ['rigid','rope']);weight_sum+=weight
                    means={};resampled={}
                    for kind in ['rigid','rope']:
                        values_array=np.asarray([deltas[kind][name] for name in values[kind]])
                        means[kind]=values_array.mean();resampled[kind]=values_array[rng.integers(0,len(values_array),(10000,len(values_array)))].mean(1)
                    actual+=weight*(means['rope']-means['rigid']);samples+=weight*(resampled['rope']-resampled['rigid'])
                row.update(matched_rope_minus_rigid=float(actual/weight_sum),matched_ci95_low=float(np.quantile(samples/weight_sum,.025)),matched_ci95_high=float(np.quantile(samples/weight_sum,.975)))
            rows.append(row)
    return rows,dict(covariates=covariates,strata=[dict(stratum=key,rigid=len(value.get('rigid',[])),rope=len(value.get('rope',[])),common=key in common) for key,value in strata.items()],
                     interpretation='Conditional descriptive contrasts; geometry, planar constraints, contact paths and codec calibration prevent an unconditional deformability effect')


def final_report(config_path,output):
    config=read_json(config_path);root=ROOT/config['output'];output=Path(output);output.mkdir(parents=True,exist_ok=False)
    workers=[]
    for kind in ['rigid','rope']:
        for seed in range(3):
            path=root/'workers'/f'{kind}_seed{seed}.json';worker=read_json(path)
            assert worker['status']=='completed' and len(worker['completed'])==19
            workers.append(dict(kind=kind,seed=seed,worker_sha256=sha256(path),config_sha256=worker['config_sha256']))
    assert len({w['config_sha256'] for w in workers})==1 and workers[0]['config_sha256']==sha256(config_path)
    e4=defaultdict(lambda:defaultdict(list));e6=defaultdict(lambda:defaultdict(list))
    h1=[];h3=[];validation_controls={};e4_selected={};e6_index={};counts={}
    for kind in ['rigid','rope']:
        for seed in range(3):
            validation=read_json(root/'e4/validation'/kind/f'seed{seed}/report.json')
            report=read_json(root/'e4/test'/kind/f'seed{seed}/report.json')
            assert report['cases']==1800 and report['independent_sources']==100
            candidates=['action_only','action_matched64','last_seen_estimated','velocity_estimated','generated_shuffled_trained_probe']
            scores={name:np.mean([r['epe_normalized_clipped'] for r in validation['rows'] if r['condition']=='occlusion' and r['length']==18 and r['window']=='masked' and r['method']==name]) for name in candidates}
            selected=min(scores,key=scores.get);validation_controls[f'{kind}_seed{seed}']=dict(selected=selected,scores=scores)
            for row in report['rows']:
                if row['window'] not in ['all32_95','masked','first_unmasked5']:continue
                key=(kind,row['condition'],row['method'],row['length'],row['window'])
                e4[key][row['source_id']].append(row['epe_normalized_clipped'])
                if row['condition']=='occlusion' and row['length']==18 and row['window']=='masked':
                    e4_selected[(kind,seed,row['source_id'],row['method'])]=row['epe_normalized_clipped']
            for method in config['memory_methods']:
                path=root/'e6/forecasts'/kind/f'seed{seed}'/method/'test/report.json'
                memory=read_json(path);assert memory['status']=='completed' and memory['independent_sources']==100 and memory['lengths']==config['test_lengths']
                for row in memory['rows']:
                    if row['window'] not in ['all32_95','masked','first_unmasked5']:continue
                    e6[(kind,'occlusion',method,row['length'],row['window'])][row['source_id']].append(row['epe_normalized_clipped'])
                    e6_index[(kind,seed,row['source_id'],method,row['length'],row['window'])]=row['epe_normalized_clipped']
    for kind in ['rigid','rope']:
        sources=sorted(e4[(kind,'occlusion','generated_bank_trained_probe',18,'masked')])
        values=[]
        for source in sources:
            values.append(np.mean([e4_selected[(kind,s,source,'generated_bank_trained_probe')]-e4_selected[(kind,s,source,validation_controls[f'{kind}_seed{s}']['selected'])] for s in range(3)]))
        h1.append(dict(hypothesis='H1',kind=kind,method='generated_bank_trained_probe',comparison='validation_selected_control',length=18,window='masked',**_effect(values)))
        for method in ['gru','slots']:
            for length in [18,40]:
                effects=[np.mean([e6_index[(kind,s,source,method,length,'masked')]-e6_index[(kind,s,source,'ff',length,'masked')] for s in range(3)]) for source in sources]
                h3.append(dict(hypothesis='H3',kind=kind,method=method,comparison='ff',length=length,window='masked',**_effect(effects)))
    _holm(h1);_holm(h3)
    cf=defaultdict(lambda:defaultdict(list));bank_rows=[]
    for kind in ['rigid','rope']:
        for seed in range(3):
            for condition in ['clean','occlusion']:
                for length in [0,40]:
                    report=read_json(root/'e5'/kind/condition/f'trainseed{seed}'/f'L{length}/report.json')
                    assert report['status']=='completed' and report['pairs']==40
                    native={(r['pair'],r['member']):r for r in report['rows'] if r['intervention']=='native'}
                    for row in report['rows']:
                        for window,field in [('50_71','epe50_71'),('72_95','epe72_95')]:
                            cf[(kind,condition,length,row['intervention'],window)][row['pair']].append(row[field]-native[(row['pair'],row['member'])][field])
                    for path in (root/'e5'/kind/condition/f'trainseed{seed}'/f'L{length}').glob('pair*/scores.json'):
                        detail=read_json(path)
                        assert detail['sham_exact'] and (length==0 or detail['masked_observations_identical'])
                        for frame,distance in detail['bank_mean_absolute_differences'].items():
                            bank_rows.append(dict(kind=kind,seed=seed,condition=condition,length=length,pair=detail['pair']['pair'],frame=int(frame),mean_absolute_bank_difference=distance))
    cf_summary=[]
    for key,pairs in sorted(cf.items()):
        assert len(pairs)==40 and all(len(v)==6 for v in pairs.values())
        cf_summary.append(dict(kind=key[0],condition=key[1],length=key[2],intervention=key[3],window=key[4],
                               **_effect([np.mean(v) for _,v in sorted(pairs.items())])))
    e4_summary=_source_summary(e4);e6_summary=_source_summary(e6)
    h2,h2_support=_h2(config,e4,e6)
    _csv(output/'E4_SOURCE_SUMMARY.csv',e4_summary);_csv(output/'E6_SOURCE_SUMMARY.csv',e6_summary)
    _csv(output/'PRIMARY_HYPOTHESES.csv',h1+h3);_csv(output/'E5_PAIRED_EFFECTS.csv',cf_summary);_csv(output/'E5_BANK_DISTANCES.csv',bank_rows)
    _csv(output/'H2_COMMON_SUPPORT.csv',h2);write_json(output/'H2_SUPPORT_AUDIT.json',h2_support)
    write_json(output/'report.json',dict(status='completed_primary_cohort',workers=workers,h1=h1,h3=h3,
               validation_control_selection=validation_controls,counterfactual=cf_summary,h2=h2,code=code_version(),
               scope='Complete source-level primary E4-E6 results; secondary ratio/cloth/tracker/transfer arms have separate completion status',
               confidence='10000source bootstrap;95% intervals unadjusted; primary p-values Holm corrected within H1/H3 families',
               independent_sources_per_kind=100,counterfactual_pairs_per_kind=40,model_training_seeds=3))
    _plot(output,e4_summary,e6_summary)
    lines=['# Primary E4–E6 measured results','',
           'All six workers completed19registered stages. Each kind has100independent test sources; three model seeds are repeated measurements. The40counterfactual pairs per kind use disjoint sources.',
           '', 'Effects below are normalized EPE differences; negative favors the named method. Intervals are source-bootstrap95%, p-values Holm-adjusted within each hypothesis family.', '',
           '| Hypothesis | Kind | Method | Length | Difference [95% CI] | Adjusted p |','|---|---|---|---:|---:|---:|']
    for row in h1+h3:
        lines.append(f'| {row["hypothesis"]} | {row["kind"]} | {row["method"]} | {row["length"]} | {row["mean_difference"]:.5f} [{row["ci95_low"]:.5f}, {row["ci95_high"]:.5f}] | {row["holm_adjusted_p"]:.5f} |')
    lines.extend(['','[Frozen statistical rules](STATISTICAL_PROTOCOL.md) govern interpretation. Successful fitting or completion does not imply memory improvement; negative contrasts remain results.',
                  '', 'Rigid uses V3 planar physics; rope uses V1 articulated geometry. Different contact paths and geometry limit causal object-type claims. Probes are spatially pooled and cannot prove absence of all information. Added memory supervision is matched against FF; the original backbone comparison has a different supervision budget.',
                  '', 'Tables and plots are reproducible with `python -m scripts.world_memory final-report`. Local machine-readable evidence: `'+str(output)+'`. Original-idea secondary arms remain separately tracked in EXECUTION.md.'])
    (output/'PRIMARY_RESULTS.md').write_text('\n'.join(lines)+'\n')
    print(f'PRIMARY REPORT {output}',flush=True)


def _plot(output,e4,e6):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(2,2,figsize=(12,8),constrained_layout=True)
    for column,kind in enumerate(['rigid','rope']):
        for method in ['generated_bank_trained_probe','action_only','last_seen_estimated','velocity_estimated']:
            rows=sorted([r for r in e4 if r['kind']==kind and r['condition']=='occlusion' and r['window']=='all32_95' and r['method']==method],key=lambda r:r['length'])
            line,=axes[0,column].plot([r['length'] for r in rows],[r['mean'] for r in rows],marker='.',label=method)
            axes[0,column].fill_between([r['length'] for r in rows],[r['ci95_low'] for r in rows],[r['ci95_high'] for r in rows],color=line.get_color(),alpha=.15)
        for method in ['ff','gru','slots']:
            rows=sorted([r for r in e6 if r['kind']==kind and r['window']=='all32_95' and r['method']==method],key=lambda r:r['length'])
            line,=axes[1,column].plot([r['length'] for r in rows],[r['mean'] for r in rows],marker='.',label=method)
            axes[1,column].fill_between([r['length'] for r in rows],[r['ci95_low'] for r in rows],[r['ci95_high'] for r in rows],color=line.get_color(),alpha=.15)
        for row in range(2):
            axes[row,column].set(title=f'{kind}: '+('frozen probes' if row==0 else 'matched memory methods'),xlabel='Occlusion duration (frames)',ylabel='Source-macro normalized EPE');axes[row,column].legend(fontsize=7);axes[row,column].grid(alpha=.2)
    fig.savefig(output/'PRIMARY_RESULTS.png',dpi=180);fig.savefig(output/'PRIMARY_RESULTS.svg');plt.close(fig)
