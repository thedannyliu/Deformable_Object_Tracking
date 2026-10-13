# 實驗總表、待跑項目與擴展計畫

更新：2026-10-13。以下「完成」代表已有推論輸出與評分；「提案」尚未啟動。
最新統一數據、CI與洞見見[已完成結果總結](RESEARCH_RESULTS_zh_TW.md)。
研究主題：移動、遮擋、翻面或自接觸後，能否找回並持續追蹤同一材料點。

## 公開GT後續執行更新

原始scale四baseline **288組完成**：DOT30motions、RoboTAP32trials、VR10assets；
held-out為20／29／8獨立分組。初始化偏移／GT重啟188組、同VR資產的校正版本
40baseline＋36controls均完成。官方CNN verifier完成72clips，RoboTAP held-out29來源PCK4為95.16%，
校正VR8來源69.18%；VR大位移只有3.72%，不代表材料恢復已解決。
見[verifier測量](../docs/experiments/2026-10-13-public-gt/VERIFIER_RESULTS.md)。
詳見[公開GT洞見](PUBLIC_GT_RESEARCH_INSIGHTS_zh_TW.md)與[執行協定](../docs/experiments/2026-10-13-public-gt/PROTOCOL.md)。
下方四階段表保留初始規劃；實際批次由source inventory與smoke時間決定，
不把規劃数量或排程當作已有結果。DINOv3授權已取得，公開6組GPU smoke完成，matching擴展144推論與整批評分完成，overlay在H100生成中。材料紋理×同影格重複更新的對照已在追加H2006236383執行開發測試，
規劃12個新獨立布料資產、最多96次成對推論；數量在新資料推論前依開發耗時凍結。
見[固定協定](../docs/experiments/2026-10-13-material-cues/PROTOCOL.md)，不把啟動當完成。

## 已完成實驗總表

| 實驗 | 已完成範圍 | 結果／可支持的解讀 | 證據 |
|---|---|---|---|
| 六片原 baseline 與 query support | 6 development clips；7設定×6片=42 scored settings；另6 automatic-only與紙巾offline歷史結果 | rigid也出現失追；DINO support對deformable δ均值16.02%，uniform15.49%，原progressive15.66%。未證明材料graph或完整TraceExtract效果 | [原六片](../docs/Six_Clip_Comparison_Results_zh.md) |
| 新 baseline 擴充 | TAPNext++、Track-On2各6片，共12組；全原始queries、跑完整clip | 擦桌sparse v0兩者PCK4均2.0%；密集覆核p1兩段均0/37、0/25。較新的baseline仍有本案例失敗 | [10/13結果](../docs/experiments/2026-10-13-relocalization/RESULTS.md) |
| 人工位置短期oracle | 3 events×AllTracker／CoTracker3=6推論；各16後續幀 | 紙巾與擦桌0→100%，衣服原本100%；紙巾／衣服靜止anchor也100%，不能當持續追蹤成功 | [oracle](../docs/experiments/2026-10-12-identity-pilot/ORACLE_REVIEW_V1.md) |
| 延長oracle至片尾＋靜止對照 | 相同3events×2models=6長程推論 | 舊v0後段擦桌兩者3/15；紙巾0/15。後段未全部按新identity定義覆核，僅探索性結果 | [長程診斷](../docs/experiments/2026-10-12-identity-pilot/HORIZON_RESULTS_zh_TW.md) |
| 擦桌後段密集人工覆核 | 同一p1，138–198：37visible/15occluded/9ambiguous；282–306：25visible；評凍結輸出 | query120的oracle第一段All22/37、Co16/37；193–198再可見皆0/6。第二段All0/25、Co4/25但均判hidden | [密集覆核](../docs/experiments/2026-10-12-identity-pilot/FOLLOWUP_REVIEW_V2_zh_TW.md) |
| 擦桌282幀晚期oracle | 2models，GT282＋fresh state；只評283–306的24幀 | All／Co均24/24位置準且可見；固定anchor0/24，這段約285工作像素移動。支持局部追蹤能力，位置與state效應尚未隔離 | [晚期oracle](../docs/experiments/2026-10-12-identity-pilot/LATE_REQUERY_RESULTS_zh_TW.md) |
| 自動重定位四消融 | TAPNext++單點control、fixed、history、support各1clip至片尾 | 兩段各0/37、0/25；候選top5 recall4均0，零reset／零新memory。history/support功能未啟動，尚未測到有效干預 | [自動消融](../docs/experiments/2026-10-13-relocalization/RESULTS.md) |
| 既有3D／depth audit | LSFO20clip pilot、TrackDeform3D診斷、DOT C01/C05；L40S corrected batch72有效推論 | 已有公開資料接入；depth取樣／初始化會影響結果。geometry改善與材料identity需各自驗證；SpatialTracker只採corrected結果 | [9/16](../docs/experiments/2026-09-16/FINDINGS.md)、[corrected replay](../docs/experiments/2026-09-17-l40s/RESULTS.md) |
| ReTracker | 兩個官方公開權重下載嘗試失敗；未推論 | 尚缺此baseline；不能報分數 | [執行紀錄](../docs/experiments/2026-10-13-relocalization/RESULTS.md) |

