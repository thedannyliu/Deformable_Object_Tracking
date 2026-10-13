# Deformable Object Tracking — 研究整合參考

更新：2026-10-13。這是專案 canonical reference；工作紀錄由不進 Git 的
`runbook/` 管理。舊名稱 `μ₀ cloth tracking audit` / `mu_zero_tracking_audit`
代表研究起點與歷史路徑，新研究範圍以 Deformable Object Tracking 為準。

## 閱讀路徑

0. [已完成結果與研究洞見](RESEARCH_RESULTS_zh_TW.md)：benchmark／CI／六片／密集GT／oracle／候選負結果的統一數據入口。
1. [六部影片逐模型觀察](SIX_VIDEO_INSIGHTS_zh_TW.md)：使用者觀察、失敗類型與待查事項。
2. [Drive 同步索引](DRIVE_SYNC.md)：既有簡報、文獻回顧與來源版本。
3. [研究協定與下一步](RESEARCH_PROTOCOL.md)：從診斷到可反駁的實驗。
4. [程式入口](../docs/CODEBASE.md)、[研究記憶系統](../docs/RESEARCH_MEMORY.md)、[skills](AGENT_SKILLS.md)。
5. [Memory文獻survey](MEMORY_TRACKING_SURVEY_zh_TW.md)：18篇核心工作＋QueST補充，memory機制、作者消融與材料身分差距；先survey再選實驗。
6. [Memory與SAM物體追蹤對照](MEMORY_AND_OBJECT_TRACKING_zh_TW.md)：immutable query、歷史admission、同state讀取對照，以及物體／材料身分分層；方案暫定，尚未新推論。

## 研究問題與範圍

主要問題是：物體在移動、遮擋、摺疊、翻面與再次出現後，模型能否持續追蹤
**同一個實體材料點**？現階段以薄片／布料為主，rigid clips 作失敗診斷對照。
後續可擴展繩索與體積材料，但必須重新聲明其材料、連接性與形變假設。

9 月 24 日 Drive review 將研究放進 manipulation 脈絡，區分四種目標：

| 目標 | 「正確」的意思 | 不足以證明什麼 |
|---|---|---|
| 材料身分 | 原來的物理點仍是同一點 | 單靠表面貼合不能證明 |
| 幾何狀態 | 形狀、深度或 mesh 符合當下物體 | 不代表節點保留材料身分 |
| Canonical／semantic correspondence | 能對應領口、袖子等功能位置 | 不代表時間上的同一材料點 |
| Affordance／task state | 能選擇可執行且有用的動作 | 不必然需要完整 dense tracks |

追蹤只是可能的操作表示之一。更好的幾何／追蹤分數能否改善 manipulation，
必須固定下游模型與其他輸入，做直接介入比較。μ₀ supervision quality 是後續
應用方向，不能把目前 audit 說成已訓練或改善 world model。

## 已有證據與有效性

| 證據 | 已有內容 | 解讀範圍 |
|---|---|---|
| [六片 audit](../docs/Six_Clip_Comparison_Results_zh.md) | 3 deformable + 3 rigid；23 個人工 query；42 scored settings + 6 automatic-only | 單人稀疏 2D reference；未配對場景；不能作形變因果結論 |
| [3D audit](../docs/experiments/2026-09-16/FINDINGS.md) | TrackDeform3D、LSFOdyssey、geometry/depth 診斷 | 不同資料的 GT 能力與單位各自聲明 |
| [Phase 2](../docs/experiments/2026-09-16-phase2/FINDINGS.md) | initialization、material metrics、edge、stride controls | 保留 oracle initialization 變差等負結果 |
| [L40S corrected replay](../docs/experiments/2026-09-17-l40s/RESULTS.md) | 72 valid inference runs；C01/C05；相同主機 | CPU TrackDeform3D 不等於 GPU method；timing 不含全部 preprocessing |
| [9/24 review 文字](materials/Deformable_Manipulation_Tracking_Review.txt) | manipulation × tracking 文獻分類與候選研究方案 | 文獻 snapshot／提案，非新完成的實驗 |
| [10/12 使用者觀察](SIX_VIDEO_INSIGHTS_zh_TW.md) | 6 clips × 4 trackers 的質性失敗分析 | 未逐幀覆核；「95%／90分」不是計算指標 |

