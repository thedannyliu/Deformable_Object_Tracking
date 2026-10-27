"""Audited summaries of the registered ratio, tracker, task and cloth extensions."""
from collections import defaultdict,Counter
from pathlib import Path
import shutil,subprocess,json

from .core import ROOT,read_json,write_json,sha256,code_version
from .final_report import _effect,_csv
from .cohort_audit import audit_cohort
from .cloth_campaign import collect_cloth
from .secondary_audit import audit_ratio,audit_tracker,audit_transfer


def _summary(rows,keys,metric,expected_sources,allow_missing=False):
    grouped=defaultdict(lambda:defaultdict(list))
    for row in rows:
        source=row.get('source_id',row.get('source_group'))
        group=grouped[tuple(row[key] for key in keys)]
        if row[metric] is not None:group[source].append(row[metric])
    result=[]
    for key,sources in sorted(grouped.items()):
        assert len(sources)<=expected_sources
        if not allow_missing:assert len(sources)==expected_sources,'Incomplete independent-source set'
        values=[sum(v)/len(v) for v in sources.values()]
        effect=_effect(values) if len(values)>=2 else dict(mean_difference=values[0] if values else None,ci95_low=None,ci95_high=None)
        result.append(dict(zip(keys,key),metric=metric,sources=len(sources),total_physical_sources=expected_sources,mean=effect['mean_difference'],
                           ci95_low=effect['ci95_low'],ci95_high=effect['ci95_high']))
    return result


def _audit_artifacts(root,expected_cases,reported_rows):
    paths=list(Path(root).glob('**/completion.json'))
    assert len(paths)==expected_cases,f'Incomplete secondary case set: {len(paths)}/{expected_cases}'
    for path in paths:
        record=read_json(path)
        assert record['status']=='completed'
        assert all(sha256(path.parent/name)==digest for name,digest in record['artifacts'].items())
    actual_rows=[read_json(path.parent/'run.json')['score'] for path in paths]
    assert Counter(json.dumps(row,sort_keys=True) for row in actual_rows)==Counter(json.dumps(row,sort_keys=True) for row in reported_rows),'Summary rows differ from audited case records'
    return dict(cases=len(paths),all_artifact_hashes_passed=True)


