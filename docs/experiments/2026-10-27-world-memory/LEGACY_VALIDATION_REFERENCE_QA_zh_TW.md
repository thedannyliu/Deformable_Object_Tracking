# 舊 E3–E6 參考資料：完整 validation 幾何與 visibility 查核

2026-10-28。**200 個 validation sources 全部通過既定幾何核對；舊 recovery eligibility 分母在部分來源有系統性差異。這不是模型改善，也沒有採用新 GT 或重新評分。**

本頁承接[六來源初步診斷](LEGACY_REFERENCE_ALIGNMENT_zh_TW.md)。那份結果只能證明問題存在；本次在不改幾何公式、門檻、點身分與時間的情況下，擴展到兩個既有 cohort 的完整 validation 集。它補上 E3 的參考適用性證據，E3／H2／H3 仍未整體完成。

## 1. 為什麼需要這項收尾？

舊實驗要問「遮擋結束後，材料點是否預測正確」，但評分前還有一個條件：該材料點在接下來連續15幀中，參考標籤必須全部 known 且 clean-visible。只有符合者才進入 recovery 分母。若把像素深度的 confidence 當成材料 visibility，便可能排除其實有機會評分的點。

因此這次先查量測器，沒有看模型輸出挑選來源，也沒有把沒有分母的案例當成0% accuracy。

## 2. 資料、控制與實際執行

| 設定 | 固定內容 |
|---|---|
| Cohort | rope `sim_v1`、rigid `sim_rigid_v3` |
| Sources | 每類 validation seeds10000–10099，共200；每類34static／33moving／33contact |
| 原始身分／時間 | 每來源8個固定material points、source f0–199、timestamps0.1–20.0s；不改query或對應 |
| 幾何 scope | 全部40,000幀；320,000條射線各以native與獨立analytic交點比較 |
| Eligibility | L=0/4/5/9/10/18/20/36/40；共1,800個source×L記錄 |
| 變更 | 只修報告原本寫死六來源的計數，增加實際frames／points與重複來源防呆；數值迴圈AST及ray helper bytes與六來源版一致 |
| 環境 | `.venv-iws`：Py3.11、MuJoCo3.3.0；CPU2cores，無GPU／新physics step／RGB rerender |
| 執行 | `6636604.16`：COMPLETED0:0，4分56秒；獨立讀回 `6636604.18`：COMPLETED0:0，7秒 |
| Code | commit `a6ca17b8f9d6d4f510704cd63672e814de44dba0`；[frozen snapshot](legacy_visibility_validation_v1/snapshot.json) |

首次讀回job `.17` 因compute-node PATH找不到 `sacct`，在讀取資料之前失敗。保留[原operator](legacy_visibility_validation_v1/readback_failed_attempt01.txt)與[log](legacy_visibility_validation_v1/readback_failed_attempt01.log)，改成既有Slurm工具絕對路徑後重跑讀回；幾何job與其輸出沒有重跑或更動。這是發布檢查失敗，並非模型／物理結果失敗。

沒有使用test sources、未新增訓練、未載入model predictions。六個舊來源的全部診斷arrays與原診斷逐dtype／shape／array bytes完全一致。所有200份原episode／scene／metadata及診斷檔hash皆已獨立核對。

## 3. 幾何對齊與visibility究竟是什麼？

舊exporter的render geometry比保存qpos早一個5ms position-integration階段；原RGB與材料XYZ彼此仍同相位。[`render_qpos`](../../../scripts/world_memory/legacy_visibility_audit.py)固定反向還原一次position integration，再`mj_forward`，沒有反向跑動力學或重新控制物體。這是privileged evaluator geometry，不是模型輸入，也沒有恢復舊qvel／forces。

固定驗收門檻為XYZ最大座標分量差≤1e−12m、UV最大座標分量差≤1e−10px、native與analytic射線交點距離差≤1e−8m。200來源實際最大值分別為 **9.44e−16m／1.14e−13px／8.64e−11m**，全部通過；直接forward保存qpos的最大XYZ差則為1.792mm。

對每個原材料點，從相機向該3D點發射射線。`gap=相機到材料點距離−第一個表面交點距離`；在畫面內、距離有限且`abs(gap)≤1e−6m`才視為可見。較近表面擋住該材料點時為hidden。畫面內外、是否known、幾何可見性分開存；不能把整個物件在畫面內等同每個材料點可見。公式見[`ray_labels`](../../../scripts/world_memory/natural_ray_audit.py)。

這是模型無關的幾何診斷。沒有修改原RGB、source timestamps、canonical visibility、訓練labels、quality gate或模型分數；也沒有把新reference直接套用到test。

## 4. 指標：eligible point／eligible source

固定點i對長度L符合條件，當且僅當source f(32+L)到f(46+L)的15幀都visible且known。[原指標實作](../../../scripts/world_memory/physical_metrics.py)與[本次相同的eligibility公式](../../../scripts/world_memory/legacy_visibility_audit.py)可對照。

