# E6 既有評估續跑：2026-10-28

**最新完成增量：**rope seed2 slots 的 producer `6653695`（1:33:09）與 CPU audit `6653696`（6:06）均 `COMPLETED 0:0`。全部1,100 cases（val200／test900）原始arrays／來源hashes／固定IDs／全部score windows獨立核對通過，共55,700個scalar comparisons，最大差異`1.12757e-17`；這一組原本0個完成，因此新增1,100。累積dated＋incremental數值驗證為 **17,600／19,800**，尚缺rigid seed2 GRU／slots共2,200；沒有重新核對全體17,600個arrays，也不是H3或clean native WM品質驗收。[完整數值readback](e6_recovery_20261028/numeric_increment_v3/NUMERIC_READBACK.json)・[增量發布與Slurm證據](e6_recovery_20261028/numeric_increment_v3/PUBLICATION_AUDIT.json)。

**最後兩組的實際狀態：**既有2,000-step fits、backbone、E4/E5 stages、200個共用val/test來源hashes與2,200個互不重疊的missing輸出路徑已完成核對。沿用原worker bytes及獨立verifier，尚未提交GPU。Rope全組稽核完成後，兩次fresh quota採樣顯示：預留2,200×4.5MiB＋64MiB並維持8GiB餘裕，仍缺 **7,927,656,448 bytes≈7.38GiB** 可用空間。沒有刪唯一證據、放寬輸出規格或用home作overflow。[準備證明](e6_recovery_20261028/wave3/PREPARATION_CHECK.json)・[實際capacity gate](e6_recovery_20261028/wave3/CAPACITY_AFTER_ROPE_AUDIT.json)・[完整固定輸入計畫](e6_recovery_20261028/wave3/plan.json)。若儲存狀態變更，需重新核對容量才能提交；準備完畢不算實驗完成。

**後續安全空間排查：**只讀盤點本專案checkpoint與world-memory模型結果中的117個模型路徑。大型檔案（≥16MiB）有72個獨立inode，其中48個同大小候選共讀取約8.76GiB並計算SHA-256，沒有任何逐byte相同的重複群。其餘45個小檔即使全部可回收，allocated bytes上界也只有約128.84MiB，不能填補7.38GiB缺口；這不代表小檔可刪。沒有刪檔、替換inode、改動權重或安裝環境。[完整bounded inventory與hashes](e6_recovery_20261028/wave3/storage_inventory/hash_report.json)・[獨立核對](e6_recovery_20261028/wave3/storage_inventory/INDEPENDENT_CHECK.json)。另外一個廣域`du`在Lustre IO等待超過9分鐘後停止，保留[不完整輸出](e6_recovery_20261028/wave3/storage_inventory/top_sizes_PARTIAL.txt)，沒有將其當成完整目錄總量。此排查不宣稱整個檔案系統沒有其他重複內容；它只確認這批已核對模型檔案無法提供足夠的安全去重空間。

**剩餘依賴：**舊E6最後2,200 cases需要額外持久容量與重新admission；正式自然遮擋A/B/C、合格clean baseline與H2/H3仍受新訓練／資料／環境線尚待人類survey確認的限制。當前queue只剩原有兩個VSCode IDE allocations，沒有model producer／numeric audit可繼續等待。原研究範圍與未完成條件保留，[逐項依賴核對](e6_recovery_20261028/wave3/storage_inventory/REMAINING_GATES.json)沒有把17,600、GT QA或候選模型當成完整研究完成。

**簡報更新：**[V10英文簡報與51頁中文講稿](../../presentations/weekly_20261027/v10/README.md)已合併17,600-case進度及400val＋test來源reference QA；原38支影片、數值表及個人demo空白50／51保留。其餘49頁未改。沒有新增memory-gain宣稱。

下文保留原始啟動紀錄與當時snapshot；不能把歷史的「尚未完成」或當時未分配空間視為即時狀態。

