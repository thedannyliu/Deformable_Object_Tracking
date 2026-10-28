# 2026-10-27 儲存配額中斷與恢復紀錄

**後續 2026-10-28 更新：[完整驗證的重複壓縮副本清理](STORAGE_CLOSURE_20261028_zh_TW.md)。**原 Flow 專案 29,158 個保留項目與 archive 全部對上後，只移除重複的 10.955 GiB 壓縮檔；原專案檔案與 metadata 保留。Scratch 最新餘額約 18.96 GiB。下文的 quota 與「當時保留封存」均為 10/27 歷史快照。

本次清理獲使用者明確授權：scratch的cleanup-hold、Qwen2.5及不影響現有專案的快取；home優先清可重建快取。未刪除本研究的結果、資料、訓練checkpoint、Git或研究封存。

## 實際回收

清理前：Home約28.8/30GiB；scratch約300.04/300GiB。第一輪清理後Home約16.7GiB、scratch約277.6GiB；另清掉9個未使用的舊IDE builds後，Home降至**10.68/30GiB，剩19.32GiB**。Scratch精確去重另外回收1.852GiB，恢復中的實驗也會持續使用空間；quota可能因檔案關閉／非同步計帳略有變動。

| 區域 | 刪除項目 | 約GiB | 保留內容／影響 |
|---|---|---:|---|
| Scratch | cleanup-hold中的.cache、.npm、.vscode-server下載暫存 | 8.21 | .cleanup-audit保留；另存清理audit備份 |
| Scratch | Qwen2.5-Coder-7B-Instruct公開權重快取 | 14.20 | 保留模型revision與檔案清單；Monitor_AI_Sys日後使用需重新下載 |
| Home | uv套件下載快取 | 9.3 | 用uv cache clean，沒有force；三節點沒有程序引用該cache |
| Home | ~/.nv/ComputeCache | 0.500 | 可重建快取；未刪已安裝環境／extension |
| Home | ~/.npm/_cacache | 0.345 | 可重建快取；未刪已安裝環境／extension |
| Home | ~/.cache/vllm | 0.269 | 可重建快取；未刪已安裝環境／extension |
| Home | ~/.cache/warp | 0.104 | 可重建快取；未刪已安裝環境／extension |
| Home | ~/.cache/ms-playwright | 0.642 | 可重建快取；未刪已安裝環境／extension |
| Home | ~/.cache/ms-playwright-go | 0.123 | 可重建快取；未刪已安裝環境／extension |
| Home | ~/.cache/vscode-cpptools | 0.088 | 可重建快取；未刪已安裝環境／extension |
| Home | ~/.vscode-server/data/CachedExtensionVSIXs | 0.578 | 可重建快取；未刪已安裝環境／extension |
| Home | 9個已被取代且三節點未引用的IDE builds，含1個staging | 5.998 | 保留使用中的web build與最新remote-server build；extensions與設定保留 |

Qwen固定revision：`c03e6d358207e414f1eca0bb1891e29f1db0e242`。檢查三個目前配置的工作節點，沒有Qwen／home uv／Playwright cache的使用程序；保留正在使用的VSCode serve-web `e646868227c3e3a9e3f24277c8c7220be42c0be7`與最新remote-server `Stable-2242ebbb54efeeb0129e08e919e7e8d43033cd83`、已安裝extensions、`.codex`、Python runtimes與設定。

快取清除的實際影響：UV／Qwen再次需要的套件或權重會重新下載，CUDA／vLLM／Warp首次使用會重建編譯快取；Playwright日後若需要browser binary，須用所屬專案的環境重新安裝browser runtime。現有專案原始碼、已安裝Python環境及研究輸出保留。Qwen是公開pretrained權重快取，不是本研究自行訓練的checkpoint。

Home和scratch配額獨立；沒有把實驗大檔搬到home。本次bootstrap uv cache與.venv-iws有硬連結，沒有把5.7GiB顯示大小當成可回收量。

## 中斷影響與驗證

約11:35 EDT，scratch硬配額觸發EDQUOT。剩餘E6、primary watch6625682、collector6625683及deferred dispatcher6627269均失敗；延伸尚未被該dispatcher提交。E4／E5主批次已完成，E6未完成。