- **Eligible point-source pairs**：把各來源符合條件的固定點數相加；每類上限100×8=800。不是獨立樣本數。
- **Sources with ≥1 eligible point**：至少一個點符合條件的物理來源數；每類上限100。以source為分析單位。
- **Changed sources**：至少一個固定點的eligibility發生變化，包括點身分變化；不只比較總點數。
- **L18**：本頁主表固定看L=18，即source f50–64；另保留全部九種L。這是舊合成遮擋設定的評分窗口，不能當成天然橋遮擋的持續時間。

## 5. 結果：L18的分母確實改變

![各regime可評分來源比例](legacy_visibility_validation_v1/eligibility_by_regime.png)

| 類別／regime | Sources | 有eligible點的sources：原→ray | Eligible點對：原→ray | Changed sources |
|---|---:|---:|---:|---:|
| rope / all | 100 | 35 → 42 | 277 → 336 | 10 |
| rope / static | 34 | 32 → 34 | 253 → 272 | 5 |
| rope / moving | 33 | 3 → 8 | 24 → 64 | 5 |
| rope / contact | 33 | 0 → 0 | 0 → 0 | 0 |
| rigid / all | 100 | 45 → 100 | 217 → 682 | 100 |
| rigid / static | 34 | 34 → 34 | 203 → 272 | 34 |
| rigid / moving | 33 | 8 → 33 | 11 → 264 | 33 |
| rigid / contact | 33 | 3 → 33 | 3 → 146 | 33 |

本表L18沒有任何eligible點被移除；rope增加59點對，rigid增加465點對。不能把此單調性推論到每個frame或其他L，完整資料保留逐點索引。

![全部九種L的eligible點分母](legacy_visibility_validation_v1/eligibility_all_lengths.png)

## 6. 我們能從證據說什麼？

**觀測／量測：**rigid每個validation來源在L18都有eligible點，但舊標籤只讓45／100來源進入分母；rope則由35／100變42／100。Rope contact的33個來源即使改用對齊後ray，也沒有任何點符合整段15幀連續可見條件。這不是每一幀都不可見，更不能叫0% recovery accuracy。

**可支持：**舊參考的raster confidence／visibility定義會改變recovery的可評分群體，因此舊visibility分層與recovery結論必須標示原標籤定義與分母。六來源診斷不是孤例，現在有完整validation集支持其適用性問題。

**仍保留：**舊RGB誤差、使用原固定XYZ的all-point位置數值，以及原始權重／GT／輸出hash。本次沒有改它們；這不會自動把條件式診斷提升成正式memory結論。

**不可支持：**不能由兩張圖說rigid比rope容易、deformable更需要memory、GRU／slots改善，或失敗完全來自MSAA。兩cohort的物件、材料點與運動不同；沒有新的matched模型比較，也沒有在本次做完整原因分解。反向position integration也不能當成完整物理state restore。

**下一步仍需分開做：**凍結並版本化reference contract、決定其適用資料域、採用新labels後的重新評分，以及若涉及training labels的公平重訓。這四件事尚未被本頁視為完成；待確認的from-scratch計畫也仍未啟動。

## 7. 證據與重現

[完整200來源報告](legacy_visibility_validation_v1/report.json)・[1,800列eligibility CSV／逐點索引](legacy_visibility_validation_v1/eligibility.csv)・[200來源摘要](legacy_visibility_validation_v1/source_summary.csv)・[獨立讀回與各regime彙整](legacy_visibility_validation_v1/independent_readback.json)・[設定](legacy_visibility_validation_v1/config.json)・[數值公式未更動證明](legacy_visibility_validation_v1/numerical_parity.json)・[Slurm accounting](legacy_visibility_validation_v1/ACCOUNTING.txt)。

獨立讀回未import原geometry operator；從原source arrays與診斷arrays重算全部1,800個15-frame條件、點索引、visible／known標籤及32–95窗口confusion counts，再核對report／CSV。射線原生／analytic兩實作交點是在geometry job內比對；讀回不是另跑第三套幾何引擎。[讀回operator](legacy_visibility_validation_v1/readback_operator.txt)・[執行operator](legacy_visibility_validation_v1/launch_operator.txt)・[幾何operator](legacy_visibility_validation_v1/audit_operator.txt)。

完整測試 **176 passed、2 skipped，126.62秒，exit0**；[test log](legacy_visibility_validation_v1/tests.log)。新增測試針對實際來源計數、防止重複計數與原eligibility邊界，並非將新數值公式作為自己的oracle。

緊湊NPZ診斷保留在`results/world_memory/legacy_visibility_validation_v1/`，每檔hash與原source路徑均在report。發布檔案是證據副本，未覆寫canonical資料。[發布核對](legacy_visibility_validation_v1/PUBLICATION_AUDIT.json)。
