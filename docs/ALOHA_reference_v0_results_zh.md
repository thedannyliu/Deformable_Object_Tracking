# ALOHA 人工 reference v0：2026-09-05

Slurm 作業 **5704198** 已完成（ExitCode 0:0，總作業 1 分 52 秒），執行 CoTracker3 scaled offline，L40S、FP32、seed 0。輸入為 episode 0 的 5–10 秒片段，640×480、250 幀、4 個人工 query，模型 forward 18.78 秒，peak allocated GPU memory 18.17 GiB。官方 predictor 的可見性閾值為 0.9。

人工 CSV 和備份逐筆一致，來源影格／query／protocol 核對通過：100 筆，79 visible、16 occluded、4 out_of_frame、1 ambiguous。每點預期的 25 個稀疏取樣均齊全。queries JSON 從既有備份原樣復原。原始 CSV 與備份未更動。

| 指標 | 結果 |
|---|---:|
| δ avg（1/2/4/8/16 閾值平均） | 24.30% |
| Average Jaccard | 4.50% |
| 人工可見時模型也判可見 | 7/79（8.86%） |
| 可見性判定正確率 | 27.27%（99 筆） |
| 位置平均誤差，256×256 座標 | 12.38 px |
| 位置 P90 誤差，256×256 座標 | 26.07 px |

位置指標分母包含所有已標且人工可見的 79 筆，即使模型判不可見也計算位置誤差；ambiguous 與 query 當幀不計分。這是單片、4 點、單一標註者的稀疏 reference v0，不是官方 benchmark。

對照圖初查顯示，後段人工可辨的紙巾角點附近，模型多數仍判不可見且座標偏離；p0 在遮擋後再出現的位置落差尤其明顯。p3 的 23 筆人工可見取樣全部被模型判為不可見。初始化影格的預測與傳入 query 差異小於 0.0001 工作像素，未見 query 座標縮放不一致。這不等於全部人工材料身分已確認，仍應複核遮擋後的角點身分、邊界定義及可見性。

下一個診斷應保存模型原始 visibility 分數，檢查官方閾值的影響，並另做第二人盲標／仲裁。若因看過模型後修正人工標註，另存 v1、保留 v0 與修正理由，不可只改到接近模型。此輪只跑了 CoTracker3；尚未驗證 μ₀ 的 TAPIP3D/VGGT 教師，也尚無下游訓練介入，不能據此宣稱 tracking 限制 μ₀ 上限。

產物位於 `results/aloha_high_ep000_5to10_cotracker3_5704198/`：`review.html`、`reference_overlay.mp4`（原播放 50 fps）、`reference_contact_sheet.jpg`、`reference_errors.csv`、`per_point_metrics.json`、`reference_metrics.json`。影片只在實際人工標過的影格畫 reference，不插值；綠圈人工、粉紅十字模型可見、灰叉模型不可見。舊 `overlay.mp4` 僅含預測且為 15 fps。

`run.json` 中 input_metadata 的 unannotated 是準備影像時的歷史快照，accuracy_status 也是推論階段寫入；完成評分狀態以 `reference_metrics.json` 及本報告為準，不修改會影響 protocol 的輸入 metadata。
