# 2026-10-28 安全清理：移除完整驗證的重複壓縮副本

依先前對 scratch 安全清理、保留現有專案的授權，本次移除一個 **10.955 GiB** 的重複壓縮備份。原專案的所有被封存檔案仍在原位置，沒有刪除本研究的資料、GT、模型、實驗輸出或失敗紀錄。

## 實際刪了什麼？

唯一刪除的路徑：

```text
/storage/ice1/2/9/eliu354/Archives/Flow-MBPO-PWM-20260904/results.tar.gz
```

這是舊 Flow 專案的第二份壓縮副本。原檔案完整保留在：

```text
/storage/ice1/2/9/eliu354/Projects/Flow-MBPO-PWM
```

共 **28,412 個 regular files、746 個 symlinks**；regular-file 內容合計 **36,480,288,563 bytes，約 33.98 GiB**。包含原 Git、dirty working tree、原始結果、W&B／TensorBoard 記錄與分析輸入。此處只說明當時被封存的保留項目，不宣稱更早已刪的模型／dataset tensors 被恢復。

**原壓縮備份已不再存在。**保留的是原專案檔案與封存清單／驗證收據，沒有另外建立獨立備份。原 checksum 留作歷史 provenance，不能再把舊 `sha256sum -c`／`tar -xzf` 指令當成目前可用的還原方式。封存目錄 README 已更新，舊 README 另存原 bytes。

## 刪除前後如何確認安全？

1. CPU **6636604.13，COMPLETED 0:0，22 分 26 秒**，完整串流讀取壓縮檔，逐一核對全部 29,158 個 archive members。
2. 每個 regular member 同時對照原 inventory SHA256 與目前原專案內容；每個 symlink 同時比對 target。沒有額外、遺失、變更或不支援的項目。
3. 壓縮檔本身 SHA256 符合舊驗證紀錄：`f2907107de25363fa0807f236b9f282981d847f5f6049ad97c8dcada38e721b0`。
4. 刪除前再核對原專案全部 29,158 項的 metadata，確認自完整 hash 驗證開始後無變更；沒有指向壓縮檔的 source symlink。
5. 檢查當時兩個配置中的工作節點及目前執行主機的 owned processes，沒有 archive open-file consumer；目前主機就是 CPU 節點，沒有把重複掃描冒充第三個獨立節點。搜尋執行程式亦沒有找到對該 archive 的引用。
6. 計畫與收據先寫入，最後只 unlink 指定的單一壓縮檔。刪除前後原 Flow project 的 Git status 完全一致。
7. 刪除後再次核對全部保留路徑、檔案大小、link targets 與未變的 timestamps；並用實際 Lustre quota 確認回收，而非只依 `du` 推估。

完整驗證沒有 extract、覆寫原專案或重新產生模型輸出。此壓縮副本 link count 為 1；刪除它確實釋出 allocated blocks。

## 空間現在多少？

| 項目 | 清理前 | 清理後快照 |
|---|---:|---:|
| Scratch quota 使用 | 約 292.00 / 300 GiB | 約 281.04 / 300 GiB |
| Scratch 餘額 | 約 8.00 GiB | **18.96 GiB** |
| 保留 8 GiB 操作底線後可用 | 約 0 | **約 10.96 GiB** |
| 實際 quota 減少 | — | **約 10.955 GiB** |

刪除收據第一次記錄的 quota 尚未更新；後續獨立快照才顯示 `294692864 / 314572800 KiB`。兩份都保留，沒有覆寫成看似同步計帳。刪除檔案的 allocated size 與 quota 淨差約數十 KiB，包含新增 audit metadata 與其他同期活動。

Home 維持約 **10.8 / 30 GiB**，沒有搬入實驗大檔。

這能解除目前接近硬配額的壓力，**不等於完整 E6、自然 WM 或從零訓練已有足夠容量**。[Scratch survey](IWS_FROM_SCRATCH_SURVEY_zh_TW.md)的壓縮路線規劃仍需約 60–80 GiB 可支配空間；現有約 10.96 GiB 不足。Survey 的資料下載、安裝、收集、訓練與 W&B 上傳仍等待確認，沒有因為清出空間而自行啟動。

## 證據與歷史紀錄

- [完整 archive／inventory／原專案內容驗證](storage_redundancy_20261028/verification.json)
- [具體清理計畫](storage_redundancy_20261028/cleanup_plan.json)
- [實際執行收據](storage_redundancy_20261028/cleanup_execution.json)
- [刪除後來源與 quota 獨立核對](storage_redundancy_20261028/quota_and_source_postcheck.json)
- [發布 hash audit](storage_redundancy_20261028/publication_audit.json)
- [完整 verifier](storage_redundancy_20261028/verification_operator.txt)／[guarded cleanup operator](storage_redundancy_20261028/cleanup_operator.txt)

另在原封存 metadata 目錄保留 `REDUNDANCY_VERIFIED_20261028.json`、`CLEANUP_20261028.json` 與 exact operator copies。這些是歷史操作記錄；驗證程式需要原壓縮檔，不能在檔案已移除後直接重跑。

前次 10/27 的清理與 quota 中斷紀錄仍在 [STORAGE_RECOVERY_zh_TW.md](STORAGE_RECOVERY_zh_TW.md)，其中「保留 Flow 壓縮封存」描述當時的狀態；本頁記錄完整驗證後的新操作。