**這是執行紀錄，尚非新實驗結果。** 既有 18 個 memory fit artifacts 均已完成，但原始 census 只有 14,702／19,800 個 forecast cases；仍缺 5,098。本次恢復其中兩個已訓練模型的缺漏評估，沒有重新訓練，也沒有啟動待確認的 from-scratch 計畫。

## 為什麼先跑這兩組？

| 組別 | 既有完整 cases | 本次補跑 | 合併後應驗收 |
|---|---:|---:|---:|
| Rigid / training seed1 / slots | 249 | 851 | 1,100 |
| Rigid / training seed2 / FF | 153 | 947 | 1,100 |
| 本次合計 | 402 | 1,798 | 2,200 |

這兩組是原設定中較接近完成的缺漏組，續跑順序由完成度與儲存預算決定，沒有依模型分數挑選。其餘 rigid seed2 GRU、rigid seed2 slots、rope seed2 slots 共 3,300 個 cases 仍在完整研究範圍內；目前未為它們分配新的輸出空間。即使本次兩組全部通過，也只會成為 16,500／19,800，不是 E6 全部完成。

## 沿用什麼實驗設定？

- 使用原來訓練完成的 memory 與 occlusion-trained IWS backbone checkpoint，固定 hash，不做 gradient update。這裡的 backbone 是 legacy 模擬訓練模型，**不是官方實拍 PushT released checkpoint**。
- 使用原來的 frozen package `phased_pipeline_code_v1`，其 `memory_evaluate.py` 與目前程式逐 byte 相同，SHA256 為 `76d7eeb0f899c1963aa6e619b18eee0e1ddcb261273431bf42899229a2fc0de0`。模型架構、張量運算與 scoring 都沒有修改。
- 每組 validation：100 個來源 × L0／L18；test：100 個來源 × L0／4／5／9／10／18／20／36／40。Train／val／test physical seeds 不重疊。
- 真實 RGB0–31 作 burn-in；之後預測 frame32–95，沒有注入未來 RGB 或物理 GT。原設定的 occluder bit 仍存在，不能將此當成未知自然遮擋測試。
- FP32、TF32 關閉、完整 MATH SDPA；每個新 case 必須執行 encoder32、dynamics64、attention704、decoder192、memory updates96。
- 原設定見 [memory config](../../../configs/world_memory/memory.json)。[原始驗收狀態](ACCEPTANCE_LEDGER_20261028_zh_TW.md)與[品質限制](USER_REQUEST_CLOSURE_20261028_zh_TW.md)仍適用。

## 怎麼避免改壞舊結果或填滿空間？

所有新輸出放在 `results/world_memory/e6_recovery_20261028/forecasts/`。已完成的 402 個舊 cases 經 checkpoint／completion／artifact hashes 核對後，只在新目錄建立指向原位置的 symlink。原始 forecasts、reports、stages、失敗 worker 記錄不覆寫、不搬移。新 evaluator 再驗一次舊 cases，並只產生缺漏 cases；不能重跑已完成 cases 後選較好的版本。

準備程序也核對 frozen package、設定、training status、原 E4／E5／fit prerequisite stages，以及所有來源 episode／metadata hashes。兩組的完整輸入與 link 清單保存在 [固定計畫](e6_recovery_20261028/plan.json)。

規劃時 scratch 約 18.78 GiB 可用。本次保守預留每個新 case 4.5 MiB，外加 64 MiB metadata，共約 7.964 GiB；預期保留約 10.82 GiB 可用，超過 8 GiB planning floor。每個 worker 每 5 秒查 quota；低於 8.25 GiB、或連續 30 秒無法觀測 quota，會終止自己的直接 forecast child，保留 partial artifacts。Home 不作實驗 overflow。

## 排程與驗收