**SpatialTrackerV2 的舊 FP32 Flash-only path 曾吞掉錯誤、跳過 attention。**
舊分數無效，採用 [更正紀錄](../docs/experiments/2026-09-17-l40s/SPATIAL_CORRECTION.md)
及最終 RNG-preserving replay；不能用舊結果支持模型結構缺陷。
9 月資料中「最近／最新」等字眼均屬當時狀態。

## 六片的共同洞見

1. **移動開始後吸附桌面／原座標**也發生在 rigid objects；先排除初始化、
   座標轉換和 renderer，再研究材料特性。
2. **Visibility 與 localization 是兩個問題**：有清楚可見卻被判 hidden，
   也有點顯示出來但落到桌面、機械手臂或另一個角。
3. **重現不等於恢復身分**：擦桌／摺衣的錯點重現尤其值得另立事件類型。
4. **摺疊改變可見面與空間鄰居**：材料鄰接和暫時接觸不能混為一談；
   反面可見是否算原 query 可見必須先定義。
5. **顏色／紋理可能有幫助**：魔術方塊相對少有停在原地，但此對比同時
   改變物體大小、動作和背景，尚不能歸因於顏色。

## 下一階段順序

2026-10-12 已建立 [材料身分事件 pilot](../docs/experiments/2026-10-12-identity-pilot/RESULTS.md)：
12 個待覆核候選、24 組工程檢查、不顯示預測的標註頁與具人工確認門檻的
oracle requery 工具。後續已收到三個人工確認事件並完成六次 GPU 推論，見
[人工覆核 oracle 結果](../docs/experiments/2026-10-12-identity-pilot/ORACLE_REVIEW_V1.md)。
紙巾與擦桌子的兩模型在後續 16 幀 PCK@4 均由 0% 提升至 100%；
摺衣服原本即為 100%。這是提供未來 GT 的短時間診斷，不是自動方法改善；
歷史、時間窗與 query 數量也改變，尚未隔離失敗機制。
後續已延長到片尾並加入靜止對照，見
[後續移動結果](../docs/experiments/2026-10-12-identity-pilot/HORIZON_RESULTS_zh_TW.md)：
原短區間的紙巾／衣服即使座標不動也可得 100%；後段 v0 稀疏標註下，
擦桌兩模型 oracle 均只有 3/15 追準，紙巾均 0/15。不能將短暫定位恢復
當作持續追蹤成功；後段材料身分／正反面定義尚待重新覆核。

先做 query/material identity 與時間映射 audit，再補密集事件標註，最後做
控制實驗。沿用 [既有整合提案](../docs/Deformable_Tracking_Top5_Integration_zh_TW.md)
的 B0 原 tracker、B1 graph、B2 appearance memory、B3 兩者整合；匹配時間窗與
計算預算，加 temporal smoothing control。先用 development sources 做選擇，
再在預留新 scenes 驗證。候選 baseline 是 AllTracker，CoWTracker 作第二模型；
此順序是既有提案，尚未執行新 refinement 或 novelty 查核。

成功須同時檢查材料誤差、PCK、coverage、visible/hidden/reappearance 分層及成本。
只有 edge/surface error 變好、可見點減少或視覺平滑不算身分追蹤改善。

## 資料與可重現性

模型與資料仍在本地 `external/`、`checkpoints/`、`data/`、`annotations/`、
`results/`，均不隨 Git 發布。來源 manifest 在
[six_clip_registry.json](six_clip_registry.json)，包含原始 query、reference hash
和本地 artifact 路徑；未將新觀察冒充新的數值結果。
Drive 是分享材料來源，versioned `docs/experiments/` 是既有執行證據，
runbook 是當前作業狀態。改名不改歷史 job ID、hash、checkpoint 名稱或磁碟位置。