編輯中的`secondary.py`也因配額滿而被截斷；清出空間後先從Git atomically還原已提交版本，尚未完成的新功能另行整理。正式GPU作業使用凍結code snapshots，沒有使用這個中斷的worktree檔案。

恢復稽核對10,458個完成case的所有宣告artifact重算SHA，沒有發現bad-completion cases；15個memory checkpoint通過completed2000step／參數更新／SHA檢查。還有9,342個val＋test cases待完成。這不是最終3D誤差／source-level統計驗收。

共有15個未完成case或atomic-write片段被保留到`results/world_memory/quota_interruption_20261027/`，原位置與保留位置有逐項mapping；未覆寫或刪除已完成cache。

Rope seed1 slots恢復作業6627977已COMPLETED、exit0:0、用時12:12；只補98個test cases，沿用原H100類別、原frozen code／config／model／sampling，沒有重新調參。完成後對其全部1,100個val＋test cases重新計算宣告artifact hashes，全部通過。因此截至這個已驗證快照，累計10,556/19,800cases、7/18完整test shards；其餘9,244cases，不含後續正在產生的輸出。

接續兩個小批次6628109（rigid seed0 FF，H200）／6628110（rope seed2 GRU，L40S）已RUNNING。各預留3GiB，共6GiB；維持至少8GiB scratch安全餘額，沒有把所有剩餘或延伸實驗一次重啟。

## 已完成結果的精確去重

E5正式主批次共有2,880個重複NPZ路徑完成去重，回收**1.852GiB**。僅處理已有completed紀錄的native／sham／swap-all9控制檔；每個原檔、目標檔都重算SHA，確認符合原completion manifest後，再以atomic hardlink replacement共用內容，最後再次驗證。

所有檔名、原始bytes、completion檔與SHA均保持一致；未重寫任何數值。每個替換保留原inode／mtime、共享來源、SHA及回收量，方便追溯。這些正式cache須保持不可變；未來變更使用atomic replace，不能原地覆寫共享inode。

截至本次quota量測，scratch使用**276.23/300GiB，剩23.77GiB**；數值已包含恢復作業當時正在新增的結果。Home約10.68/30GiB，剩約19.32GiB。

## 下一步與容量限制

完整剩餘E6的保守prediction儲存估計為34.43GiB，仍大於清理後約22GiB餘額；此估計尚未包含全部cloth／counterfactual等延伸。因此採分批保留容量，不盲目重啟整張job graph。

第一批重複檔去重已完成；若容量仍不足，續查可保留所有bytes／路徑／checksum的重複內容或額外持久儲存；不把減少實驗條件、丟失原始結果或搬滿home當作解法。舊Flow研究的11GiB封存目前保留。

本地命令、逐項刪除紀錄、quota輸出、三節點程序核對及恢復mapping位於`results/world_memory/storage_recovery_20261027/`；工作stream為`runbook/streams/world_memory_execution.md`。

本次選定的影片／圖與詳解見[EXPERIMENTS_zh_TW.md](EXPERIMENTS_zh_TW.md)。

## 後續清理方案

1. 已確認的公開模型／下載快取及未使用舊IDE版本先清；清除前核對目前所有配置節點的程序，不清現行版本或正在開啟的檔案。
2. 已完成、不可變的結果如有完全相同檔案，只做SHA核對後的硬連結去重；保留每個歷史路徑、原completion檔與檔案bytes。共享的結果日後若要修改，須以atomic replace建立新檔，不能原地寫入。
3. 不以directory的du顯示大小直接估計可回收量：環境與uv cache的hardlinks可能已共享；使用inode/link count、allocated bytes及quota交叉核對。
4. 新工作先預留空間、分批補齊。不能把尚未完成的延伸、模型或資料刪掉來宣稱實驗完成；若容量仍不足，先增加可靠持久儲存或驗證無損儲存策略。
5. 本次保留原始資料、GT、已訓練checkpoint、失敗實驗與11GiB Flow封存。Home的19.32GiB餘額保留給日常環境，不移入實驗輸出。

可分享的機器可讀摘要與本地證據SHA：[STORAGE_CLEANUP_AUDIT.json](STORAGE_CLEANUP_AUDIT.json)。