## 六片 baseline 同分母比較

PCK@4（%），原始 sparse v0、原始 queries、query 當幀排除；每軸縮放至256，距離嚴格小於4。模型預測 hidden 仍評位置，缺失算失敗。不是官方 leaderboard；原生解析度、precision、時間 context 不同。

| 方法 | 紙巾 | 摺衣 | 擦桌 | 黃塊 | 籃子 | 魔方 |
|---|---:|---:|---:|---:|---:|---:|
| VGGT + TAPIP3D progressive | 3.8 | 29.1 | 2.0 | 48.6 | 37.4 | 50.5 |
| VGGT + TAPIP3D continuous | 5.1 | 54.2 | 2.0 | 61.5 | 50.4 | 67.0 |
| CoTracker3 online | 13.9 | 66.7 | 4.1 | 62.4 | 50.4 | 85.7 |
| BootsTAPIR | 55.7 | 55.0 | 2.0 | 60.6 | 64.1 | 93.4 |
| AllTracker | 32.9 | 65.4 | 4.1 | 62.4 | 45.8 | 79.1 |
| CoTracker3 offline (historical, one clip) | 8.9 | — | — | — | — | — |
| DINO support + VGGT/TAPIP3D (paired probes) | 5.1 | 28.2 | 2.0 | 49.5 | 37.4 | 57.1 |
| Uniform support + VGGT/TAPIP3D (64-point control) | 5.1 | 29.1 | 2.0 | 49.5 | 37.4 | 52.7 |
| TAPNext++ | 32.9 | 64.3 | 2.0 | 91.7 | 55.7 | 81.3 |
| Track-On2 (reference attention) | 34.2 | 65.1 | 2.0 | 58.7 | 48.9 | 94.5 |
| 可見位置標註數 | 79 | 642 | 49 | 109 | 131 | 91 |

— 表示沒有這組已完成結果。DINO／uniform support 皆是加入64點的 VGGT+TAPIP3D progressive controls，與原 human-only 設定分列。CoTracker3 offline 只已有紙巾，不當作完整六片 method。

同一 source 的影格與點不視為獨立樣本。六片都是 development，不能把 rigid／deformable 分數差視為形變的因果效果。新結果不取代原 δ／AJ 報告。

[可下載 CSV](../docs/experiments/2026-10-13-relocalization/baseline_all_six_clips.csv)。數值來源：[原六片報告](../docs/Six_Clip_Comparison_Results_zh.md)、[新 baseline JSON](../docs/experiments/2026-10-13-relocalization/evaluation.json)。

Track-On2使用MMCV官方PyTorch reference attention，沒有跳過運算；尚欠compiled kernel parity查核。其速度不可當作原生實作benchmark。

## 還需要跑哪些實驗

依照預期資訊價值排序；以下全部是待做設計。

| 優先 | 實驗 | 要回答的問題 | 匹配對照與主要指標 | 決策 |
|---|---|---|---|---|
| P0 | 原query與搜尋座標／identity驗收 | 原102query是否確為覆核材料點？翻面後應匹配哪一面？resize／patch中心／NCC/NMS是否造成候選偏差？ | 原query不改；同幀roundtrip、可控synthetic translation；原圖盲審；保留query前NaN | 未通過先修資料／實作，不解讀feature失效 |
| P0 | Track-On2 parity與ReTracker補齊 | 新baseline實作／checkpoint是否可靠？ | 同權重、config、queries、seed；reference與compiled attention張量／短clip對比，若binary可用；官方權重manifest | 仍不可用則明列缺失，不拖住其他實驗 |
| P1 | 候選生成與精定位消融 | 正確位置是否進入候選集？coarse grid、patch refinement、NMS各影響多少？ | 固定原query；現有DINO／較高feature解析度／局部精定位／可取得的learned matcher；NCC on/off，NMS on/off；recall@1/5/20，4/8閾值、成本 | 候選不足先改善搜尋；候選充足才研究verification |
| P1 | 候選oracle與接回控制 | 即使候選正確，controller/state是否仍妨礙恢復？ | GT只在明確privileged控制提供位置／選候選；自動top1、不reset、固定週期reset、fresh state；匹配query、後續RGB、trigger次數；同模型建立oracle，不沿用All/Co成TAPNext++上限 | 隔離候選與接回瓶頸。position-only保留state須先查API，不能假造此條件 |
| P2 | 記憶冷啟動與污染 | 怎樣允許有用更新，又不把錯材料寫進memory？ | first-template、滑動模板、可靠度門檻、多假設；prediction-only admission；GT僅計更新precision/coverage、污染、恢復收益 | 至少有實際admission，才可評history機制；只拒絕全部不算成功 |
| P2 | 材料關係與身分驗證 | 接觸層／正反面混淆能否靠材料關係解開？ | 無graph、image kNN、可部署材料關係估計；GT topology獨立oracle；固定候選與預算；候選acceptance precision/coverage、定位、可靠identity-switch標註 | 候選充足與nontrivial coverage下才判斷收益；初始影像鄰居不叫GT材料graph |
| P3 | 持續恢復與再遮擋 | 接回後是否能維持？ | 同候選／GT來源；dense事件GT；5/15/30幀成功率、重新失追、可見性與成本；沒有足夠幀的事件列不適用 | 不以一幀找回代表長期成功；精確recovery latency只用事件邊界可辨的資料 |
| 後續 | paired texture／stride、3D／下游 | 紋理、時間取樣、geometry或tracking是否有因果收益？ | 同motion/material UV/camera，或同source timestamps；下游固定policy且只介入tracking | 主2D材料恢復在獨立sources有效後，再擴題目 |

