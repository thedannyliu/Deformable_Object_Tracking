# VGGT + TAPIP3D：固定人工 query 的實際執行

2026-09-05。主作業 `5704299`，使用已標註的 `aloha_high_ep000_5to10` 全部 250 幀、原始四個材料點 query。原始人工 CSV／備份不更動。這是 μ₀-style 幾何＋追蹤重建；DINOv2 query selection 尚未接入。

## 完成結果

主作業已成功完成，Slurm `COMPLETED / ExitCode 0:0`，總作業時間 3 分 1 秒。另在現有互動 allocation `5698220` 完成 continuous control，重用完全相同的 VGGT geometry，讓 TAPIP3D 處理整個 250 幀序列，取消外部 chunk 的重新初始化；TAPIP3D 自身仍使用內部 16 幀 sliding windows。兩次都使用全部 100 筆原始人工 reference，其中可見位置 79 筆、可見性 99 筆。

| 方法 | δ avg ↑ | AJ ↑ | 可見召回率 ↑ | EPE@256 ↓ |
|---|---:|---:|---:|---:|
| CoTracker3 offline（既有外部 baseline） | 24.30% | 4.50% | 8.86% | 12.38 px |
| VGGT + TAPIP3D，32 幀 progressive chunks | 14.18% | 5.88% | 45.57% | 27.14 px |
| 同份 VGGT + TAPIP3D，continuous control | 15.19% | 7.08% | 67.09% | 27.92 px |

δ avg 是在 256×256 座標下 1/2/4/8/16 像素閾值的平均 PCK；不能解讀成單一成功率。位置指標包含模型判為不可見的人工可見點，不會以模型 visibility 過濾分母。AJ 同時衡量位置與可見性，所以此表不能只看單一欄就給模型做一般排名。

對照初查：p0 在遮擋後預測偏向夾爪，重新可見後與人工角點明顯分離；p3 也偏離紙巾下角。p2 偏差相對較小。取消外部 chunk 重初始化並未消除位置偏差，但此對照仍共用分段 VGGT 幾何，不能排除 geometry／尺度／初始深度及材料點定義的影響，也沒有隔離某個單一原因。

VGGT 各 pass 的峰值 allocated 顯存不超過 8.91 GiB；progressive TAPIP3D 不超過 1.56 GiB，continuous control 為 6.58 GiB（不等於整個程序或 Slurm 的總記憶體）。16 幀整合測試、5 項 metrics／geometry 單元測試均通過；另核對所有 250 幀輸出、相機旋轉、原播放 FPS 與人工 CSV／備份 SHA 未改變。

比較入口：`results/vggt_tapip3d_comparison.html`。continuous control 產物：`results/aloha_high_ep000_5to10_vggt_tapip3d_continuous_5698220/`。各 run 的 `reference_metrics.json` 代表已完成評分；`run.json` 的 input_metadata 仍保留影像準備階段快照。

## 固定的執行設定

| 步驟 | 本次設定 |
|---|---|
| 影像 | 原 640×480、50 fps，全部 250 幀，無時間降採樣 |
| VGGT | 官方 VGGT-1B model.pt；camera/depth branches，BF16 autocast |
| VGGT 輸入 | 518×392，依官方預處理的 PIL bicubic resize，沒有裁掉影像 |
| 全域重建 | 每個局部 chunk 的首／中／末幀，共 24 個 anchors 一次輸入 |
| 局部重建 | 不重疊的 32 幀 chunks，最後一段 26 幀；每段對齊全域 anchors |
| 對齊 | 明確使用 camera-to-world poses 求 SE(3)，再轉回 world-to-camera；不額外做尺度校正 |
| 相機內參 | 全域 anchors 的內參取平均，所有 chunks 共用 |
| TAPIP3D | 官方 tapip3d_final.pth，strict=True 全部權重載入，384×512 原生解析度，6 iterations，16×16 support grid，BF16 autocast |
| Queries | 原始人工 t,x,y；以 VGGT 深度反投影為 world XYZ。全段只有原始 query 使用人工座標 |
| 跨段傳播 | 下一段以該點最近一次可見的有限 world XYZ 作初始化；若當段沒有有效位置，保留更早的有效位置並記錄 staleness |
| 可見性 | 保留原始 sigmoid 分數，主結果閾值 0.9；不以人工標註調參 |
| 投影評分 | 各影格自己的相機投影回原始 640×480；不作 arc-length 重參數化，與人工原影格直接對齊 |

TAPIP3D 的 RGB/depth 做一致 resize；像素中心轉換矩陣同時用於內參、query、預測回投。Queries 由 raw depth lift；點雲深度採官方 edge-filling（rtol=.08、normal_tol=15）。VGGT confidence 保留供診斷，本輪沒有依 confidence 丟棄 GT 點。

## 能回答的問題與實作差異

本輪可回答：「固定這四個人工 query 時，VGGT + TAPIP3D 的投影軌跡是否符合人工材料點 reference？」CoTracker3 是同片、同 query、同 reference 的外部比較基準。

不能直接回答 DINOv2 會選到哪些點、完整 TraceExtract 的有效資料 coverage、3D 公制精度、或 μ₀ 下游效能上限。人工 2D 正確也不能驗證 estimated depth 正確。

作者 TraceExtract 未公開，因此 chunk 長度、anchor budget、精確姿態對齊實作、深度邊界處理和 fallback 行為都必須列為本地重建選擇。SE(3) 不會校正單目尺度差異；本次 anchor 的全域／局部深度中位數比約 1.010–1.061。不能把本地重建誤差直接歸因於作者原始 pipeline。

## 檔案與重跑

- `results/vggt-tapip3d-5704299.log`：Slurm 全流程 log。
- `results/aloha_high_ep000_5to10_vggt_5704299/`：全域 anchors、每段原始 geometry、對齊後完整 geometry 與參數。
- `results/aloha_high_ep000_5to10_vggt_tapip3d_5704299/`：每段原始 3D/visibility、完整 predictions、query hashes、score、reference 對照影片。
- `results/vggt_tapip3d_setup/`：CUDA 編譯／環境紀錄與前 16 幀 smoke test；此 smoke test 不作完整片段評分。

在專案根目錄：

```bash
sbatch scripts/run_vggt_tapip3d.sbatch
```

程式分為 `scripts/run_vggt_geometry.py` 和 `scripts/run_tapip3d_geometry.py`，geometry cache 可重用。`--tracking-mode continuous` 可另作固定 geometry、無外部 chunk 重初始化的受控比較，需另外命名結果。不要重用有 predictions 的結果目錄。

環境保留 PyTorch 2.6.0+cu124；pointops2 以 PACE cuda/12.6.1、L40S sm_89 編譯成功。完整套件清單在 setup 的 environment_freeze.txt。載入 TAPIP3D 時略過重複的 CoTracker CNN 預初始化，再以 TAPIP3D 完整 checkpoint strict load 覆寫全部參數；沒有將 CoTracker3 預測代替 TAPIP3D。
