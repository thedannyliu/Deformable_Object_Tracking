"""Export complete, provenance-checked quantitative tables for the progress deck.

Reads completed artifacts only. No inference, GT edits, new candidate pools,
threshold changes or significance claims. Means preserve their original units.
"""
import csv
import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path

from update_research_results import collect, LABELS, DATASETS, interval

ROOT=Path(__file__).resolve().parents[1]
DOC=ROOT/'docs/presentations/progress_20261013'
ORDER=['vggt_tapip3d_continuous','cotracker3_online','bootstapir','alltracker',
       'tapnextpp','trackon2','trackon2_dinov3','trackonr']
PUBLIC_ORDER=['alltracker','cotracker3_online','tapnextpp','trackon2','trackon2_dinov3','trackonr','verifier_custom4']
CLIPS=[('aloha_high_ep000_5to10','Paper'),('youtube_cloth','Shirt'),('youtube_wipe_table','Wipe'),
       ('rigid_yellow_block','Block'),('rigid_patterned_tray','Tray'),('rigid_rubiks_cube','Cube')]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def pct(x):return 'N/A' if x is None else f'{100*x:.2f}'
def table(headers,rows):
    return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+
                     ['| '+' | '.join(map(str,r))+' |' for r in rows])
def write_csv(path, rows):
    buf=io.StringIO();writer=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)
    path.write_text(buf.getvalue())