起初提交 H100 jobs `6650892`／`6650893`，皆為 PENDING。確認 `6650892` 尚未執行後取消，並取消其仍在等 dependency 的 CPU audit `6650898`；原始提交記錄保留。重複核對現有 H200 allocation `6636590` 的 GPU0 為 0 MiB／0% 後，rigid seed1 slots 改在 **step `6636590.10`** 執行。Rigid seed2 FF 仍由 H100 job `6650893` 排隊，CPU audit `6650899` 以 afterok dependency 等待。沒有取消或更動使用者 IDE allocation。

H200 與 H100 的實際裝置及版本由各 case 的 runtime metadata 記錄；不假定跨裝置輸出逐 bit 相等，也不把不同裝置 wall time 當作公平速度比較。

Producer 成功不等於驗收成功。兩組各須以獨立 CPU readback 檢查全部 1,100 cases（包含沿用的舊 cases）：

1. Slurm producer 為 COMPLETED 0:0，report 來源數／lengths／rows 完整。
2. 每個 checkpoint、source、completion、score 與完整 prediction NPZ hash 正確；point IDs 與 source frame IDs 相同。
3. 從保存的 arrays 獨立重算全部位置、coverage、PCK、visibility、RGB MSE／color IoU windows，並與 group report 逐項對應。
4. 不以預測 visibility 排除位置錯誤；缺失／非有限位置照原協定作失敗處理，無有效分母時維持 undefined。

獨立 verifier 沿用先前已使用的 readback arithmetic，唯一修改是 forecast 查找路徑；[衍生證明](e6_recovery_20261028/audit_derivation.json)記錄原始／新 operator hashes 及唯一一行更動。只有通過後，才增加正式完成數或更新簡報結果。

即使指標驗證通過，結論仍只屬於這些 legacy checkpoints 與 readouts 的條件式結果。它們沒有通過新的 clean-generation competence gate，不能由此宣稱 memory limitation、structured-memory 泛化改善，或完整 p／v／feature／confidence memory 已完成。

## 實際入口與目前狀態

- [提交當時的狀態快照](e6_recovery_20261028/STATUS_AT_SUBMISSION.json)：區分 RUNNING／PENDING、producer completion 與 numeric readback；時間以 JSON 內欄位為準。
- [原始 GPU jobs](e6_recovery_20261028/jobs.json)／[原始 CPU audit jobs](e6_recovery_20261028/audit_jobs.json)：保留被替換的 pending jobs。
- [Operator 與來源 hashes](e6_recovery_20261028/OPERATORS.json)：完整 operator copies 同目錄，內容為歷史執行紀錄，不應直接重送造成重複 writer。
- 即時本機狀態：`PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 results/world_memory/e6_recovery_20261028/status.py`。歷史觀測追加在 `status_history.jsonl`，不以 observation timeout 判定 job 結束。

續跑本身沒有修改 ML 運算程式；原先執行前的測試為 165 passed、2 skipped。後續新增 inventory 後已重新執行完整測試，結果為 **174 passed、2 skipped（128.44 秒）**；科學輸出仍須上述獨立 readback。從零訓練仍等使用者確認 [survey](IWS_FROM_SCRATCH_SURVEY_zh_TW.md)。

## 後續合併 inventory

後續新增 [memory_cohort.py](../../../scripts/world_memory/memory_cohort.py)，不修改正在跑的 frozen evaluator 或舊 `final-report` 的驗收條件。它依原設定枚舉全部 19,800 個 case keys，合併原快取與續跑目錄；同一份完成輸出的 symlink 不重複計數，不同完成內容則直接失敗，沒有任意選新版或較好分數。

它檢查 checkpoint、scores hashes、來源／training seed／window／實際操作次數，保留所有 missing／partial cases。Prediction NPZ 只確認存在與非空，保留 receipt 宣告的 digest，**不把 metadata inventory 當成 prediction array hash 或數值重算驗證**。即使將來 metadata 齊全，仍標示需要 numeric readback，不會輸出 H3 結論。Producer 還在執行時，coverage 是起訖期間逐案讀取的觀測，不能視為單一時間點的原子快照。

