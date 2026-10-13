"""Refresh a compact research evidence document from completed, fingerprinted artifacts.

No inference, GT edits, threshold selection, automatic significance stopping or
Git publication. --watch is bounded and updates local files only on evidence changes.
"""
import argparse, hashlib, json, os, time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / 'results/public_gt_20261013'
CUES = ROOT / 'results/material_cue_controls_20261013'
LABELS = {'alltracker':'AllTracker', 'cotracker3_online':'CoTracker3 online', 'tapnextpp':'TAPNext++', 'trackon2':'Track-On2 DINOv2', 'trackon2_dinov3':'Track-On2 DINOv3', 'trackonr':'Track-On-R', 'verifier_custom4':'Verifier custom4', 'bootstapir':'BootsTAPIR', 'vggt_tapip3d_continuous':'VGGT + TAPIP3D'}
DATASETS = {'DOT':'DOT', 'RoboTAP':'RoboTAP', 'VR-Folding-rendered-material-ray-v2':'VR material-ray-v2'}


def load(path, sources):
    raw = path.read_bytes(); data = json.loads(raw)
    sources[str(path.relative_to(ROOT))] = hashlib.sha256(raw).hexdigest()
    return data


def completed_result(marker, report, sources):
    """A finished prediction subset is not a finished full-batch result."""
    if not marker.exists() or not report.exists(): return None
    record = load(marker, sources)
    if record.get('status') != 'completed': return None
    result = load(report, sources)
    if record.get('report_sha256'):
        assert record['report_sha256'] == sources[str(report.relative_to(ROOT))]
    return result


def pooled_sparse(rows):
    """Micro within clip from point counts; never confuse with point macro."""
    groups = {}
    for row in rows:
        key = (row['clip'], row['method']); m = row['metrics']; n = m['position_count']
        total, good = groups.get(key, (0, 0))
        value = m['pck']['4']
        if n:
            assert value is not None
            hits = n * value
            assert abs(hits - round(hits)) < 1e-6
            good += round(hits)
        groups[key] = (total + n, good)
    return [dict(clip=c, model=m, visible_samples=n, correct_at4=k, pck4=k/n if n else None) for (c,m),(n,k) in sorted(groups.items())]


def interval(stat, pp=False):
    if stat is None: return '不適用'
    unit = ' pp' if pp else '%'; value = f"{100*stat['mean']:.2f}{unit}"
    ci = stat.get('ci95')
    if ci is None: return value + f"（n={stat['groups']}；CI不可估）"
    return value + f" [{100*ci[0]:.2f}, {100*ci[1]:.2f}]（n={stat['groups']}）"


def pct(value): return '不適用' if value is None else f'{100*value:.2f}%'