def build():
    snapshot=collect()
    assert snapshot['matched_complete'] and snapshot['cues_complete']
    assert len(snapshot['public_summary'])==21
    original_path=ROOT/'results/common_metrics.json'
    original=json.loads(original_path.read_text())
    original_by={m['id']:m for m in original['methods']}
    new={(r['clip'],r['model']):r for r in snapshot['six_sparse']}
    six=[]
    for model in ORDER:
        for clip,_ in CLIPS:
            if model in original_by:
                m=original_by[model]['per_clip'][clip];n=m['position_count'];v=m['pck']['4'];good=round(n*v)
                assert abs(good-n*v)<1e-6
                reference=original_by[model]['details'][clip]['reference_sha256']
                registry=json.loads((ROOT/'results/tracker_comparison_jobs.json').read_text())['clips'][clip]
                assert reference==sha(ROOT/registry['reference'])
                assert original_by[model]['details'][clip]['query_sha256']==sha(ROOT/registry['queries'])
                source=str(original_path.relative_to(ROOT))
            else:
                row=new[clip,model];n=row['visible_samples'];good=row['correct_at4'];v=row['pck4'];source='completed six-clip evaluator via collect()'
            assert n==new[clip,'tapnextpp']['visible_samples']
            six.append(dict(clip=clip,model=model,visible_samples=n,correct_at4=good,pck4=v,aggregation='visible-sample micro within clip; all six are development',source=source))
    public=[]
    for r in snapshot['public_summary']:
        row=dict(dataset=r['dataset'],model=r['model'],aggregation='held-out source macro')
        for metric in ['pck4','correct_visible4','large_displacement_pck4','AJ_RD']:
            stat=r.get(metric)
            row[metric]=None if stat is None else stat['mean']
            row[metric+'_sources']=0 if stat is None else stat['groups']
            row[metric+'_ci95_low']=None if stat is None or stat.get('ci95') is None else stat['ci95'][0]
            row[metric+'_ci95_high']=None if stat is None or stat.get('ci95') is None else stat['ci95'][1]
        public.append(row)
    cue_path=ROOT/'results/material_cue_controls_20261013/fresh_review/report.json'
    cues=json.loads(cue_path.read_text())
    cue_conditions=[]
    for condition in ['uniform','texture','uniform_hold3','texture_hold3']:
        union=[r for r in cues['union'] if r['condition']==condition and r['copy']=='last']
        assert len(union)==12
        for model in ['tapnextpp','trackonr','GT union of two candidates']:
            rows=union if model.startswith('GT') else [r for r in cues['rows'] if r['condition']==condition and r['copy']=='last' and r['model']==model]
            assert len(rows)==12
            values=[r['metrics']['moving']['pck4'] if model.startswith('GT') else r['metrics']['large_displacement_pck4'] for r in rows]
            assert all(v is not None for v in values)
            counts=[r['metrics']['moving']['count'] if model.startswith('GT') else r['metrics']['large_displacement_count'] for r in rows]
            cue_conditions.append(dict(condition=condition,model=model,moving_pck4=sum(values)/len(values),source_count=len(values),
                                       visible_moving_samples=sum(counts),aggregation='fresh asset-motion macro; last copy; secondary descriptive condition means'))
    inputs=dict(snapshot['sources'])
    inputs[str(original_path.relative_to(ROOT))]=sha(original_path)
    inputs['results/tracker_comparison_jobs.json']=sha(ROOT/'results/tracker_comparison_jobs.json')
    result=dict(updated_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'),scope='completed-artifact reporting only; no new inference or GT changes',
                original_six_models=ORDER,public_models=PUBLIC_ORDER,six_sparse=six,public=public,public_summary=snapshot['public_summary'],
                six_dense=snapshot['six_dense'],late_restart=snapshot['late_restart'],candidate_ceiling=snapshot['candidate_ceiling'],
                stationary=snapshot['stationary'],paired_effects=snapshot['matched_effects'],verifier_effects=snapshot['verifier_effects'],
                cue_conditions=cue_conditions,cue_primary=snapshot['cue_primary'],statuses=snapshot['statuses'],input_sha256=inputs)
    DOC.mkdir(parents=True,exist_ok=True)
    (DOC/'quantitative_results.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    write_csv(DOC/'six_clip_pck4.csv',six);write_csv(DOC/'public_benchmark_metrics.csv',public);write_csv(DOC/'cue_condition_means.csv',cue_conditions)
    lines=['# 進度報告：完整量化結果',f'\n更新：{result["updated_utc"]}。從已完成、hash驗證的原始報表匯出；沒有新增推論，也沒有重選threshold／GT。',
           '\n百分比均為PCK4或相應指標；差值pp為百分點。原六片是每片內可見樣本micro，公開benchmark為source macro，兩者不混池。',
           '\n## 原六片：八模型同一稀疏GT',
           '\n單人標註、全部development；visible denominators固定，沒有逐影格插值。人眼「95%／90分」不是此表的計算分數。']
    by={(r['model'],r['clip']):r for r in six}
    lines.append(table(['Model']+[label for _,label in CLIPS],[[LABELS[m]]+[pct(by[m,c]['pck4']) for c,_ in CLIPS] for m in ORDER]))
    lines.append('\n可見位置樣本數：'+', '.join(f'{label}={by[ORDER[0],c]["visible_samples"]}' for c,label in CLIPS)+'。完整correct／denominator見six_clip_pck4.csv。')
    lines.append('\n## 公開benchmark：位置、可用性、移動與re-detection')
    lines.append('\nPCK4：每軸normalize到256，距離嚴格<4；hidden預測仍評位置，missing算失敗。Moving：離初始GT至少16 normalized pixels；不是速度或純形變。AJ_RD沿用官方函式，僅完整已知reference；N/A不填0。每個metric的n與95% descriptive bootstrap CI分列。')
    for dataset,label in DATASETS.items():
        group={r['model']:r for r in snapshot['public_summary'] if r['dataset']==dataset}
        lines.extend(['\n### '+label,table(['Model','PCK4 [95%CI]; n','Correct+visible4 [95%CI]; n','Moving PCK4 [95%CI]; n','AJ_RD [95%CI]; n'],
                      [[LABELS[m]]+[interval(group[m].get(k)) for k in ['pck4','correct_visible4','large_displacement_pck4','AJ_RD']] for m in PUBLIC_ORDER])])
    lines.append('\nDOT有20個held-out motions但moving只有1，CI不可估；Robo整體n29、moving n20、AJ_RD n23；VR三層皆n8，屬探索性。Custom4是offline四教師pool，不是Track-On-R單模型或完整官方ensemble。')
    lines.append('\n## 配對比較：訓練系統與verifier')
    rows=[[DATASETS[r['dataset']],r['comparison'],interval(r['effect'],True)] for r in snapshot['matched_effects'] if r['dataset']!='DOT']
    rows += [[DATASETS[r['dataset']],'Custom4 verifier − AllTracker',interval(r['verifier_minus_baseline_pck4'],True)] for r in snapshot['verifier_effects'] if r['baseline']=='alltracker' and r['dataset']!='DOT']
    lines.append(table(['Dataset','Paired contrast','PCK4 difference [95%CI]; n'],rows))
    lines.append('\n這是source-paired探索性比較，不隔離單一encoder或訓練因素；未作全比較familywise顯著性主張。')
    lines.append('\n## 擦桌密集GT：位置與false-hidden分開')
    dense={(r['method'],r['window']):r['metrics'] for r in snapshot['six_dense']}
    rows=[]
    for model in ORDER:
        a=dense[model,'wipe_motion_138_198'];b=dense[model,'wipe_reappearance_282_306']
        rows.append([LABELS[model],f'{round(a["pck"]["4"]*a["position_count"])}/{a["position_count"]}',f'{a["false_hidden_count"]}/{a["visible_gt"]}',
                     f'{round(b["pck"]["4"]*b["position_count"])}/{b["position_count"]}',f'{b["false_hidden_count"]}/{b["visible_gt"]}'])
    lines.append(table(['Model','138–198 correct/n','false-hidden/n','282–306 correct/n','false-hidden/n'],rows))
    lines.append('\n同一283–306、排除oracle anchor282，原AllTracker／CoTracker3均0/24；GT282＋fresh state均24/24且visible；hold282為0/24。GT明顯移動，支持局部traceability，不能當automatic recovery／pure memory因果或306之後成功。')
    lines.append('\n## 四候選pool的GT診斷上限')
    lines.append(table(['Dataset','Overall union PCK4','Moving union PCK4'],[[DATASETS[r['dataset']],interval(r['oracle_candidate_pck4']),interval(r['moving_oracle_pck4'])] for r in snapshot['candidate_ceiling']]))
    lines.append('\n僅AllTracker、CoTracker3、TAPNext++、DINOv2 Track-On2；不含DINOv3／R。逐幀GT選擇是privileged，不是連續部署軌跡；不能把它與不同六模型pool的差距歸因於selector。')
    lines.append('\n## 材料紋理 × 重複更新：四條件實際分數')
    lookup={(r['condition'],r['model']):r for r in cue_conditions}
    lines.append(table(['Condition','TAPNext++ moving PCK4','Track-On-R moving PCK4','Two-candidate GT union moving PCK4'],
                       [[c]+[pct(lookup[c,m]['moving_pck4']) for m in ['tapnextpp','trackonr','GT union of two candidates']] for c in ['uniform','texture','uniform_hold3','texture_hold3']]))
    lines.append('\n全部12新assets；source macro，重複影格用last copy投回原timestamps，整個query影格排除；每source sample count在CSV內。這些condition mean是secondary描述，不把每個條件的差異都當確認性主張。')
    lines.append(table(['Prespecified primary contrast','Moving union effect (pp)','Family-adjusted 97.5% CI (pp)','Sources'],
                       [[r['comparison'],f'{100*r["effect"]["mean"]:+.2f}',f'[{100*r["effect"]["familywise_ci"][0]:+.2f}, {100*r["effect"]["familywise_ci"][1]:+.2f}]',r['effect']['groups']] for r in snapshot['cue_primary']]))
    lines.append('\n人工紋理支持此合成條件的候選覆蓋增加，不保證真實材料身分或transfer；重複影格沒有新增物理觀察，也同时改compute和memory時間跨度，不是純FPS。')
    lines.append('\n次要描述：uniform1→uniform3，TAPNext++ moving PCK4為5.60→0.74%，Track-On-R為9.53→12.10%；不同模型方向不一致。兩候選聯集13.50→12.56%的primary區間跨0，不能推成所有模型都無效。Texture1聯集24.47%，texture3為13.65%；紋理收益呈更新條件依賴，尚未隔離state／memory原因。')
    lines.append('\n## 完成狀態與可重現性')
    lines.append(table(['Batch','Complete / planned'],[[r['batch'],f'{r["counts"].get("completed",0)+r["counts"].get("cached",0)}/{r["expected"]}'] for r in snapshot['statuses']]))
    lines.append('\n來源hash、unrounded數值與分母：[quantitative_results.json](quantitative_results.json)；[六片CSV](six_clip_pck4.csv)、[benchmark CSV](public_benchmark_metrics.csv)、[材料條件CSV](cue_condition_means.csv)。')
    (DOC/'QUANTITATIVE_RESULTS_zh_TW.md').write_text('\n\n'.join(lines)+'\n')
    print('QUANTITATIVE TABLES: 48 clip-model scores; 21 public system summaries; 12 cue condition-system means; sealed sources verified')
    return result


if __name__=='__main__':build()