九個 regression tests 涵蓋完整固定 grid 的計數、symlink 去重、衝突 attempts、hash 變更、缺失 prediction、錯誤來源／seed／未執行 attention 與重複 windows。可執行入口見 [package README](../../../scripts/world_memory/README.md)。[程式與測試驗證](e6_recovery_20261028/INVENTORY_CODE_VALIDATION.json)不代表實際全量 inventory 或 numeric readback 已完成。

## 新輸出的兩個固定 case smoke readback

從準備時凍結的 missing list，各取第一個 case，沒有按分數挑選：

| 組別 | 實際新 producer | 固定 case | Readback |
|---|---|---|---|
| Rigid seed1 slots | H200，`6636590.10` | Test physical seed20005，L10 | 通過 |
| Rigid seed2 FF | H100，`6650893` | Val physical seed10076，L18 | 通過 |

兩個 case 的 source／完整 prediction NPZ hash、point／frame IDs、FP32 latents／XYZ、visibility probability、uint8 RGB 與全部保存的 score windows 已核對，獨立重算 **112 個 scalar comparisons**，最大差異 `5.2042e-18`。[原始 readback 報告](e6_recovery_20261028/FIRST_MISSING_READBACK.json)保留來源、hashes、裝置與明確 scope。

這是新輸出介面與數值格式的 smoke check，**沒有完成兩組共 2,200 cases 的認證，也不代表模型有好的物理預測品質**。兩個 producer 仍在跑時，H100 的 CPU audit 仍等待 afterok；H200 的完整 audit 將在 step 成功後提交。正式完成數維持歷史 snapshot，簡報尚不加入未驗證的效果量。

## 全量 metadata 觀測 V1（08:12:19–08:26:07 EDT）

19,800 個預期 case keys 的掃描已正常結束；獨立核對 `cases.csv` 與 `missing.csv` 的 unique／disjoint／exhaustive 性質及 18 個 group totals，結果如下：

| 分類 | Cases |
|---|---:|
| 從原快取讀到的唯一 cases | 14,702 |
| 在此次逐案掃描期間讀到的新 cases | 232 |
| 合併後的唯一 cases | **14,934** |
| 尚未讀到完成 receipt 的 cases | **4,866** |
| 已排除的舊 case 重複連結 | **402** |

[18 組明細](e6_recovery_20261028/inventory_v1/GROUP_COUNTS.csv)・[原始 inventory report](e6_recovery_20261028/inventory_v1/report.json)・[完整 case index](e6_recovery_20261028/inventory_v1/cases.csv)・[完整 missing index](e6_recovery_20261028/inventory_v1/missing.csv)・[獨立 key／alias 核對](e6_recovery_20261028/inventory_v1/PUBLICATION_AUDIT.json)・[原快取／續跑來源交叉核對](e6_recovery_20261028/inventory_v1/ORIGIN_CROSSCHECK.json)。

**這是逐案 metadata 觀測，不是全量 prediction-array hash／數值認證，也不是即時進度或 H3 結果。**兩個 producer 在掃描期間仍持續新增檔案，因此不能把 14,934 稱為掃描結束那一刻的所有現存 cases；較晚的 worker counter 較大是正常的。原正式結果的驗證 scope 與 dated snapshot 分開保留，完整 numeric readback 仍待各 producer 完成。

Artifact 版本採不可變目錄；closed inventory report／CSVs 在工作與公開證據位置共用 inode，沒有額外複製 prediction arrays。後續觀測使用新 attempt／版本，不改寫此份歷史資料。

## 接續 wave2：rope seed2 slots（目前只完成前置核對）