## 擦桌密集後段覆核更新

[138–198幀人工覆核結果](../docs/experiments/2026-10-12-identity-pilot/FOLLOWUP_REVIEW_V1_zh_TW.md)：
37可見、15遮擋、9不確定；相同凍結oracle輸出，AllTracker22/37、CoTracker3 16/37追準，
靜止對照0/37。193–198再可見的6幀兩者皆未追準，短期恢復不等於持續恢復。
282–306仍未覆核；不可將新密集分母與先前v0稀疏20%視為模型改善。

[兩段覆核完成](../docs/experiments/2026-10-12-identity-pilot/FOLLOWUP_REVIEW_V2_zh_TW.md)：
282–306新增25個可見GT；oracle AllTracker0/25、CoTracker3 4/25位置追準，
但兩者25/25都判不可見。第一段標註和結果未改。沒有新增推論或再次reset。

[第282幀重新初始化結果](../docs/experiments/2026-10-12-identity-pilot/LATE_REQUERY_RESULTS_zh_TW.md)：
Slurm6229613在L40S完成；283–306兩模型均24/24位置追準且可見，
第120幀持續追蹤分別0/24及4/24；固定282座標0/24。這段移動約285工作像素。
支持研究自動重定位，但尚未隔離query/歷史狀態影響，也不是自動方法成果。

## 公開 GT 與資料擴展

[材料點追蹤資料集與接入方案](DATASETS_FOR_MATERIAL_TRACKING_zh_TW.md)：2026-10-13 查核 DOT、RoboTAP、VR-Folding、PointOdyssey／LSFO 與 3D 候選；區分實測、合成與重建 GT，已有 development sources 不作新 held-out。

## 10/13 stronger baseline 與 paper 方向

[TAPNext++／Track-On2 和自動恢復結果](../docs/experiments/2026-10-13-relocalization/RESULTS.md)：12組六片推論、4組單點消融完成；擦桌候選recall與自動恢復未改善。[研究方向分析](RELOCALIZATION_RESEARCH_DIRECTION_zh_TW.md)區分已測證據、未啟動的memory/support干預，以及候選生成、可靠記憶與材料關係的下一輪實驗。

## 實驗總表與擴展批次

[實驗總表、待跑優先順序與scale計畫](EXPERIMENT_STATUS_AND_SCALE_zh_TW.md)：整合新舊六片PCK@4、oracle與自動消融，列出P0驗收／P1候選診斷及公開GT分批擴展。公開GT四baseline的288組已完成；matched controls、校正VR與72clip verifier均完成；matching DINOv3的144公開推論與評分完成、overlay生成中，見下方更新。

## 問題定義與來源

[材料身分恢復 problem statement](PROBLEM_STATEMENT_zh_TW.md)：從六片人工觀察、密集GT、oracle与自動搜尋負結果，定義初始化／候選找回／身分驗證／持續恢復。公開GT跨source驗證正在執行。

## Re-detection與verifier的文獻定位

[TAPNext++／Track-On2／R與材料身分恢復](TAPNEXT_TRACKON_AND_MATERIAL_IDENTITY_zh_TW.md)：官方AJ_RD接入、已有benchmark機制、材料關係貢獻門檻，以及DINOv3配對比較。

## 公開GT擴展的当前證據

[公開GT洞見與研究決策](PUBLIC_GT_RESEARCH_INSIGHTS_zh_TW.md)：原始四baseline
288組完成；DOT30motions、RoboTAP32trials、VR10assets。Held-out單位分別為
20／29／8；資料不混池、VR版本不重複計數。RoboTAP candidate union具互補性，
但reappearance候選仍會全部失敗；DOT在目前2D位移門檻僅1個大位移source，
不能把整體接近100%當大位移恢復證據。