def collect_secondary(primary_config,cloth_config,output,promote=False):
    output=Path(output);output.mkdir(parents=True,exist_ok=False);audits={};ratio=[];tracker=[];transfer=[]
    try:
        assert read_json(ROOT/'results/world_memory/primary_report_v3/COMPLETION.json')['status']=='passed'
        from .validation_competence import assess
        assess(primary_config,output/'validation_competence')
        from .counterfactual_supplement import collect_supplement
        collect_supplement(primary_config,ROOT/'results/world_memory/e5_supplement_v1',output/'e5_supplement')
        pose_root=ROOT/'results/world_memory/rigid_pose_v1'
        assert read_json(pose_root/'report.json')['status']=='completed'
        audits['rigid_pose']=dict(report_sha256=sha256(pose_root/'report.json'))
        visual=read_json(ROOT/'results/world_memory/visual_review_v1/report.json')
        assert visual['status']=='completed' and all(sha256(item['path'])==item['sha256'] for item in visual['artifacts'])
        audits['visual_review']=dict(report_sha256=sha256(ROOT/'results/world_memory/visual_review_v1/report.json'),
                                     artifacts=len(visual['artifacts']),selection_rule=visual['selection_rule'])
        for kind in ['rigid','rope']:
            root=ROOT/f'results/world_memory/secondary/ratios/{kind}'
            report=read_json(root/'report.json');assert report['status']=='completed' and report['cases']==680
            audits[f'ratio_{kind}']=_audit_artifacts(root,680,report['rows']);ratio.extend(report['rows'])
            audits[f'ratio_{kind}']['independent_readback']=audit_ratio(root,primary_config,kind)
            root=ROOT/f'results/world_memory/secondary/tracker/{kind}'
            report=read_json(root/'report.json');assert report['status']=='completed' and report['cases']==320
            audits[f'tracker_{kind}']=_audit_artifacts(root,320,report['rows']);tracker.extend(report['rows'])
            audits[f'tracker_{kind}']['independent_readback']=audit_tracker(root,primary_config,kind)
        for model in ['bimanual_rope_cam1','single_grasp_cam0','bimanual_sweep_cam0']:
            root=ROOT/f'results/world_memory/secondary/transfer/{model}'
            report=read_json(root/'report.json');assert report['status']=='completed' and report['cases']==60
            audits[model]=_audit_artifacts(root,60,report['rows']);transfer.extend(report['rows'])
            audits[model]['independent_readback']=audit_transfer(root)
        _csv(output/'RATIO_SOURCE_SUMMARY.csv',_summary(ratio,['kind','condition','workspace_fraction','length'],'epe_all',20))
        _csv(output/'TRACKER_SOURCE_SUMMARY.csv',_summary(tracker,['kind','model','condition'],'pck4_clean_visible',20))
        _csv(output/'TRANSFER_SOURCE_SUMMARY.csv',_summary(transfer,['model','condition'],'rgb_mse',5))
        extra=[]
        for metric in ['first_unmasked5_epe','first_unmasked15_epe','recovery_eligible_point_fraction','sustained_accurate_fraction','restricted_delay10_frames']:
            extra.extend(_summary(ratio,['kind','condition','workspace_fraction','length'],metric,20,allow_missing=True))
        _csv(output/'RATIO_REAPPEARANCE_SUMMARY.csv',extra)
        extra=[]
        for metric in ['first_unmasked5_pck4','first_unmasked15_pck4','covered_pck4','visibility_accuracy','coverage','recovery_eligible_point_fraction','sustained_accurate_fraction','restricted_delay10_frames']:
            extra.extend(_summary(tracker,['kind','model','condition'],metric,20,allow_missing=True))
        _csv(output/'TRACKER_REAPPEARANCE_SUMMARY.csv',extra)
        _csv(output/'TRANSFER_REAPPEARANCE_SUMMARY.csv',_summary(transfer,['model','condition'],'first_reveal50_64_mse',5))
        trajectory_root=ROOT/'results/world_memory/trajectory_diagnostics_v1'
        trajectory=read_json(trajectory_root/'report.json');assert trajectory['status']=='completed' and trajectory['config_sha256']==sha256(primary_config)
        shutil.copyfile(trajectory_root/'TRAJECTORY_DIAGNOSTICS.csv',output/'TRAJECTORY_DIAGNOSTICS.csv')
        audits['trajectories']=dict(report_sha256=sha256(trajectory_root/'report.json'),events_sha256=sha256(trajectory_root/'events.json'))
        cost_rows=[]
        for kind in ['rigid','rope']:
            path=ROOT/'results/world_memory/cost_diagnostics_v1'/kind/'report.json';cost=read_json(path)
            assert cost['status']=='passed' and cost['rows'] and len(cost['rows'])==12
            assert len({model['adapter']['gpu'] for model in cost['models']})==1
            assert sha256(Path(cost['validation_source']['output'])/'episode.npz')==cost['source_sha256']
            for model in cost['models']:assert sha256(model['readout_path'])==model['readout_sha256']
            for row in cost['rows']:cost_rows.append(dict(row,gpu=cost['models'][0]['adapter']['gpu']))
            audits['cost_'+kind]=dict(report_sha256=sha256(path),gpu=cost['models'][0]['adapter']['gpu'])
        _csv(output/'E6_COST_REPEATS.csv',cost_rows)
        collect_cloth(cloth_config,output/'cloth')
        audits['cloth']=audit_cohort(cloth_config,output/'cloth_independent_audit')
        write_json(output/'COMPLETION.json',dict(status='passed',audits=audits,primary_config_sha256=sha256(primary_config),
                   cloth_config_sha256=sha256(cloth_config),code=code_version(),
                   scope='Registered ratio/tracker/released-task/cloth extensions; no manipulation or uncalibrated real-textile claim'))
        lines=['# 原始想法延伸實驗結果','',
               'Ratio、WM→tracker、released-task sensitivity與cloth cohort已完成，通過case數量與artifact hash驗收；cloth位置另做獨立重算。',
               '', '各表先在physical source內平均重複量測；ratio/tracker每類20sources，released task每個5sources，cloth40test sources、3training seeds。',
               '', 'Workspace比例不等於物體遮擋率；tracker結果只驗證2D下游誤差。Published mini-val sensitivity不是未見任務zero-shot泛化。Cloth為無彎曲剛度的不可伸長三角sheet，不代表已校準真實紡織材料。',
               '', '結果表另含first-unmasked15、連續5步準確／10步censoring、eligibility、各材料點與geometry-only誤差，以及同GPU的E6_COST_REPEATS.csv。Final-track threshold delay不代表online availability；native forecast沒有重新注入感測RGB。',
               '', '結果表：RATIO_SOURCE_SUMMARY.csv、TRACKER_SOURCE_SUMMARY.csv、TRANSFER_SOURCE_SUMMARY.csv、CLOTH_PRIMARY_EFFECTS.csv、RIGID_POSE_SUMMARY.csv與E5_L18_NOISE_CONTROLS.csv。',
               '', '完整來源、方法與claim限制見EXPERIMENTS_zh_TW.md；這些延伸不改寫已凍結的主test假說。']
        (output/'SECONDARY_RESULTS_zh_TW.md').write_text('\n'.join(lines)+'\n')
        if promote:
            destination=ROOT/'docs/experiments/2026-10-27-world-memory';files=[]
            for path in (list(output.glob('*.csv'))+[output/'SECONDARY_RESULTS_zh_TW.md',output/'COMPLETION.json']
                         +list((output/'cloth').glob('*.csv'))+list((output/'e5_supplement').glob('*.csv'))
                         +list((output/'validation_competence').glob('*.csv'))+[pose_root/'RIGID_POSE_SUMMARY.csv']):
                name='SECONDARY_COMPLETION.json' if path.name=='COMPLETION.json' else path.name
                shutil.copyfile(path,destination/name);files.append(str((destination/name).relative_to(ROOT)))
            branch=subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip()
            if branch=='research/world-memory-20261027' and subprocess.run(['git','diff','--cached','--quiet'],cwd=ROOT).returncode==0:
                subprocess.run(['git','add','--',*files],cwd=ROOT,check=True)
                subprocess.run(['git','commit','-m','Record audited world-memory extension results'],cwd=ROOT,check=True)
        print('SECONDARY COLLECTION PASSED',output,flush=True)
    except Exception as error:
        write_json(output/'FAILED.json',dict(status='failed',error=str(error),code=code_version()));raise