def collect():
    sources = {}; primary = load(PUBLIC/'primary_review/report.json', sources)
    ceiling = load(PUBLIC/'primary_review/ensemble_candidate_ceiling.json', sources)
    oracle = load(PUBLIC/'primary_review/oracle_pairs.json', sources)
    verifier = completed_result(PUBLIC/'verifier_custom4/completion.json', PUBLIC/'verifier_custom4/review/report.json', sources)
    matched = completed_result(PUBLIC/'dinov3_matching/completion.json', PUBLIC/'dinov3_matching/review/report.json', sources)
    matched_scored = matched or completed_result(PUBLIC/'dinov3_matching/scoring_complete.json', PUBLIC/'dinov3_matching/scored_stage_report.json', sources)
    cues = completed_result(CUES/'completion.json', CUES/'fresh_review/report.json', sources)
    old_six = load(ROOT/'docs/experiments/2026-10-13-relocalization/evaluation.json', sources)
    new_six_path = PUBLIC/'dinov3_matching/six_clips/evaluation.json'
    own_campaign = PUBLIC/'dinov3_matching/six_clips/campaign.json'
    new_six = None
    if new_six_path.exists() and own_campaign.exists():
        camp = load(own_campaign, sources)
        if len(camp['jobs']) == 12 and all(j['status'] in ('completed','cached') for j in camp['jobs']):
            new_six = load(new_six_path, sources)
            assert new_six['review_sha256'] == old_six['review_sha256']
    sparse = pooled_sparse(old_six['sparse'] + (new_six['sparse'] if new_six else []))
    dense = {}; methods = ['tapnextpp','trackon2','trackon2_dinov3','trackonr','alltracker','cotracker3_online','bootstapir','vggt_tapip3d_continuous','auto_no_reset','auto_fixed','auto_history','auto_support']
    for evidence in [old_six] + ([new_six] if new_six else []):
        for row in evidence['dense']:
            if row['method'] in methods:
                key=(row['method'],row['window'])
                if key in dense:
                    assert dense[key]['metrics']['pck']['4'] == row['metrics']['pck']['4'] and dense[key]['metrics']['position_count'] == row['metrics']['position_count']
                dense[key]=row
    statuses = []
    batches = [('原四基線',PUBLIC/'scale/campaign.json',288),('原初始化／oracle',PUBLIC/'controls/campaign.json',188),('校正VR基線',PUBLIC/'vr_ray_v2/campaign.json',40),('校正VR對照',PUBLIC/'vr_ray_v2_controls/campaign.json',36),('CNN verifier',PUBLIC/'verifier_custom4/campaign.json',72),('DINOv3公開smoke',PUBLIC/'dinov3_matching/smoke/campaign.json',6),('DINOv3公開擴展',PUBLIC/'dinov3_matching/scale/campaign.json',138),('DINOv3原六片',own_campaign,12),('材料對照開發',CUES/'development/campaign.json',12),('新材料對照',CUES/'fresh/campaign.json',96)]
    for label, path, expected in batches:
        counts=Counter()
        if path.exists(): counts.update(j['status'] for j in load(path,sources)['jobs'])
        if label == '新材料對照' and (CUES/'fresh_gpu_plan.json').exists():
            plan=load(CUES/'fresh_gpu_plan.json',sources);expected=len(plan['clips'])*len(plan['models'])
        statuses.append(dict(batch=label, expected=expected, counts=dict(counts)))
    summary = matched_scored['summary'] if matched_scored else primary['summary']
    summary = list(summary) + ([s for s in verifier['summary'] if s['model']=='verifier_custom4'] if verifier else [])
    effects = load(PUBLIC/'verifier_custom4/review/verifier_paired_effects.json',sources)['rows'] if verifier else []
    matched_effect_path=PUBLIC/('dinov3_matching/review/matched_effects.json' if matched else 'dinov3_matching/scored_matched_effects.json')
    matched_effects=load(matched_effect_path,sources)['rows'] if matched_scored else []
    if matched_scored and not matched:
        assert sources[str(matched_effect_path.relative_to(ROOT))]==matched_scored['matched_effects_sha256']
    stationary = {}
    for dataset in DATASETS:
        rows=[r for r in primary['rows'] if r['dataset']==dataset and r['split']=='heldout' and r['control']=='exact_frame0_GT' and r['model']=='alltracker']
        values=[r['metrics']['stationary_pck4'] for r in rows]
        stationary[dataset]=dict(mean=sum(values)/len(values),sources=len(values),moving_sources=sum(r['metrics']['large_displacement_count']>0 for r in rows))
    initial_max=max(x for r in primary['rows'] if r['control']=='exact_frame0_GT' for x in r['metrics']['initial_query_error256'])
    exact=[r for r in primary['rows'] if r['control']=='exact_frame0_GT']
    heldout=[r for r in exact if r['split']=='heldout']
    initial_predictions=dict(all_sources_max256=max(v for r in exact for v in r['metrics']['initial_prediction_error256']),heldout_max256=max(v for r in heldout for v in r['metrics']['initial_prediction_error256']),heldout_source_count=len({(r['dataset'],r['source_group']) for r in heldout}))
    late=load(ROOT/'docs/experiments/2026-10-12-identity-pilot/late_requery_comparison.json',sources)
    return dict(statuses=statuses,public_summary=summary,stationary=stationary,candidate_ceiling=ceiling['summary'],oracle_effects=oracle['summary'],verifier_effects=effects,matched_effects=matched_effects,six_sparse=sparse,six_dense=list(dense.values()),late_restart=late['results'],primary_scored_rows=len(primary['rows']),matched_complete=matched is not None,matched_scored=matched_scored is not None,cues_complete=cues is not None,cue_primary=[x for x in cues['contrasts'] if x['primary']] if cues else [],initial_query_roundoff_max256=initial_max,original_four_initial_predictions=initial_predictions,sources=sources)