目前尚無理由先大規模訓練新模型。最有價值的下一輪是P0＋P1，先測清楚候選的精度／涵蓋與fresh restart能力。

## 怎麼 scale：建議批次與驗收

下面數量是規劃目標，尚未以實際scene inventory驗證，不是已完成的資料量或compute估算。資料入口見[dataset reference](DATASETS_FOR_MATERIAL_TRACKING_zh_TW.md)。

| 階段 | 資料與批次 | 跑什麼 | 放大條件 |
|---|---|---|---|
| A：接入验收 | 新DOT約3source groups、RoboTAP約3clips、VR-Folding約1sequence | GT/schema/camera/source mapping/vertex identity/visibility驗收；4baseline短程pipeline smoke。RoboTAP只作技術驗收、不用分數調方法 | 每組有hash、query映射、有效／缺失GT、units、排除原因；不把marker或未來GT餵入deployable模型 |
| B：機制development | 原六片＋DOT C01/C05；視實際inventory補約8個DOT development groups；沿用LSFO已看過sources | P0/P1候選消融；有候選收益後才啟動P2；每步限定新compute範圍 | 在多個source反覆出現可解釋收益，非單一擦桌點；凍結threshold／feature選擇／trigger／memory規則 |
| C：凍結pilot | 目標約20個未看過的DOT motion groups＋50個RoboTAP clips，實際足量才執行；VR另取約10 garment/motion groups驗證GT可用性 | AllTracker、CoTracker3 online、TAPNext++、Track-On2四基線＝約280 video-method runs（20＋50，尚未含其他消融）；ReTracker可用再加入。新方法先配1個local tracker做B0/B1/B2/B3，僅報真正有干預者 | GT-only event預先列入，不按模型失敗挑；未曾用這些分數調參；報每source結果、macro、coverage與失敗類型 |
| D：paper最終批次 | 符合條件的全部held-out DOT／RoboTAP與VR控制；保留未使用sources作後續確認 | 凍結方法＋競爭baseline；材質／occlusion／flip／self-contact分層；必要的1–2個主要消融 | 報告收益与成本，scene/source bootstrap；新版本若依test結果改動，需新確認split |

DOT作真實低紋理主證據；[RoboTAP](https://github.com/google-deepmind/tapnet/blob/main/tapnet/tapvid/README.md)提供2D trajectories／occlusion与操作泛化；[VR-Folding](https://huggingface.co/datasets/robotflow/vr-folding/blob/main/README.md)有mesh／NOCS与彩色多視角點雲，RGB／camera與固定vertex identity須驗樣本後決定接法。
如果VR缺單目影片／相機，先使用3D material control，或將新渲染明列新協定；不能把它稱作原生2D benchmark。

### Split與評分

- 先定義source group，再切development／held-out。motion的不同camera、同影片的相鄰片段不得跨split；若能辨識cloth／garment asset，另外做object/asset hold-out。同一來源group只能算一個獨立單位。
- 原六片、DOT C01/C05、已分析的LSFO sources均development。LSFO與PointOdyssey有來源關聯，避免跨資料集重複source。官方benchmark仍以官方split／protocol另列；不得在其test調參後宣稱全test unseen。
- 保留官方first/strided與resolution協定；額外multi-query/support預算分列。TAPVid要求query輸出不受其他人工queries影響；新adapter須處理各point不同query時刻，不偷用其他點的未來初始化。
- Full-clip AJ、δ、PCK與原始分母；另列GT-defined reappearance事件。GT可見時，hidden位置仍評分，缺失為失敗；ambiguous不補插值。人手surface-side／through-thickness與dataset surface-point規則分列。
- 主要報「後續同材料位置準＋預測可見」、候選recall、verification precision/coverage、memory污染、持續恢復；單靠mask／surface-distance不能確證材料identity。
- 成本先在少量長短clips實測model load、feature extraction、end-to-end、峰值memory；據此定每批GPU時間上限與數據儲存量。現有H100 wall times有並行，不能直接外推成isolated吞吐。

### 需要建立的執行接口

1. 版本化dataset manifest與quality report，working downloads/logs仍ignored。
2. 可處理variable query times的dataset adapter與prediction schema；RGB-only inference與GT evaluator分開。
3. frozen candidate／event evaluator，輸出per-source CSV、run hash、summary table。
4. 分批job runner：跳過已成功且hash相同的結果；失敗另記新attempt；不覆寫歷史；部分完成不能報成全部完成。

以上四階段表是當時的設計與工作清單；後續已執行公開GT批次，完成／待做範圍以本文件上方的更新與dated experiment evidence為準。
