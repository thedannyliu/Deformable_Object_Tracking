"""Independent artifact audit and source-macro pretrained summaries."""
from collections import defaultdict
from pathlib import Path

import numpy as np

from .core import read_json,sha256,specification_hash,write_json
from .data import load_episode
from .evaluate import observation_metrics


def report(campaign,output,stages=None):
    root=Path(campaign).resolve();output=Path(output)
    manifest=read_json(root/'manifest.json')
    stages=stages or ['E1a','E1b','E2']
    selected=[r for r in manifest['runs'] if r['stage'] in stages]
    rows=[];missing=[];sources={};latents={}
    for spec in selected:
        folder=root/'runs'/spec['id']
        if not (folder/'completion.json').exists():
            missing.append(spec['id']);continue
        completion=read_json(folder/'completion.json')
        signature=specification_hash({'manifest':manifest['specification_sha256'],'run':spec})
        if signature!=completion['signature']:
            raise ValueError('Run signature differs')
        for name,value in completion['artifacts'].items():
            if sha256(folder/name)!=value:raise ValueError(f'Artifact changed: {folder/name}')
        run=read_json(folder/'run.json')
        for k,v in manifest['models'][spec['task']].items():
            assert run['model'][k]==v
        pred=np.load(folder/'predictions.npz');rgb=np.load(folder/'predicted_rgb.npy')
        frames=pred['source_frame_ids'];z=pred['latents']
        expected=np.arange(32,33 if spec['stage']=='E1b' else 96)
        assert np.array_equal(frames,expected) and np.isfinite(z).all()
        assert run['operation_counts']['dynamics']==len(frames)
        assert run['operation_counts']['attention']>0
        key=(spec['task'],spec['episode'])
        if key not in sources:sources[key]=load_episode(*key)
        independent=observation_metrics(rgb,sources[key].rgb[frames])
        stored=read_json(folder/'metrics.json')
        assert abs(independent['mse']-stored['mse'])<1e-12
        assert run['operation_counts']['encoder']==(64 if spec['stage']=='E2' else 0)
        if spec['stage']=='E1a' and spec['history']==9:
            latents[(spec['task'],spec['episode'],spec['seed'])]=z[0]
        if spec['stage']=='E1b' and spec['condition']=='sham':
            baseline=latents[(spec['task'],spec['episode'],spec['seed'])]
            assert np.max(np.abs(z[0]-baseline))<1e-5
        rows.append(dict(spec,mse=stored['mse'],psnr=stored['psnr_mean_db'],
                         elapsed_seconds=run['elapsed_seconds'],gpu=run['model']['gpu']))
    grouped=defaultdict(lambda:defaultdict(list))
    for row in rows:
        condition=row['condition']+(f"_L{row['length']}" if 'length' in row else '')
        grouped[(row['stage'],row['task'],condition)][row['episode']].append(row['mse'])
    table=[]
    for (stage,task,condition),by_source in sorted(grouped.items()):
        values=[float(np.mean(v)) for _,v in sorted(by_source.items())]
        table.append(dict(stage=stage,task=task,condition=condition,source_macro_mse=float(np.mean(values)),
                          independent_sources=len(values),source_mse=values,runs=sum(map(len,by_source.values()))))
    result=dict(status='completed' if not missing else 'incomplete',manifest_sha256=sha256(root/'manifest.json'),
                planned=len(selected),audited=len(rows),missing=missing,table=table,rows=rows,
                scope='development observation-prediction diagnostics; no material/physical GT claims')
    output.mkdir(parents=True,exist_ok=True)
    write_json(output/'report.json',result)
    lines=['# Pretrained memory diagnostics','',f"Status: {result['status']}; audited {len(rows)}/{len(selected)} planned branches.",'',
           'MSE is source-macro after averaging paired sampling seeds. Mini val sources are development diagnostics.','',
           '| Stage | Task | Condition | RGB MSE | Sources | Runs |','|---|---|---|---|---|---|']
    lines += [f"| {r['stage']} | {r['task']} | {r['condition']} | {r['source_macro_mse']:.7f} | {r['independent_sources']} | {r['runs']} |" for r in table]
    (output/'REPORT.md').write_text('\n'.join(lines)+'\n')
    print(f"AUDITED {len(rows)}/{len(selected)} status={result['status']}",flush=True)
    return result


def plot_diagnostics(evidence):
    import csv
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    evidence=Path(evidence)
    with (evidence/'E1_SUMMARY.csv').open() as stream:rows=list(csv.DictReader(stream))
    e2=read_json(evidence/'E2_ANALYSIS.json')['first_unmasked_before_injection']
    fig,axes=plt.subplots(1,2,figsize=(10,3.8),constrained_layout=True)
    colors={'pusht':'#8f3f9b','bimanual_rope':'#1769aa'}
    labels={'pusht':'Released PushT','bimanual_rope':'Released Rope'}
    for task in colors:
        points=sorted([(int(r['condition'].replace('history','')),float(r['source_macro_mse'])) for r in rows if r['stage']=='E1a' and r['task']==task])
        axes[0].plot(*zip(*points),marker='o',color=colors[task],label=labels[task])
        for location,style in [('object','-'),('background','--')]:
            values=sorted([(r['length'],r['paired_clean_delta_roi_mse']) for r in e2 if r['task']==task and r['location']==location])
            axes[1].plot(*zip(*values),style,marker='o',color=colors[task],label=f'{labels[task]}: {location}')
    axes[0].set(title='E1: joint temporal-context stress',xlabel='Effective latent history',ylabel='Source-macro RGB MSE',xticks=[1,2,5,9])
    axes[1].set(title='E2: first unmasked frame, before injection',xlabel='Artificial occlusion steps',ylabel='Object-ROI MSE minus matched clean',xticks=[4,9,18])
    axes[1].axhline(0,color='gray',lw=.7)
    for axis in axes:axis.grid(alpha=.2);axis.legend(fontsize=8)
    fig.suptitle('Pretrained input diagnostics: E1 n=5 / E2 n=2 development sources per task',fontsize=11)
    for suffix in ['png','svg']:fig.savefig(evidence/f'E1_E2_DIAGNOSTICS.{suffix}',dpi=180)
    plt.close(fig)