def document(d, timestamp):
    init=d['original_four_initial_predictions']
    lines=['# Deformable Object Tracking：已完成結果與研究洞見','',f'更新：{timestamp}。本文件由既有評分產生；數據快照與SHA-256見 [results_snapshot.json](../docs/experiments/2026-10-13-research-summary/results_snapshot.json)。','',
    '目前最強的證據指向三個需分開評估的環節：**候選是否包含原材料位置、能否選對、選對後能否持續追蹤且正確判可見**。較高整體PCK尚不足以宣稱已解決翻面／自接觸後的材料身分恢復。','',
    '## 1. 完成與執行中範圍','', '| 批次 | 成功推論／計画總數 | 狀態 |','|---|---:|---|']
    for row in d['statuses']:
        c=row['counts']; done=c.get('completed',0)+c.get('cached',0)
        state='推論完成' if done==row['expected'] else '資料準備／待啟動' if not c else '推論進行中'
        if c.get('failed',0) or c.get('data_unavailable',0):state+='；存在失敗／缺資料，見原始log'
        lines.append(f"| {row['batch']} | {done}/{row['expected']} | {state} |")
    lines += ['',f"主報表有 **{d['primary_scored_rows']} 個評分列**，包含development與多種control，並非同等數量的獨立scene。校正VR與舊版使用相同資產，不重複計為新樣本。",'',
    '推論完成與評分／overlay全流程完成分開：DINOv3公開配對'+('推論、評分與overlay已完成。' if d['matched_complete'] else '整批推論與評分已完成，overlay仍在生成；下表包含已封存的完整macro分數。' if d['matched_scored'] else '全流程尚未完成，未發布整批新模型macro分數。')+'新材料對照全流程'+('已完成。' if d['cues_complete'] else '尚未完成，尚不能對紋理或重複更新的假說下結論。'),'',
    '## 2. 公開GT benchmark數字','',
    'PCK4：每軸縮放至256後距離嚴格小於4；排除query影格，只以GT確定可見且位置有標註的樣本評分。預測hidden仍評位置，缺失算失敗。先在來源內平均，再計source macro；下列為95% descriptive source bootstrap，不將幀或點當獨立實驗。大位移指離初始GT位置至少16 normalized pixels。','',
    'DOT是mesh投影與self-visibility；RoboTAP為split0自訂frame0八點／單camera trial子集，包含fixture與object點；VR是新cloth-only、無手、uniform渲染及校正material-ray-v2 reference。不是三個官方完整benchmark，分數不跨資料集混池。','']
    for dataset, label in DATASETS.items():
        lines += [f'### {label}','','| 方法 | PCK4／95% CI | Correct+visible4 | 大位移PCK4／95% CI | AJ_RD／95% CI |','|---|---|---:|---|---|']
        for r in d['public_summary']:
            if r['dataset']!=dataset:continue
            lines.append(f"| {LABELS.get(r['model'],r['model'])} | {interval(r['pck4'])} | {pct(r['correct_visible4']['mean'])} | {interval(r['large_displacement_pck4'])} | {interval(r.get('AJ_RD'))} |")
        s=d['stationary'][dataset]
        lines += ['',f"固定初始座標的GT-only對照：**{pct(s['mean'])}**（{s['sources']}來源）；大位移分層有{s['moving_sources']}來源。",'']
    lines += ['AJ_RD僅用完全已知visibility／有限GT的位置timeline；沒有合資格事件為不適用，不能填0。DOT大位移n=1無法估CI；DOT garment獨立性未確定，RoboTAP不同trial可能重用物體。VR八個資產仍屬探索性規模，薄殼material reference不認證surface-side或獨立3D身分。','',
    '[完整主結果與run provenance](../docs/experiments/2026-10-13-public-gt/RESULTS.md)；[官方custom4 verifier](../docs/experiments/2026-10-13-public-gt/VERIFIER_RESULTS.md)。Verifier使用完整序列的bidirectional attention，屬offline選擇器；位置最高rank與visibility嚴格多數票分開，其成本須加上四teacher。','',
    '## 3. 候選可用性、oracle與初始化','', '| 四模型GT候選聯集 | 全程PCK4／95% CI | 大位移PCK4／95% CI |','|---|---|---|']
    for row in d['candidate_ceiling']:
        lines.append(f"| {DATASETS.get(row['dataset'],row['dataset'])} | {interval(row['oracle_candidate_pck4'])} | {interval(row['moving_oracle_pck4'])} |")
    lines += ['','此聯集使用GT逐影格選正確候選，是診斷上限，並非learned方法或一致連續軌跡；selector无法創造池內不存在的位置。','', '| GT fresh requery－匹配原query條件 | Sources | PCK4差值／95% CI（pp） |','|---|---:|---|']
    for row in d['oracle_effects']:
        if row['dataset']!='RoboTAP' or row['event_kind']!='reappearance':continue
        e=row['effect'];lines.append(f"| RoboTAP／{LABELS[row['model']]} | {e['groups']} | {interval(e,True)} |")
    lines += ['','兩個Robo效果的CI均跨0，未建立通用重啟收益；也不證明oracle永遠無效。VR僅3個reappearance及2個motion-control來源，不能確認機制。未來GT query與fresh state是privileged干預，同時改變位置、當前外觀與歷史。原始協定另提供12-comparison family-adjusted區間；此處95% CI不是familywise顯著性主張。','',
    f"公開GT的query由同幀GT產生；存成float32後，原始exact條件的最大座標roundoff為 **{d['initial_query_roundoff_max256']:.2e}** normalized pixel。四個原baseline第一幀預測最大誤差在{init['heldout_source_count']}個held-out來源為 **{init['heldout_max256']:.5f}**，連development一起為 **{init['all_sources_max256']:.5f}**。可以排除顯著座標／時間映射錯誤，不能認證feature材料綁定，也不能倒推原六片人工query都正確。",'',
    '預設+8 normalized x-offset會改變實際query點，卻保留原材料GT；大幅掉分主要是annotation-noise敏感度，不能當新模型缺陷。VR固定舊RGB／query／prediction只修visibility時，四模型PCK平均下降10–11pp，是reference／分母校正，不是模型收益。']
    lines += ['', '## 4. 原六部影片：同一稀疏標註的四個新baseline','',
    '全部屬development。以下在每片內按visible GT樣本數pool各點（micro），不使用point-macro或人工主觀評分；不能與上述source-macro混池。Native resolution、temporal access、checkpoint與training不同，DINOv2-vs-DINOv3不是encoder-only ablation。','',
    '| 影片 | 可見GT樣本 | TAPNext++ | Track-On2 DINOv2 | Track-On2 DINOv3 | Track-On-R |','|---|---:|---:|---:|---:|---:|']
    by={(r['clip'],r['model']):r for r in d['six_sparse']}
    clips=[('aloha_high_ep000_5to10','Paper towel'),('youtube_cloth','Shirt folding'),('youtube_wipe_table','Wiping cloth'),('rigid_yellow_block','Yellow block'),('rigid_patterned_tray','Patterned tray'),('rigid_rubiks_cube',"Rubik’s cube")]
    models=['tapnextpp','trackon2','trackon2_dinov3','trackonr']
    for clip,label in clips:
        rows=[by.get((clip,m)) for m in models];counts={r['visible_samples'] for r in rows if r};assert len(counts)==1
        lines.append(f"| {label} | {next(iter(counts))} | "+' | '.join(pct(r['pck4']) if r else '未完成' for r in rows)+' |')
    lines += ['', '## 5. 擦桌密集GT、後續移動與自動重定位','',
    '密集覆核與上表原稀疏v0分開。138–198有37個可見GT樣本，282–306有25個；其餘unknown／occluded不充當visible位置GT。各baseline從原query開始，擦桌初始query為frame102。','',
    '| 模型 | 138–198：PCK4 | false-hidden | 282–306：PCK4 | false-hidden |','|---|---:|---:|---:|---:|']
    dense={(r['method'],r['window']):r['metrics'] for r in d['six_dense']}
    order=['alltracker','cotracker3_online','bootstapir','vggt_tapip3d_continuous','tapnextpp','trackon2','trackon2_dinov3','trackonr']
    for model in order:
        a=dense.get((model,'wipe_motion_138_198'));b=dense.get((model,'wipe_reappearance_282_306'))
        if not a or not b:continue
        lines.append(f"| {LABELS[model]} | {pct(a['pck']['4'])} | {a['false_hidden_count']}/{a['visible_gt']} | {pct(b['pck']['4'])} | {b['false_hidden_count']}/{b['visible_gt']} |")
    lines += ['', '| 同一晚期283–306（排除GT anchor282） | AllTracker | CoTracker3 online |','|---|---:|---:|']
    late={r['model']:r['metrics'] for r in d['late_restart']}
    for condition,label in [('baseline','原始追蹤'),('restart120','120幀GT重啟後延續'),('restart282','282幀GT＋fresh-state重啟'),('hold282','固定282位置、不追蹤')]:
        values=[late[m][condition] for m in ['alltracker','cotracker3_online']]
        lines.append('| '+label+' | '+' | '.join(f"{round(v['pck']['4']*v['position_count'])}/{v['position_count']}；false-hidden {v['false_hidden_count']}/{v['visible_gt']}" for v in values)+' |')
    lines += ['','282–306段的GT移動约285工作像素，固定anchor0/24；fresh restart兩模型均24/24位置正確且visible。這支持該段局部可追蹤性，不是自動恢復、片尾392全程成功或memory原因的證明。25樣本的baseline窗與24樣本的oracle窗不可直接當同一分母；上表晚期比較全部排除282，分母24一致。','',
    '自動no-reset／fixed-search／history／support：兩個密集窗口PCK4皆0。三個搜尋變體top5 recall4為0/37及0/25，整片zero reset、zero new memory admission；history／support未實際啟動。因此不能說「memory或材料關係已被實驗證明無效」。ReTracker兩次公開checkpoint取得失敗，沒有推論／分數。','',
    '[強baseline與候選負結果](../docs/experiments/2026-10-13-relocalization/RESULTS.md)；[晚期重啟](../docs/experiments/2026-10-12-identity-pilot/LATE_REQUERY_RESULTS_zh_TW.md)。','',
    '## 6. 目前證據支持與不支持的洞見','',
    '1. **候選生成是獨立瓶頸。** 校正VR四候選大位移聯集僅10.88%，擦桌自動top5也未包含答案；單純重排序不會補上缺失候選。跨dataset差異仍混合外觀、渲染、GT與動作，不能直接歸因形變。',
    '2. **選對位置與判visible不同。** Verifier的Robo定位95.16%但correct+visible92.47%；VR定位69.18%但correct+visible55.87%。提升PCK不能自動當恢復可用性或材料身分提升。',
    '3. **更強baseline改善部分片段，擦桌問題仍未解。** Track-On-R的Paper towel稀疏PCK為65.82%，但密集擦桌仍0/37、0/25；單片改善沒有跨source因果意義。',
    '4. **benchmark需看任務覆蓋與GT。** DOT近100%而stationary也98.83%；VR參考校正改變分母與分數。數量、整體平均或表面貼合不能單獨證明recovery。',
    '5. **oracle短窗成功不等於持續方法有效。** 新位置／外觀／state共同改變；120幀初始化較早成功卻在後續掉追，必須保留後續移動、失敗與survival評估。','']
    for r in d['verifier_effects']:
        if r['baseline']=='alltracker' and r['dataset'] in ('RoboTAP','VR-Folding-rendered-material-ray-v2'):
            lines.append(f"Verifier−AllTracker，{DATASETS[r['dataset']]}：{interval(r['verifier_minus_baseline_pck4'],True)}。探索性配對比較，未作多比較顯著性主張。")
    if d['matched_effects']:
        lines += ['','配對DINOv3全批次完成後的新增測量（source paired、探索性95% CI；不隔離單一訓練因素）：','']
        for r in d['matched_effects']:lines.append(f"- {DATASETS[r['dataset']]}，{r['comparison']}：{interval(r['effect'],True)}。")
    lines += ['','## 7. 新批次假說驗證與視覺覆核','',
    'H200：固定12新garment資產（6T-shirt／6trousers）、GT／query／camera／light，uniform vs canonical material texture ×1／3次相同影格更新；TAPNext++與Track-On-R，最多96次。初始canonical arrays有12個不同byte hash，不因此宣稱已認證所有simulator抽樣獨立性。',
    'H100：公開72來源的配對DINOv3 Track-On2／Track-On-R，144次推論。R-vs-DINOv3-2共用backbone／architecture／config，仍是不同task-trained checkpoint；不是純encoder或某一訓練因素的因果對照。','',
    '兩個primary效果是材料紋理與重複更新對two-tracker candidate union大位移PCK的影響；source-paired bootstrap10000、family-adjusted97.5% CI、預設有意義效果5pp。重複影格不增加GT樣本或scene數，也沒有新增真實運動觀察；同時改變compute及memory的physical-time span，不能當純FPS效果。人工材質紋理不建立真實cloth transfer。', '']
    if d['cue_primary']:
        lines += ['完整批次完成後的primary對比（GT candidate union，並非部署selector）：','']
        for c in d['cue_primary']:
            effect=c['effect'];ci=effect.get('familywise_ci') if effect else None
            bound='不可估' if ci is None else f'[{100*ci[0]:.2f}, {100*ci[1]:.2f}] pp'
            lines.append(f"- {c['comparison']}：{interval(effect,True)}；family-adjusted97.5% CI {bound}。")
    lines += ['[材料對照協定](../docs/experiments/2026-10-13-material-cues/PROTOCOL.md)。完整批次與新分母在可用後才更新本總结；進度快照不作提早停跑或調參依據。','',
    '- [主benchmark overlay review](../results/public_gt_20261013/primary_review/review.html)',
    '- [custom4 verifier overlay review](../results/public_gt_20261013/verifier_custom4/review/review.html)',
    '- DINOv3與新材料對照的review由各pipeline完成後生成，見各dated RESULTS文件。','',
    '質化review是人工觀察，不直接修改GT。沒有新的材料關係模型訓練、獨立3D材料身分／surface-side驗證或下游manipulation/world-model增益；歷史SpatialTracker僅採[corrected evidence](../docs/experiments/2026-09-17-l40s/SPATIAL_CORRECTION.md)。','',
    '重建本文件：`.venv/bin/python scripts/update_research_results.py`。持續模式只更新本機文件，不自動提交／推送Git、不新增GPU工作；allocation結束後停止。','']
    text='\n'.join(lines)
    for before,after in [('計画','計畫'),('来源','來源'),('无法','無法'),('约285','約285'),('總结','總結')]:text=text.replace(before,after)
    return text


