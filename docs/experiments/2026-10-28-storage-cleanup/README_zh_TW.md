# 2026-10-28 儲存空間清理：項目 1、2 已完成

依使用者明確指定，只清除已提出的兩項：舊 3D baseline 可重建的 sensor cache，以及 v1–v5 簡報 ZIP 匯出包。共移除 **29 個檔案、8.6305 GiB allocated space**。

| 項目 | 檔案數 | 回收 GiB | 驗證 |
|---|---:|---:|---|
| `results/3d_audit/sample_baselines/{cloth,fabric}/{5,10,15,30}fps/clip/{rgb,sensor_depth,sensor_mask}.npy` | 24 | 8.2399 | 從保留的來源重建，每個 NPY 的完整 SHA256 都與舊檔相同 |
| `results/weekly_progress_20261027_v{1,2,3,4,5}/Weekly_Progress_Package.zip` | 5 | 0.3906 | 全部 983 個 archive members 都在原目錄保有內容完全相同的檔案 |

個人 scratch 配額 300 GiB；刪除前最後一次量測約剩 9.736 GiB，刪除後約剩 **18.367 GiB**。這是當下個人 quota 快照，其他正在執行的 VR 工作仍可能增加用量；不是整個 Lustre 檔案系統的 `df` 餘額。精確數值見 [quota_summary.json](quota_summary.json)。

原始 RGB-D、mask、相機 calibration、GT／queries／source-frame mapping、graph、幾何檔、模型預測、分數、既有影片、v1–v10 PPTX 與講稿全部保留。清理前後核對 **1,243 個保留檔案的 SHA256 與檔案狀態，完全一致**。沒有清理 pretrained weights、Python 環境、WM forecast／latent／recovery 輸出或正在使用的 VR 資料與結果，也沒有啟動新模型實驗。

為保留重跑能力，已修正 [run_sample_baselines.py](../../../scripts/run_sample_baselines.py)：既有 `geometry.npz` 存在但陣列被清掉時，會先核對原始 RGB-D SHA256、原始 frame mapping 與尺寸，再只重建缺少的陣列。寫入使用暫存檔與完整檔案發布，不覆寫既有 cache 或既有 scientific outputs。兩種真實資料都實際跑過 5 FPS 的重建，驗證生成的三個檔案與舊檔逐位元相同；測試副本已移除。

之後若要重跑舊分析，可以先用既有 CLI 恢復需要的 cache。例如只恢復 cloth 的 5 FPS 資料：

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/run_sample_baselines.py --object cloth --strides 6 --prepare-only
```

`--strides 6` 對應 30 / 6 = 5 FPS；恢復全部 cloth 與 fabric 的四種 FPS 會重新占用約 8.24 GiB。上述命令是後續操作說明，本次清理完成後未重新生成這些 cache。直接讀取陣列的舊工具，須先執行準備流程。

舊 ZIP 路徑現在刻意不存在；舊 ZIP 下載連結因此不再有效。原 PPTX、講稿、PDF、素材與預覽仍在各自原目錄，可以重新打包，但不保證新 ZIP container 本身的 bytes／SHA256 相同。原 ZIP 的 SHA256、完整 member 對應與保留檔案雜湊皆記錄在 manifest 中；沒有改寫歷史驗證檔來假裝原 ZIP 仍存在。

驗證與執行記錄：

- [manifest.json](manifest.json)：29 個目標的 SHA256／inode／allocated bytes、24 個重建證明、983 個 ZIP member 對應及 1,243 個保留檔案紀錄。
- [receipt.json](receipt.json)：逐項刪除清單、實際完成時間與清理後檢查結果。
- [cleanup.py](cleanup.py)：本次一次性操作程式，固定 allowlist，沒有遞迴刪除。
- [verify.log](verify.log)、[delete.log](delete.log)：實際 CPU 執行結果；Slurm steps `6658290.4`、`6658290.6` 均 `COMPLETED 0:0`。
- [tests_result.json](tests_result.json)、[tests.log](tests.log)：使用專案 `.venv` 執行 `python -m pytest -q tests`，**185 passed、2 skipped**；Slurm step `6658290.5` 為 `COMPLETED 0:0`。新增四項 cache integrity 測試包含兩種資料、保留既有檔案、重複執行與拒絕錯誤來源／frame mapping。

首次兩個 Slurm 啟動因 `env` 路徑解析失敗，Python 尚未執行，沒有刪檔；失敗紀錄保留於 [verify_launch_failed.log](verify_launch_failed.log) 與 [tests_launch_failed.log](tests_launch_failed.log)。改用 `/usr/bin/env`、Python 絕對路徑及明確 PATH 後，上述驗證、測試與清理才正式完成。
