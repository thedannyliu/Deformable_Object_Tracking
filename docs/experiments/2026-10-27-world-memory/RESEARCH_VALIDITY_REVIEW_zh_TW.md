# 研究有效性檢討：自然遮擋、互動能力與原始提案的缺項

2026-10-27。使用者先看過Rope，後續明確指出Rope與Rigid兩支影片的WM native皆不合格，包含GT繩子近乎不動、未遮擋WM在接觸附近模糊／丟失球體、遮擋後物體不再正確出現，並要求釐清OOD、partial/full遮擋與原始A/B/C設計。本檢討優先於「完成了多少作業」的進度敘述；數值稽核通過不等於研究假說已得到有效支持。

## 人類觀察與計算量測

人類觀察：上述影片現象由使用者指出，並已重新檢視兩類的關鍵幀；兩者L0均有形狀／工具維持失敗，不能把問題限於Rope。目前沒有把物體消失原因指定為memory failure。

計算量測：原test例rope/contact/seed20002的GT在frame31→50，8個材料點平均位移6.594mm，平均投影位移僅0.491pixel。整段32–71只有32、33兩個action steps發生球／繩接觸；95相對31的平均投影位移也僅1.056pixel。32–95的材料點pair-distance相對31最大平均改變1.435mm。這個例子有小幅物理運動，卻不足以代表持續的hidden manipulation或強形變測試。

原灰幕在此例32–71覆蓋的實際GT物體pixel比例另由object_mask計算；原始量測保留於`results/world_memory/storage_recovery_20261027/rope20002_foundation_diagnostic.json`。不可只看名義contact regime或矩形面積，就宣稱有充分接觸／物體運動／形變或partial/full對照。

既有validation亦顯示Rope的L0 readouts未勝過簡單motion controls；與使用者對未遮擋生成的觀察一起，要求重新驗收一般dynamics／representation能力。現有物理數值穩定與AE重建gate不夠，不能單獨放行memory機制結論。這是本輪設計與驗收需要修正之處。

## 模型來源與影片標籤更正

這兩支comparison不是官方發布的pretrained IWS在官方真實場景的示範。它們使用IWS同一架構，在自建MuJoCo場景訓練：shared encoder／decoder由官方rope權重warm-start後適配500updates；各類dynamics從隨機初始化訓練3000updates，未載入官方dynamics權重。這些設定能由training.py的build_model與specification.json核對。`WM native`只表示未加入E6 residual memory，不表示官方發布權重或已通過生成品質驗收。先前影片標示不足；保留原artifact IDs／影片bytes，於文件明確補足來源與失敗標記。

為什麼沒有直接用pretrained dynamics：原決策為了有精確材料點GT、共同相機與rigid／rope可控互動，改成自建MuJoCo domain。官方rope action是8維（每臂XYZ與gripper），現場景是6維推具XYZ加1維occluder bit，不能把兩者當相同模型輸入直接載入。但action／影像domain差異只構成適配的理由，不構成必須丟棄全部pretrained dynamics的理由；應先評估保留相容權重與action-interface適配／fine-tuning，並保留官方原場景baseline。E0–E2確有使用完整官方pretrained weights；目前兩支comparison屬E3以後的自建domain。未先驗收scratch L0基本能力就擴展E4–E6，是實驗順序的缺陷。後續必須把官方domain記憶診斷、受控物理GT與pretrained-vs-scratch適配比較分開，不能由任一domain推論另一domain能力。

Rigid readout在部分clean validation勝過簡單控制，不等於其生成影像／形狀／互動已合格。兩類都必須通過更完整的baseline前置檢查。新增[Foundation診斷協定](FOUNDATION_PROTOCOL_zh_TW.md)在固定validation來源比較AE、teacher-forced one-step與open-loop；兩種privileged controls不能拿來當memory成功。

## 現有灰幕實驗究竟測了什麼

