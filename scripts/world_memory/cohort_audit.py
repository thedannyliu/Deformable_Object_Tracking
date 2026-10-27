"""Independent artifact/position recomputation after all registered workers finish."""
from pathlib import Path
import numpy as np
from .core import ROOT,read_json,write_json,sha256,code_version


def audit_cohort(config_path,output):
    config=read_json(config_path);root=ROOT/config['output'];counts={};source_cache={}
    def reference(source):
        path=Path(source['output'])
        if str(path) not in source_cache:
            metadata=read_json(path/'metadata.json')
            assert sha256(path/'episode.npz')==metadata['episode_sha256']
            with np.load(path/'episode.npz') as data:xyz=data['material_positions_3d'][32:96].copy()
            source_cache[str(path)]=(xyz,metadata['point_ids'])
        return source_cache[str(path)]
    expected_sources=config.get('test_sources_per_kind',100)
    lengths=len(config.get('test_lengths',[0,4,5,9,10,18,20,36,40]))
    for kind in config['cohorts']:
        scale=.36 if kind=='rigid' else .6
        cases=list((root/'e4/test_forecasts'/kind).glob('*/trainseed*/sampling0/test/*/seed*/L*/completion.json'))
        assert len(cases)==2*3*expected_sources*lengths
        for path in cases:
            record=read_json(path);folder=path.parent
            assert record['status']=='completed' and all(sha256(folder/name)==digest for name,digest in record['artifacts'].items())
            run=read_json(folder/'run.json');ops=run['operation_counts']
            assert ops['encoder']==9 and ops['dynamics']==64 and ops['attention']==704 and ops['decoder']==192
            source=run['source'];xyz,ids=reference(source)
            with np.load(folder/'reference.npz') as data:
                assert np.array_equal(data['source_frame_ids'],np.arange(32,96)) and np.array_equal(data['xyz'],xyz)
        counts[f'{kind}_baseline_test_cases']=len(cases)
        memory=list((root/'e6/forecasts'/kind).glob('seed*/*/test/*/seed*/L*/completion.json'))
        assert len(memory)==len(config.get('memory_methods',['ff','gru','slots']))*3*expected_sources*lengths
        for index,path in enumerate(memory):
            folder=path.parent;completion=read_json(path)
            assert all(sha256(folder/name)==digest for name,digest in completion['artifacts'].items())
            scores=read_json(folder/'scores.json');ops=scores['native_operation_counts']
            assert ops['encoder']==32 and ops['dynamics']==64 and ops['attention']==704 and ops['decoder']==192 and scores['memory_updates']==96
            target,ids=reference(scores['source']);length=scores['length']
            with np.load(folder/'predictions.npz') as data:
                prediction=data['xyz'];assert prediction.shape==target.shape==(64,8,3)
                assert np.array_equal(data['source_frame_ids'],np.arange(32,96)) and data['point_ids'].tolist()==ids
            valid=np.isfinite(prediction).all(-1)
            distance=np.sqrt(np.sum((prediction-target)**2,axis=-1))/scale
            errors=np.minimum(np.where(valid,distance,1.),1.)
            expected={'all32_95':np.ones(64,bool),'first_unmasked5':(np.arange(64)>=length)&(np.arange(64)<length+5)}
            if length:expected['masked']=np.arange(64)<length
            for window,frames in expected.items():
                row=next(r for r in scores['rows'] if r['window']==window)
                assert abs(float(errors[frames].mean())-row['epe_normalized_clipped'])<1e-7
                assert abs(float(valid[frames].mean())-row['coverage'])<1e-7
            if (index+1)%500==0:print(f'AUDIT {kind} memory {index+1}/{len(memory)}',flush=True)
        counts[f'{kind}_memory_test_cases']=len(memory)
        if not config.get('counterfactual_manifest'):continue
        pairs=list((root/'e5'/kind).glob('*/trainseed*/L*/pair*/completion.json'));assert len(pairs)==480
        for path in pairs:
            record=read_json(path);folder=path.parent
            assert all(sha256(folder/name)==digest for name,digest in record['artifacts'].items())
            detail=read_json(folder/'scores.json');assert detail['sham_exact']
            if detail['length']==40:assert detail['masked_observations_identical'] and detail['controls_identical']
        counts[f'{kind}_counterfactual_pair_cases']=len(pairs)
    write_json(Path(output)/'audit.json',dict(status='passed',counts=counts,unique_physical_test_sources=len(source_cache),code=code_version(),
               counterfactual_audited=bool(config.get('counterfactual_manifest')),
               scope='All registered test artifact hashes, native operation counts, source-frame/point IDs and independently recomputed memory EPE/coverage; E4 reference/cache integrity; E5 exact-sham/equality records when registered'))
    return counts