def atomic_write(path, text):
    path.parent.mkdir(parents=True,exist_ok=True);temp=path.with_name(path.name+'.tmp');temp.write_text(text);os.replace(temp,path)


def update():
    d=collect(); fingerprint=hashlib.sha256(json.dumps(d['sources'],sort_keys=True).encode()).hexdigest()
    generator_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    path=ROOT/'docs/experiments/2026-10-13-research-summary/results_snapshot.json'
    if path.exists():
        previous=json.loads(path.read_text())
        if previous.get('evidence_fingerprint')==fingerprint and previous.get('generator_sha256')==generator_hash:return False
    timestamp=datetime.now(timezone.utc).isoformat(timespec='seconds');d.update(updated_utc=timestamp,evidence_fingerprint=fingerprint,generator_sha256=generator_hash)
    atomic_write(path,json.dumps(d,indent=2,ensure_ascii=False)+'\n')
    atomic_write(ROOT/'reference/RESEARCH_RESULTS_zh_TW.md',document(d,timestamp))
    print(timestamp,'UPDATED results and measured insights',flush=True);return True


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--watch-seconds',type=int,default=0);p.add_argument('--until',help='ISO datetime with timezone required for bounded watch');a=p.parse_args()
    if a.watch_seconds:
        if a.watch_seconds<60 or not a.until:p.error('Watch requires >=60s interval and explicit bounded --until')
        until=datetime.fromisoformat(a.until)
        if until.tzinfo is None:p.error('--until must include timezone')
        end=until.timestamp()
    else:end=None
    while True:
        try:update()
        except (json.JSONDecodeError,FileNotFoundError) as error:
            if end is None:raise
            print(datetime.now(timezone.utc).isoformat(),'Concurrent artifact write; preserve previous snapshot:',type(error).__name__,flush=True)
        if end is None or time.time()>=end:break
        time.sleep(min(a.watch_seconds,max(0,end-time.time())))
