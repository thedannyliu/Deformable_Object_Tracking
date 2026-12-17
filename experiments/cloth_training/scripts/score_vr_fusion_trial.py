"""Frozen paired VR evaluation of the separate-cost adapter before and after training."""
import argparse
import csv
import fcntl
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np
from summarize_vr_wan_alltracker import AUDIT, FROZEN, score

ROOT=Path('/storage/ice-shared/cs8803dml/Deformable-Tracking/results')
OUT=ROOT/'vr_wan_separate_cost_496'
CONTROL=ROOT/'wan_domain_comparison/score_992'
METRICS={'AJ':'average_jaccard','delta_avg':'average_pts_within_thresh','OA':'occlusion_accuracy'}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write_json(path,data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
    tmp.replace(path)


def write_report(stage, report):
    summary = report['summary']
    lines = [
        '# VR-Folding 分開計算匹配分數實驗',
        '',
        '每個 checkpoint 均測試同一批 96 件保留衣物，每件有純色與紋理兩段影片。各外觀內對影片等權平均。AJ、δ avg 與 OA 都以百分比表示。',
        '',
        '| WAN-1.3B + AllTracker | 純色 AJ | 純色 δ avg | 純色 OA | 紋理 AJ | 紋理 δ avg | 紋理 OA |',
        '|---|---:|---:|---:|---:|---:|---:|',
    ]
    models = [('lora','原接法，起點 496 步'), ('before','新接法，起點 496 步'),
              ('kubric','原接法，Kubric 續訓至 992 步'), ('vr','原接法，VR 續訓至 992 步')]
    if stage == 'after':
        models.append(('after','新接法，VR 續訓至 992 步'))
    for key, label in models:
        cells = [f"{summary[c]['scores'][key][metric]:.2f}" for c in ('uniform','texture') for metric in METRICS]
        lines.append('| ' + ' | '.join([label, *cells]) + ' |')
    lines += ['', '兩個 VR 實驗從同一個 LoRA checkpoint 出發。新接法將 WAN 與 RGB 的局部匹配分數分別正規化後學習融合，沿用 AllTracker 的追蹤頭。這是依公開 CoTracker3 版本設計的實驗接法，作者 WAN + AllTracker 的確切融合實作尚待核實。']
    if stage == 'after':
        timing = report['training']
        seconds = round(timing['last_update_end'] - timing['first_update_start'])
        lines += ['', f"新接法在 {', '.join(timing['devices'])} 從第一次更新到最後一次更新共 {seconds // 60} 分 {seconds % 60} 秒。兩個 VR 實驗各追加 496 次更新，使用相同影片順序與裁切種子，batch 1。以下為 AJ 的配對差（百分點）及 95% 區間，以衣物為單位，在各類別內重抽樣 2,000 次。每組各一個訓練種子。", '',
                  '| 比較 | 純色 | 紋理 |','|---|---:|---:|']
        for key,label in [('initial adapter effect','起點新接法 − 原接法'),('training gain','新接法訓練後 − 訓練前'),('vs matched VR','同為 VR 續訓 992 步，新接法 − 原接法')]:
            cells = []
            for condition in ('uniform','texture'):
                mean, low, high = summary[condition]['paired_pp'][key]['AJ']
                cells.append(f'{mean:+.2f} [{low:+.2f}, {high:+.2f}]')
            lines.append('| ' + ' | '.join([label,*cells]) + ' |')
    path = OUT / (stage + '_summary.md')
    temp = path.with_suffix('.tmp')
    temp.write_text('\n'.join(lines) + '\n')
    temp.replace(path)


def summarize(stage):
    control_csv=CONTROL/'paired_scores.csv'
    assert sha(control_csv)==json.loads((CONTROL/'comparison.json').read_text())['score_csv_sha256']
    with control_csv.open() as f:reference={r['clip']:r for r in csv.DictReader(f)}
    stages=['before'] if stage=='before' else ['before','after']
    checkpoints={key:sha(OUT/(key+'.pt')) for key in stages}
    models=['lora','vr','kubric']+stages
    rows=[]
    for p in sorted((FROZEN/'queue/alltracker').glob('*.json')):
        item=json.loads(p.read_text())
        if item['split']!='evaluation':continue
        clip=item['clip'];ref=reference[clip];folder=AUDIT/item['path']
        row={k:item[k] for k in ('clip','source_group','category','condition')}
        for k,file in [('rgb','rgb.npy'),('query','queries.json'),('gt','gt.npz')]:
            key=k+'_sha256'
            assert sha(folder/file)==item[key]==ref[key]
            row[key]=ref[key]
        qs=json.loads((folder/'queries.json').read_text())
        q=np.array([[x['frame_id'],x['x'],x['y']] for x in qs],np.float32)
        with np.load(folder/'gt.npz') as gt:
            for old in ('lora','vr','kubric'):
                for k in METRICS:row[old+'_'+k]=float(ref[old+'_'+k])
            for key in stages:
                path=OUT/key/(clip+'.npz')
                with np.load(path) as pred:
                    assert str(pred['checkpoint_sha256'])==checkpoints[key]
                    assert all(str(pred[k])==item[k] for k in ('rgb_sha256','query_sha256'))
                    np.testing.assert_array_equal(pred['queries'],q)
                    np.testing.assert_array_equal(pred['point_ids'],gt['point_ids'])
                    assert pred['tracks'].shape==(item['frames'],16,2) and np.isfinite(pred['tracks']).all()
                    assert np.isfinite(pred['visibility_and_confidence']).all()
                    np.testing.assert_array_equal(pred['visible'],pred['visibility_and_confidence'].prod(-1)>=.6)
                    result=score(gt,pred,q,(256,256))
                    for k,v in METRICS.items():row[key+'_'+k]=result[v]
                    row[key+'_prediction_sha256']=sha(path)
        rows.append(row)
    assert len(rows)==192 and set(reference)=={r['clip'] for r in rows}
    summary={}
    for c in ('uniform','texture'):
        group=sorted((r for r in rows if r['condition']==c),key=lambda r:(r['category'],r['source_group']))
        assert len({r['source_group'] for r in group})==96 and list(Counter(r['category'] for r in group).values())==[24]*4
        idx=(24*np.arange(4)[None,:,None]+np.random.default_rng(0).integers(24,size=(2000,4,24))).reshape(2000,96)
        values={m:{k:100*np.array([r[m+'_'+k] for r in group]) for k in METRICS} for m in models}
        table={m:{k:float(a.mean()) for k,a in vals.items()} for m,vals in values.items()}
        tests={'initial adapter effect':('before','lora')}
        if stage=='after':tests.update({'training gain':('after','before'),'vs matched VR':('after','vr'),'gain difference':('after','before','vr','lora')})
        ci={}
        for name,terms in tests.items():
            ci[name]={}
            for k in METRICS:
                d=values[terms[0]][k]-values[terms[1]][k]
                if len(terms)==4:d=d-(values[terms[2]][k]-values[terms[3]][k])
                ci[name][k]=[d.mean(),*np.quantile(d[idx].mean(1),[.025,.975]).tolist()]
        summary[c]=dict(scores=table,paired_pp=ci)
    path=OUT/(stage+'_paired_scores.csv')
    tmp=path.with_suffix('.tmp')
    with tmp.open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    tmp.replace(path)
    report=dict(assets=96,clips=192,checkpoints=checkpoints,control_csv_sha256=sha(control_csv),csv_sha256=sha(path),
                model_code_sha256=sha(Path(__file__).with_name('vr_fusion_trial.py')),summary=summary)
    if stage == 'after':
        report['training'] = json.loads((OUT/'training.json').read_text())
        assert report['training']['updates'] == 496 and report['training']['before_sha256'] == checkpoints['before']
    write_report(stage, report)
    write_json(OUT/(stage+'_scores.json'),report)
    print(json.dumps(summary),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('stage',choices=['before','after'])
    stage=p.parse_args().stage
    with (OUT/'scoring.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        summarize(stage)
