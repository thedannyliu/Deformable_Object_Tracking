# 自動材料重定位：目前證據與 paper 方向

2026-10-13；依據[本輪結果與原始計數](../docs/experiments/2026-10-13-relocalization/RESULTS.md)。

## 已量到什麼

- TAPNext++、Track-On2 各跑完六部原始 query 影片。擦桌 p1 的兩段人工覆核，兩者 PCK@4 都是 0/37、0/25；後段25幀卻全部判可見。新 baseline 未消除這個案例的材料身分失敗。
- 原始 query102 的 TAPNext++ 單點 control、固定模板搜尋、歷史記憶、support verification 四個版本均跑至片尾。三個擴充版本零重置、零新 memory admission，與 control 結果相同。
- 三版本候選 top5 recall@4 都是0/37、0/25。282幀最近候選誤差6.48 normalized pixels，不是完全找不到物體，也不能推出所有閾值都失敗。
- 先前 GT282＋fresh state 能讓 AllTracker／CoTracker3 於283–306幀24/24追準且可見；query位置、歷史狀態和時間一起改變，尚未隔離機制。

## 我的判斷（不是已證明的機制）

目前首先要處理候選生成／精定位與記憶建立的冷啟動。只繼續往候選後面加 graph，未必能解決正確材料位置沒有進入候選集的問題。
但 coarse DINO patch、NCC refinement、NMS 與非常保守的 admission 門檻共同構成這次 heuristic；不能把失敗直接歸因於 DINO 特徵，更不能說所有 memory 或 topology 方法無效。Support 目前只是影像附近點的局部 affine 檢查，尚非材料 graph。

值得繼續的研究問題是：**當外觀變化、翻面與自接觸使單點匹配不確定時，如何找回同一材料位置，並決定何時足夠可靠可重新接回 tracker？**
既有 [ReTracker](https://github.com/re-tracker/ReTracker)、[Track-On2](https://github.com/gorkaydemir/track_on/tree/track-on2)、[TAPNext++](https://github.com/google-deepmind/tapnet/tree/main/tapnet/tapnextpp) 已涉及 matching／memory／re-detection；僅把這些模組接起來還不是 novelty。

## 下一輪可反駁的實驗

1. **候選瓶頸**：固定原始 query與模型，在公開 GT 上離線比較 coarse descriptor、較高解析度特徵、局部精定位、learned matching 的 recall@1/5/20；逐項消融 NCC 與NMS。精度門檻4/8等預先聲明。若候選涵蓋已高、最後追蹤仍差，才把重點轉到verification。
2. **安全記憶建立**：從短期可見追蹤收集多個候選模板，將 admission precision／coverage 一起量測；對比 immutable first template、滑動模板、可靠度門檻、多假設 memory。不能用未來 GT 挑模板；GT只分析污染比例。若增加memory只增加錯誤身分，假說不成立。
3. **真正材料關係 vs 影像鄰居**：在有固定mesh identity的資料上，對比影像kNN、可部署的材料鄰接估計，以及明確標記的GT topology oracle。特別分self-contact／flip／ordinary occlusion；檢查是否錯把折疊接觸層連在一起。沒有通過這個對照前，不把當前support heuristic叫材料graph。
4. **接回後能活多久**：matched候選下比较持續state、fresh state、具可靠記憶的state接回；原始正確query控制、錯誤candidate控制另列。密集GT計重現後連續成功／再失敗時間，避免只展示一幀追回。

四項都是待做提案，本輪只完成原始基線與最小固定／history／support工程消融。ReTracker權重下載失敗，仍欠這個競爭基線；不把缺少結果寫成方法輸贏。

## Paper 骨架與成立條件

- 問題：visibility recovery 與 material identity recovery 分離；給出可操作的表面／through-thickness定義。
- 診斷：強基線、privileged requery controls、candidate recall、memory contamination、post-recovery survival，讓每個模組對應一個可量測瓶頸。
- 方法：僅在診斷支持後提出相應機制。較有價值的候選是「材料關係約束下的多假設恢復與可靠記憶更新」，目前尚無有效性或新穎性結論。
- 證據：以[公開資料方案](DATASETS_FOR_MATERIAL_TRACKING_zh_TW.md)擴展；DOT真實低紋理主證據，VR-Folding控制材料對應，RoboTAP驗操作泛化。原六片只作development案例。
- 失敗條件：只改善可見率、幾何貼合、平滑或挑掉困難點，均不算材料身分收益。若多source held-out無增益，改成清楚的診斷／benchmark貢獻，而非硬包成新SOTA。