下一組是原 E6 已訓練完成、尚缺全部 **1,100 個 forecasts** 的 rope seed2 slots。不是新架構或新訓練；沿用舊的 2,000-step memory fit、凍結 backbone、來源／lengths／sampling 協定與獨立 verifier。它仍是 legacy 模擬模型，不能稱為官方實拍 PushT pretrained 結果。

已重新核對 frozen package、checkpoint、E4／E5／fit prerequisite stages、200 個 val／test 來源 episode／metadata hashes，以及 train／val／test 分隔。準備時原快取沒有這 1,100 個完成 cases，新的輸出位置也尚不存在。評估將寫入同一個 recovery forecasts root 的 `rope/seed2/slots/`，與目前兩組 rigid 完全分開；不改寫正在執行的兩組 plan／worker／輸出。

接續的 CPU dispatcher 已啟動；以下記錄啟動當時的狀態：**沒有提交 wave2 GPU job、沒有開始這組 inference**。即時狀態見本機 `wave2/dispatch_execution.json`。它逐次查核既有 Slurm handles，依序要求：

1. 現有兩個 producer 都確定 `COMPLETED 0:0`。
2. 各自完整 1,100 cases 的獨立 numeric readback 報告為 passed、來源／模型／verifier hash 符合，且實際 CPU audit jobs 也為 `COMPLETED 0:0`。兩個 smoke cases 不足以通過這一關。
3. 重新量測 quota，間隔 10 秒的兩次量測都足以預留 **4.896 GiB**（1,100 × 4.5 MiB＋64 MiB metadata），且仍保有 8 GiB planning floor；quota 不穩定或容量不足就不提交。
4. 才提交**單一獨立 H200 batch**，並立刻附上 afterok CPU audit。兩個 batch 不依賴 IDE session 長期存活；既有 IDE allocation 不更動。新 worker 仍每 5 秒監控 8.25 GiB quota guard，只能終止自己的 forecast child。

Wave2 的 worker 與 wave1 **逐 byte 相同**，沒有改模型或 scoring。Dispatcher 的 `--check-only` 已確認目前等待的確實是兩個 RUNNING producers 與尚未完成的 full readbacks，沒有送出 GPU 工作。[前置驗證](e6_recovery_20261028/wave2/PREPARATION_VALIDATION.json)・[固定計畫](e6_recovery_20261028/wave2/plan.json)・[實際 dependency 查核](e6_recovery_20261028/wave2/dependency_check.json)・[啟動當時的 dispatcher 狀態](e6_recovery_20261028/wave2/DISPATCH_AT_START.json)。這些是準備與排程證據，**不是通過容量驗收或完成實驗的證據**。

工作入口位於 `results/world_memory/e6_recovery_20261028/wave2/`；有 live dispatcher 時不得另行送出相同 rope seed2 slots writer。即使前兩組及 wave2 未來全部通過，也仍有 rigid seed2 GRU／slots 共 **2,200 cases** 及其他研究要求未完成。官方環境／新資料／從零訓練仍等待 survey 確認。

## 儲存格式可行性：保留負結果，沒有採用變更

為確認能否在既有 quota 下完成剩餘評估，另做一個 **RAM-only、無損儲存測試**。固定使用兩個 kind、training seed0 slots、各 static／moving／contact regime 最小 numeric validation seed，以及 L0／L18，共 12 個已保存 cases；沒有依誤差或壓縮表現挑選來源。這不是新模型實驗。

| 格式 | 平均大小（MiB/case） | 相對原始 NPZ | 平均寫入秒數 | 需新 reader schema？ |
|---|---:|---:|---:|---|
| 原始 NumPy DEFLATE／C order | 2.886 | 100.0% | 0.275 | 否 |
| 原生 NPZ LZMA／C order | 2.297 | 79.6% | 2.029 | 否 |
| 原生 NPZ LZMA／Fortran order | 2.364 | 81.9% | 1.983 | 否 |
| 原生 NPZ DEFLATE／Fortran order | 2.979 | 103.2% | 0.330 | 否 |
| RGB lossless PNG level3＋其他原樣 arrays | 2.387 | 82.7% | 0.368 | 是 |
| RGB lossless PNG level9＋其他原樣 arrays | 2.238 | 77.5% | 0.936 | 是 |