- 它是固定ROI的合成影像遮擋，不是3D遮擋物或cloth self-occlusion。
- 官方pretrained與M-clean的遮擋stress可能包含OOD；M-occ的AE／dynamics訓練設定包含相同灰幕，不能直接說灰色從未見過。但長序列generated-state分布與訓練短clip分布是否匹配，仍未由此排除。
- P2主forecast在31以後不接收真實RGB；每步另收到6維推具XYZ加1維occluder bit。1／0直接告知該步遮擋開／關，因此不是模型自主辨認了自然遮擋。該bit不包含物體hidden state；「知道應產生灰幕」不等於「知道物體在哪裡」。
- 原生dynamics訓練clip長10，單個clip無法完整跨越18／40步遮擋及重現。必須把長期state learning、目標資訊可識別性與一般dynamics品質分開檢查；不能只因訓練見過灰幕便宣稱公平測到了memory capacity。
- Workspace25／50／75／100% ratio sweep尚未正式執行；名義ROI比例也不等於物體實際可見比例。因此目前沒有完成自然場景的partial-vs-full occlusion比較。

## 原始實驗A：history ablation覆蓋到哪裡

| 條件 | 已執行內容 | 尚未涵蓋／限制 |
|---|---|---|
| Full history | E0/E1原始IWS有效9格history baseline | 不是無限歷史 |
| Short history | E1的1／2／5／9，120branches | Pretrained context stress，且visual/action context共同改變；不是自然遮擋下matched-trained容量比較 |
| Corrupted history | E1b36個單步branches；E5rigid/rope old8/full-bank swaps | 敏感度不等於正確physical-memory機制；自然遮擋同場景完整對照未完成 |
| Pre-occlusion memory | E5把已觀測frame31正確／錯誤anchor在50重插一次 | 不是全程持續保留、每步可讀的anchor；後者尚未做 |

## 原始實驗B：cloth matched counterfactual是實際缺項

已有rigid／rope各40個A/B pairs，主要是不同初始位置／狀態；外部masked observations與後續actions相同，並做sham／old8／all9／anchor介入。

尚未實作使用者要求的cloth left-over-right與right-over-left matched pair：相同後續actions、遮擋中相同可見輸入、不同hidden fold configurations、自然揭露後分別對應各自GT。現在的cloth fold_left／fold_right pilot使用不同操作，不能拿它們直接充當這個paired counterfactual。原延伸graph只涵蓋cloth cohort，不能視為已涵蓋此實驗；必須補入正式規劃。

## 原始實驗C：目前slots是候選的簡化版

| 模型 | 現有實作 | 與提案的距離 |
|---|---|---|
| Baseline IWS | 9格latent history與原生dynamics | Rope基本互動能力仍需重新驗收 |
| Recurrent memory | Global GRU persistent state；相同labels／budget與FF對照 | 有實作／訓練，但正式全cohort評估未完成；沒有SSM arm |
| Material slots | 8個固定ID的32維recurrent slots，XYZ／visibility heads與latent residual | 未有顯式velocity state、完整p/v/f/c分解、由可見性決定observation/dynamics更新的完整機制，也不是直接cross-attention讀取M的架構 |

目前18個fits完成是工程與訓練紀錄，不能當作使用者所描述的完整object-memory設計已做完，或已證明其有效。

## 修正後的主研究路徑

1. 以新的development／validation資料先驗收GT的非平凡位移、形變、接觸與乾淨forecast能力。原test20002只保留為暴露問題的案例，不依此調好設定再把同批test當作未看過的證據。
2. 以環境幾何造成的自然視線遮擋作主場景；配對保留clean reference，按實際object／query可見比例分partial與full。遮擋物若只供視覺，須不改變目標物體的物理軌跡。
3. 明確分開原生open-loop forecasting與有新觀測到達的更新protocol；首次reappearance在注入該幀真實觀測前評分。是否提供occluder controls也獨立聲明，不把已知bit當自主理解遮擋。
4. 在同一自然場景、actions與noise下完成A的四個history條件，補足常駐anchor和matched corruption controls；history縮短的OOD／action-context效應另控制。
5. 先把cloth matched left/right-fold A/B建立為獨立、可驗收的source-pair cohort，再做latent/memory swaps；輸出不同且各自正確才支持有用記憶，單純收斂／發散不足。
6. 基線問題定位後再比較GRU與更完整的material-state memory。GT只作訓練targets／評分，不初始化test state或以GT visibility決定推論更新；所有可比較模型取得相同supervision與資料／compute budget。

現有結果、失敗與frozen snapshots全部保留為legacy diagnostics。正在執行的數值稽核只證明數字／操作對得上；不得將它等同於上述新前置gate已通過。不在前置驗收之前擴大灰幕實驗或提出memory-capacity／causal-mechanism主張。
