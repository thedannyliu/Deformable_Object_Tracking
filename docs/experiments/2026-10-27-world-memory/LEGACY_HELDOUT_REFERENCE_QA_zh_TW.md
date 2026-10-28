# 舊 E3–E6 reference：凍結規則在完整 held-out sources 的技術驗證

2026-10-28。**本次完成的是test參考資料的幾何／visibility QA，不是test模型表現。** 沒有讀取model predictions、改GT、重新評分、訓練或調整任何門檻。

## 1. 和前一份validation報告的關係

[完整validation QA](LEGACY_VALIDATION_REFERENCE_QA_zh_TW.md)已在rope／rigid各100來源驗證5ms exporter phase adapter、native／analytic交點與15-frame eligibility公式。本次要問的是：**相同規則能否重現未用來選規則的held-out材料幾何，並通過同樣的幾何一致性門檻？**

所有test sources預先固定為各kind的seeds20000–20099，沒有根據模型輸出或新計算結果挑選來源。既定falsifier是任何source／frame超過XYZ或UV門檻、兩套ray交點不一致、材料點known狀態失效或身分／時間核對失敗；發生時保留失敗，不尋找其他phase、不放寬門檻或排除來源。本次200個來源全部通過。

這補上新reference候選在既有held-out資料域的技術適用性；**沒有因此把候選labels正式採用到canonical scorer或訓練資料。** 它也沒有解決clean WM品質、自然遮擋事件、完整A/B/C或正式H2/H3。

## 2. 固定設定與實際執行

| 項目 | 設定／實際內容 |
|---|---|
| Cohort | rope `sim_v1`、rigid `sim_rigid_v3`；同validation的已知exporter版本 |
| Split／來源 | test，各100個kind-filtered sources，20000–20099；每類34static／33moving／33contact |
| 點與時間 | 每source8個原固定材料ID、f0–199、0.1–20.0s；不移動影片／query／GT |
| 還原 | implicitfast、dt=.005；反向一次position integration，再forward；不跑physics step |
| 門檻 | XYZ最大座標分量差≤1e−12m、UV≤1e−10px、兩套ray距離差≤1e−8m |
| Visibility | point在畫面內、有限distance、相機至點與第一交點距離差絕對值≤1e−6m；confidence與visibility分開 |
| Eligibility | L=0/4/5/9/10/18/20/36/40；每個點需在f(32+L)–f(46+L)連續15幀visible且known |
| 工程變更 | CLI增加明確val／test選取與missing／duplicate防呆；未更動數值公式；train split禁止 |
| 執行環境 | `.venv-iws`，MuJoCo3.3.0／NumPy1.26.4；CPU2cores |
| 實際job | 幾何`6636604.19`：COMPLETED0:0，4分57秒；獨立讀回`6636604.20`：COMPLETED0:0，4秒；[accounting](legacy_visibility_test_v1/ACCOUNTING.txt) |
| Frozen code | commit `46beca26c6a94c8f7a6105202573931bc47db849`；[module hashes](legacy_visibility_test_v1/snapshot.json) |

這個5ms操作是privileged evaluator geometry，不是恢復完整過去qvel／forces／dynamics，也沒有交給模型。當前generator metadata的regime名稱在此用於分組，不能單憑名稱認定已完成接觸力學的因果實驗。

## 3. 幾何結果

全部40,000幀、320,000個材料射線native／analytic交點對通過。最大XYZ分量差 **8.32667e-16m**，UV差 **9.9476e-14px**，交點距離差 **1.3192e-10m**。門檻與validation版相同，沒有用這些test誤差重新選tolerance。

這些是reference幾何一致性誤差，**不是模型EPE或重建品質**。兩套交點實作的一致性，加上固定材料XYZ／UV重現，是本次驗收範圍；不能延伸成完整物理state replay或真實相機GT驗收。

## 4. L18可評分分母

![Held-out eligibility](legacy_visibility_test_v1/heldout_eligibility.png)