數值為 12 個固定 cases 的平均；寫入時間只涵蓋 CPU encoding／container writing，**不是 GPU inference latency**。原生 NPZ 使用標準 `numpy.load` 重新載入；PNG payload 另外 lossless decode RGB。總共 **72 次 roundtrips、432 個完整 array byte comparisons**，所有 field names／dtype／shape／canonical C-order bytes 都完全還原，包括原來的 uint8 RGB、FP32 latents／XYZ、visibility 與 IDs。原始 NPZ hashes 在測試前後不變；NPZ container metadata／壓縮 representation 不要求與原檔逐 byte 相同。沒有將候選 prediction arrays 另存到 disk，peak RSS 沒有獨立量測。

**決定：保持現有 frozen storage interface、active workers 與 wave2 plan 不變。**原生 LZMA 約省 20%，但這批寫入時間約為原本 7.4 倍；最佳 PNG 候選約省 22.5%，還需要額外的 reader schema。這些樣本不能給未來每個 case 的大小上界，也不能據此保證整個剩餘 grid 都放得下，因此沒有為了省空間改寫舊 artifacts／hashes、丟棄 arrays 或改變精度。原本的容量驗收仍然有效。

[全部格式明細](e6_recovery_20261028/storage_benchmark/SUMMARY.csv)・[原生 NPZ 原始測量](e6_recovery_20261028/storage_benchmark/report.json)・[PNG payload 原始測量](e6_recovery_20261028/storage_benchmark/png_report.json)・[獨立來源 hash／roundtrip accounting](e6_recovery_20261028/storage_benchmark/PUBLICATION_AUDIT.json)。這是儲存工程證據，沒有增加正式 E6 numeric certification，也沒有新的 world-memory 結論。剩餘容量問題會繼續以保留現有專案與原始結果為前提處理；home 不作大檔 overflow。

## Numeric increment V1：rigid seed1 slots 已完成全組驗收

Producer `6636590.10` 為 `COMPLETED 0:0`，耗時1:10:45；其後 CPU audit **`6653356` 亦為 `COMPLETED 0:0`**，耗時7:28。原先851個缺漏cases全部產生，與249個舊cases合成整組1,100（val200、test900）。獨立 verifier 對完整 NPZ／source hashes、fixed point／frame IDs、全部保存的 position／coverage／PCK／visibility／RGB MSE／IoU windows 核對，**60,200 scalar comparisons，最大差異 `2.7755575615628914e-17`**。

| 驗收項目 | 數量 |
|---|---:|
| 本組完整重算 cases | 1,100 |
| 其中既有、再次核對的 cases | 249 |
| 本次新增驗證 cases | **851** |
| 原累積 dated 驗證紀錄 | 14,702 |
| 新累積 dated＋incremental 驗證紀錄 | **15,553／19,800** |
| 尚未完成全組驗收 | **4,247** |

[原始 full readback](e6_recovery_20261028/numeric_increment_v1/NUMERIC_READBACK.json)・[增量發布核對](e6_recovery_20261028/numeric_increment_v1/PUBLICATION_AUDIT.json)・[更新前原始 audit JSON](e6_recovery_20261028/numeric_increment_v1/PREVIOUS_E6_RECOVERY_AUDITS.json)・[canonical incremental audits](E6_RECOVERY_AUDITS.json)。舊記錄原 bytes／hash 保留；新增只計851，沒有把所有1,100都當作新case。

這裡的 case 是 source×length×method×training seed，**不是1,100個獨立物理場景**；此組只有一個 training seed，val／test各100個物理來源。驗證的是舊模型數值與 artifacts，沒有通過新的 clean-generation competence gate，也不支持單憑此組宣稱 explicit memory 改善或 H3 成立。其餘舊紀錄沿用原 dated 驗證範圍，沒有聲稱這次重新讀取全體15,553個 arrays。

