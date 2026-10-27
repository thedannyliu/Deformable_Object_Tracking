"""Validation-only check of ordinary dynamics/readout competence before memory claims."""
from collections import defaultdict
from pathlib import Path
import numpy as np
from .core import ROOT,read_json,write_json,sha256,code_version
from .final_report import _effect,_csv


def assess(config_path,output,allow_partial=False):
    config=read_json(config_path);root=ROOT/config['output'];output=Path(output);output.mkdir(parents=True,exist_ok=False)
    grouped=defaultdict(lambda:defaultdict(list));selection=[];inputs=[];controls={};incomplete=[]
    for kind in ['rigid','rope']:
        for seed in range(3):
            path=root/'e4/validation'/kind/f'seed{seed}/report.json';report=read_json(path)
            assert report['status']=='completed' and report['split']=='val' and report['independent_sources']==100
            inputs.append(dict(path=str(path),sha256=sha256(path)))
            rows=[r for r in report['rows'] if r['length']==0 and r['window']=='all32_95']
            for condition in ['clean','occlusion']:
                for regime in sorted({r['regime'] for r in rows}):
                    subset=[r for r in rows if r['condition']==condition and r['regime']==regime]
                    lookup={(r['source_id'],r['method']):r['epe_normalized_clipped'] for r in subset}
                    sources=sorted({r['source_id'] for r in subset})
                    means={method:float(np.mean([lookup[source,method] for source in sources]))
                           for method in ['last_seen_estimated','velocity_estimated']}
                    selected=min(means,key=means.get)
                    selection.append(dict(kind=kind,seed=seed,condition=condition,regime=regime,selected_control=selected,scores=means))
                    for method in ['generated_current_trained_probe','generated_bank_trained_probe']:
                        for source in sources:
                            grouped[kind,condition,regime,method,'validation_selected_last_seen_or_velocity'][source].append(lookup[source,method]-lookup[source,selected])
                    for source in sources:controls[kind,seed,condition,source]=(regime,lookup[source,selected],lookup[source,'oracle_last_seen_GT'])
        for method in config['memory_methods']:
            paths=[root/'e6/forecasts'/kind/f'seed{seed}/{method}/val/report.json' for seed in range(3)]
            missing=[seed for seed,path in enumerate(paths) if not path.exists()]
            if missing:
                if not allow_partial:raise RuntimeError(f'Incomplete validation memory group: {kind}/{method} seeds{missing}')
                incomplete.append(dict(kind=kind,method=method,missing_seeds=missing));continue
            for seed,path in enumerate(paths):
                report=read_json(path);assert report['status']=='completed' and report['split']=='val' and report['independent_sources']==100
                inputs.append(dict(path=str(path),sha256=sha256(path)))
                rows=[r for r in report['rows'] if r['length']==0 and r['window']=='all32_95'];assert len(rows)==100
                for row in rows:
                    source=row['source_id'];regime,baseline,oracle=controls[kind,seed,'occlusion',source]
                    for name,control in [('validation_selected_last_seen_or_velocity',baseline),('privileged_GT_last_seen',oracle)]:
                        grouped[kind,'occlusion',regime,method,name][source].append(row['epe_normalized_clipped']-control)
    rows=[]
    for key,sources in sorted(grouped.items()):
        assert all(len(v)==3 for v in sources.values())
        effect=_effect([float(np.mean(v)) for v in sources.values()])
        rows.append(dict(kind=key[0],condition=key[1],regime=key[2],method=key[3],comparison=key[4],**effect,
                         mean_advantage_exceeds_001=effect['mean_difference']<-.01))
    _csv(output/'CLEAN_VALIDATION_COMPETENCE.csv',rows)
    write_json(output/'report.json',dict(status='partial_validation_diagnostic' if incomplete else 'completed_validation_diagnostic',rows=rows,control_selection=selection,
               incomplete_memory_groups=incomplete,
               input_hashes=inputs,code=code_version(),
               interpretation='Descriptive validation-only L0 dynamics/readout check; last-seen/CV selected on the same validation set, so intervals are diagnostic, not confirmatory. GT last-seen is a privileged evaluator-only control. Memory models have matched extra train-only state supervision, unlike native IWS. A poor moving clean baseline prevents attributing errors solely to memory capacity. No primary model/readout/test rule changed.'))
    return rows