縱軸是「至少有一個eligible點的物理來源比例」，不是模型準確率。一個point-source pair是某個來源中的固定材料點，每類最多800；一個source是獨立物理seed，每類100。L18對應原合成mask設定的f50–64評分窗口，不是自然橋遮擋長度。

| Kind／regime | Sources | 有eligible點的sources：原→ray | Eligible點對：原→ray | 加入／移除點對 |
|---|---:|---:|---:|---:|
| rope / all | 100 | 30 → 41 | 239 → 328 | +89 / −0 |
| rope / static | 34 | 29 → 34 | 231 → 272 | +41 / −0 |
| rope / moving | 33 | 1 → 7 | 8 → 56 | +48 / −0 |
| rope / contact | 33 | 0 → 0 | 0 → 0 | +0 / −0 |
| rigid / all | 100 | 49 → 100 | 225 → 700 | +475 / −0 |
| rigid / static | 34 | 34 → 34 | 208 → 272 | +64 / −0 |
| rigid / moving | 33 | 10 → 33 | 12 → 264 | +252 / −0 |
| rigid / contact | 33 | 5 → 33 | 5 → 164 | +159 / −0 |

原參考中的ambiguous點沒有被當成hidden錯誤；confusion只在old-known分母上比較，old-ambiguous另計。完整九種L、各來源與原固定點索引保留在CSV／JSON，沒有只保留L18或正結果。零eligible表示沒有符合該窗口條件的事件，不能填成0% accuracy。

[validation／test各regime完整對照](legacy_visibility_test_v1/validation_test_comparison.csv)保留兩個split；不把400個source×split記錄當成同一模型新的test score，也不把所有影格當獨立樣本估計顯著性。

## 5. 可以說什麼，還缺什麼？

- **已量測：**相同phase／ray／eligibility規則在完整test reference集通過技術一致性驗證；分母差異可逐來源、逐固定點追溯。
- **可支持：**舊raster visibility／confidence與幾何材料視線是不同的量，舊recovery數值需附原reference與分母定義。此問題不只在少量validation例子出現。
- **維持不變：**原RGB／XYZ／source timestamps、canonical GT／labels／gates、模型權重與舊prediction／score檔案；本次不以新visibility排除原all-point位置錯誤。
- **不能新宣稱：**沒有新memory收益、物件類別因果比較、natural bridge模型表現，或失敗完全來自某種單一renderer原因。
- **尚缺：**正式版本化reference的採用與評分政策、若改training labels則需公平重訓、合格clean dynamics及自然A/B/C。這些仍在原目標內；新from-scratch計畫仍等待人類確認。

## 6. 完整證據與重現

[200來源原始報告](legacy_visibility_test_v1/report.json)・[1,800列eligibility與點索引](legacy_visibility_test_v1/eligibility.csv)・[逐來源摘要](legacy_visibility_test_v1/source_summary.csv)・[獨立讀回](legacy_visibility_test_v1/independent_readback.json)・[固定設定](legacy_visibility_test_v1/config.json)・[數值公式AST／helper byte parity](legacy_visibility_test_v1/numerical_parity.json)。

完整測試 **177 passed、2 skipped，108.95秒，exit0**：[log](legacy_visibility_test_v1/tests.log)。新增split selection測試確認同seed的val／test、不同kind不混淆，missing／duplicate key與train拒絕；幾何公式仍與validation凍結版一致。

獨立讀回不import原幾何operator，核對全部source／diagnostic hashes、原ID／frames／timestamps、saved-ray標籤與confusion、1,800個15-frame分母及逐點索引。讀回不是第三套geometry engine；native／analytic雙實作比較在geometry job實際執行。新緊湊NPZ保存在`results/world_memory/legacy_visibility_test_v1/`，路徑與hash在report。

[幾何operator](legacy_visibility_test_v1/audit_operator.txt)・[ray operator](legacy_visibility_test_v1/ray_operator.txt)・[launcher](legacy_visibility_test_v1/launch_operator.txt)・[readback operator](legacy_visibility_test_v1/readback_operator.txt)・[發布proof](legacy_visibility_test_v1/PUBLICATION_AUDIT.json)。無新GPU模型推論、收資料、下載、訓練或W&B上傳。