[VR參考校正](../docs/experiments/2026-10-13-public-gt/VR_REFERENCE_CORRECTION.md)
固定原query與預測，單獨修正visibility reference；分數改變不是模型收益。
Matched初始化／oracle controls與full material-ray-v2推論已完成；官方CNN verifier72clips完成，matching DINOv3的144公開推論、評分與overlay全流程完成，依[公開GT協定](../docs/experiments/2026-10-13-public-gt/PROTOCOL.md)執行。
exact DINOv3 ViT-S+授權已取得，固定權重下載與6組公開GPU smoke通過。verifier本身無需DINOv3。

[研究推進路徑](RESEARCH_TRAJECTORY_zh_TW.md)串起六片觀察、oracle、密集GT、自動候選負結果、公開GT與候選上限，區分已排除的錯誤與尚待驗證的機制。

## 新的假設驗證：材料外觀與更新次數

[成對對照協定](../docs/experiments/2026-10-13-material-cues/PROTOCOL.md)：
uniform／canonical material texture ×1／3次相同影格更新，TAPNext++及Track-On-R。
新H2006236383執行開發測試；規劃12個未用過的garment assets，GT/query及評估時間點保持一致。
來源数依開發耗時在新推論前固定；duplicate frames不增加獨立樣本數。
人工合成紋理及重複觀察的干預，不是新方法成果或真實cloth benchmark增益。

[配對DINOv3整批評分](../docs/experiments/2026-10-13-public-gt/DINOV3_SCORED_RESULTS_zh_TW.md)：
Track-On-R在Robo PCK4為92.67%，相對DINOv3-2增加5.36pp（95%CI2.98–8.24）。
VR整體66.19%，大位移僅1.43%；同backbone的改善未建立材料恢復已解的結論。

[下一輪實驗選項與決策門檻](NEXT_EXPERIMENT_OPTIONS_zh_TW.md)：
六候選診斷、DINOv3 proposal、state對照、材料鄰接、stride與真實cloth驗證。
全為下一輪提案；96次固定對照已完成。紋理對moving候選聯集增加10.97pp，
family-adjusted97.5% CI[5.15,17.14]；重複更新−0.94pp，CI跨0。
見[已完成材料對照](../docs/experiments/2026-10-13-material-cues/RESULTS.md)，
不把下一輪選項清單當新工作已啟動。

[20分鐘進度報告設計](../docs/presentations/progress_20261013/DESIGN_AND_OUTLINE_zh_TW.md)：
第一頁high-level summary；六片觀察→密集GT／stronger trackers→oracle與跨dataset→
identity persistence／multihypothesis／verified recovery。英文投影片、中文講稿；
flow/diffusion為文獻支持的方法提案，未聲稱已驗證。

[實際進度投影片與使用方式](../docs/presentations/progress_20261013/README.md)、
[逐頁中文純文稿](MANUSCRIPT_zh_TW.md)：
19頁主線約20分鐘＋12頁備用；六片逐模型人工觀察完整保留，三個dataset的
best-case overlay內嵌PPTX。第15頁更新剛完成的96次對照，第16–17頁在方法
提案之前列明下一輪假設、對照、反駁與驗收方式。可播放HTML及靜態PDF亦有本地輸出。

[投影片完整量化表](../docs/presentations/progress_20261013/QUANTITATIVE_RESULTS_zh_TW.md)：
八模型×六片48個PCK4、三個公開dataset的21個system摘要與各metric的CI／n、
密集擦桌分母、四候選上限及12個材料condition-system平均。第7／26頁更新八模型，
第27–31頁補全benchmark、材料條件與配對差值。所有數字從sealed完成報表匯出；
未新增推論、未改GT。人工紋理的moving兩候選聯集由13.50%到24.47%；
重複更新的individual-model方向不同，仍按預設primary paired interval解讀。