發布 operator 的第一次嘗試因舊 JSON 最早三個 entries 缺少 increment-count 欄位而停止，尚未寫入 canonical 檔或建立發布目錄；log／operator保留在 working directory。第二次只補足 accounting compatibility：從原 hash-audited snapshot 核對該三組的增量為784／626／496，連同已存在欄位合計，與原14,702總數一致。沒有把較早的10,458-case observation取代原dated 10,556 verified base，也沒有重算或改寫舊模型結果；欄位來源 hashes 記錄於增量 proof。

H200 step 結束後已確認 allocated GPU0 回到0 MiB／0%；IDE allocation 保留。FF 與其完整 readback 尚未完成時，rope dispatcher 會繼續等待。這份數值增量將與接下來通過的 FF 驗收一併更新英文簡報及中文講稿；未完成的 H3 效果量仍不填入。

## Numeric increment V2：FF 驗收通過，合計16,500／19,800

Rigid seed2 FF 的 producer **`6650893` 與 CPU audit `6650899` 均 `COMPLETED 0:0`**，分別耗時1:15:15與5:32。全組1,100 cases（val200、test900）獨立重算60,200 scalar comparisons，最大差異 `1.734723475976807e-17`；153個舊cases再次核對，只新增 **947**。

[原始 full readback](e6_recovery_20261028/numeric_increment_v2/NUMERIC_READBACK.json)・[發布核對](e6_recovery_20261028/numeric_increment_v2/PUBLICATION_AUDIT.json)・[更新前15,553-case紀錄](e6_recovery_20261028/numeric_increment_v2/PREVIOUS_E6_RECOVERY_AUDITS.json)。兩組合計重新核對2,200 cases，其中402個舊cases不重複計算：14,702＋851＋947＝**16,500／19,800**，尚有 **3,300** 未完成全組驗收。這些是兩個training seeds在同一批rigid來源上的source×length條件，不是2,200個獨立物理場景。

完整數值驗證不代表baseline的clean生成品質或H3已成立。現有fits、labels、geometry、supervision、source splits與實際clock範圍都維持原定義；舊failed jobs與原始結果不改寫。更新後[英文簡報V8](../../../results/weekly_progress_20261027_v8/Weekly_Progress_EN.pptx)與[50頁繁體中文講稿](../../presentations/weekly_20261027/v8/SPEAKER_NOTES_zh_TW.md)只更新完成數與驗證範圍；原38支影片及數值成本表不變。

## Wave2 已通過前置條件並開始既有 rope 評估

兩組完整readbacks與實際Slurm狀態均通過後，dispatcher重新量測scratch可用bytes為14,669,103,104與14,669,099,008。扣除4.896 GiB預留後仍有 **8.765 GiB**，超過8 GiB planning floor，才提交H200 producer **`6653695`** 與afterok CPU audit **`6653696`**。這是已訓練rope seed2 slots的1,100-case評估，沒有新訓練、環境安裝或data collection。

[Capacity／submission原始紀錄](e6_recovery_20261028/wave2/DISPATCH_AFTER_ADMISSION.json)保留兩個已完成prior audits的hashes、quota與完整sbatch指令。GPU工作開始後仍有5秒quota guard，CPU audit只有afterok才會執行。Live進度仍不直接加入16,500-case驗證紀錄。原有CPU與H200 IDE allocations保留；新H200是獨立Slurm batch。

本機 `results/world_memory/e6_recovery_20261028/status.py` 已支援三組，分開顯示producer completion manifests、numeric report是否passed，以及實際CPU job是否COMPLETED；每次仍查同一批真實handles。較早的status snapshots與operator copies保留原版，沒有回寫歷史數字。