def collect_primary(config_path,output,promote=False):
    import shutil,subprocess
    from .final_report import final_report
    output=Path(output)
    try:
        config=read_json(config_path);root=ROOT/config['output']
        from .pipeline import stage_names
        from .core import specification_hash
        for kind in ['rigid','rope']:
            for seed in range(3):
                worker=root/'workers'/f'{kind}_seed{seed}.json'
                if worker.exists() and read_json(worker)['status']=='completed':continue
                stages=[]
                for name in stage_names():
                    path=root/'stages'/f'{kind}_seed{seed}_{name}.json';record=read_json(path)
                    assert record['status']=='completed' and record['specification_sha256']==specification_hash(config)
                    stages.append(dict(name=name,path=str(path),sha256=sha256(path),slurm_job_id=record.get('slurm_job_id')))
                write_json(worker,dict(status='completed',completed=stage_names(),stages=stages,config_sha256=sha256(config_path),
                           aggregation='19completed stage records; phases used distinct GPU allocations of the registered class',code=code_version()))
        final_report(config_path,output)
        counts=audit_cohort(config_path,output/'independent_audit')
        write_json(output/'COMPLETION.json',dict(status='passed',counts=counts,code=code_version(),
                   scope='Primary E4-E6 cohort only; original-idea secondary arms remain separately tracked'))
        if promote:
            destination=ROOT/'docs/experiments/2026-10-27-world-memory';promoted=[]
            for source in output.iterdir():
                if source.suffix not in ['.md','.csv','.png','.svg'] and source.name not in ['COMPLETION.json']:continue
                shutil.copyfile(source,destination/source.name);promoted.append(str((destination/source.name).relative_to(ROOT)))
            for source,name in [(output/'report.json','PRIMARY_EVIDENCE.json'),(output/'independent_audit/audit.json','PRIMARY_AUDIT.json')]:
                shutil.copyfile(source,destination/name);promoted.append(str((destination/name).relative_to(ROOT)))
            ledger=destination/'EXECUTION.md';text=ledger.read_text();replacements={
                '| E3 |':'| E3 | Paired physical GT and clean/occlusion baselines | Primary completed: rope V1 / planar rigid V3; invalid rigid V1/V2 retained; PRIMARY_RESULTS.md |',
                '| E4 |':'| E4 | Frozen reference/generated probes and controls | Primary completed:100test sources/kind,3model seeds,9durations; PRIMARY_RESULTS.md |',
                '| E5 |':'| E5 | Matched hidden worlds and interventions | Primary completed:40disjoint pairs/kind,3model seeds; primary audit passed |',
                '| E6 |':'| E6 | Matched FF/GRU/slots, rigid/deformable and original-idea extensions | Memory cohort completed; ratio/cloth/tracker/transfer secondary arms tracked separately |'}
            ledger.write_text('\n'.join(next((value for prefix,value in replacements.items() if line.startswith(prefix)),line) for line in text.splitlines())+'\n')
            promoted.append(str(ledger.relative_to(ROOT)))
            branch=subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip()
            if branch=='research/world-memory-20261027' and subprocess.run(['git','diff','--cached','--quiet'],cwd=ROOT).returncode==0:
                subprocess.run(['git','add','--',*promoted],cwd=ROOT,check=True)
                subprocess.run(['git','commit','-m','Record independently audited primary world-memory cohort results'],cwd=ROOT,check=True)
            else:write_json(output/'git_not_committed.json',dict(reason='Branch changed or another staged change exists; preserved without staging unrelated work',branch=branch))
    except Exception as error:
        write_json(output/'FAILED.json',dict(status='failed',error=str(error),code=code_version()));raise
