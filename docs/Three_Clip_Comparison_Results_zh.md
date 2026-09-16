# 三部影片的追蹤結果與精簡英文簡報

2026-09-06。新增 `youtube_wipe_table` 已完成 CoTracker3 online、BootsTAPIR、AllTracker，以及 VGGT＋TAPIP3D progressive／continuous。前兩部影片的預測未重跑、GT 未修改；共同分數改為三片等權平均。

[精簡英文 PPTX](../results/presentation_v2/Trackers_Audit_EN_3clips.pptx) · [PDF 預覽](../results/presentation_v2/Trackers_Audit_EN_3clips_Preview.pdf) · [三片共同比較](../results/common_metrics.html) · [擦桌 GT overlays](../results/youtube_wipe_table_results.html)

## 本次結果

| 方法 | 擦桌 δ ↑ | 擦桌 AJ ↑ | 三片平均 δ ↑ | 三片平均 AJ ↑ |
|---|---:|---:|---:|---:|
| VGGT + TAPIP3D progressive | 2.45% | 0.98% | 15.66% | 7.59% |
| VGGT + TAPIP3D continuous | 2.04% | 0.76% | 21.70% | 13.09% |
| CoTracker3 online | 5.71% | 1.37% | 32.65% | 25.74% |
| BootsTAPIR | 4.90% | 1.11% | 34.99% | 22.38% |
| AllTracker | 13.47% | 1.96% | 35.55% | 27.22% |

擦桌各方法 δ 較低，不能單憑本片將原因歸咎於 tracker 或 geometry。它只有 2 個材料點，49 筆可见位置、13 筆明確遮擋；32 筆 ambiguous 與 4 筆未標取樣不計分，需另作盲標材料身分複核。三片均為 dev，結果不是一般化排名或下游上限的因果證據。

## 初始化與公平性

原始影片 393 幀、30 fps。共同 queries 位於第 102 幀，所有 tracker 從該幀初始化至第 392 幀，不讀後續 GT、不補標註。輸出仍為 393 幀原始索引，前 102 幀無初始化預測，不計分。VGGT 用全片 RGB 估幾何，TAPIP3D query 以第 102 幀 depth/K/extrinsic lift；progressive 第一段為 [102,128)，之後沿用 geometry 分段邊界。這是同 RGB 完整系統比較，原生解析度及時間資訊存取差異仍記錄在 run.json。

## 執行與檢查

作業：CoTracker3 `5713520`、BootsTAPIR `5713521`、AllTracker `5713522`、VGGT＋兩種 TAPIP3D `5713523`。全部 COMPLETED / exit 0。12 個 pytest 通過，包含 query=102 幀號還原、query 前不算分、chunk 尾段及原有 metric parity／座標測試。

新增 10 支 overlay 全部完整解碼：原速各 393 幀／30 fps，GT 檢視各 50 幀／2 fps；詳見 `results/wipe_table_validation.json`。初始化位置誤差各點均低於 1 個工作影像像素，原始 reference SHA：`81f7b394d2c34b6b22c20b6a1cefd731bf936802efbfdb901c96458bbfd3da85`。

## 簡報

按使用者要求改為：1 pipeline／公平替換，2 data，3 同頁 δ＋AJ 公式、意義與三點圖例，4 results 與小字 decision rules，5 圖表分析。接著 5 個模型的 GT 慢速影片頁，每頁並列三片；最後 5 頁原速影片附錄。共 15 頁，內嵌 30 支 MP4。歷史 CoTracker3 offline 單片結果保留於網頁，不占此次三片比較簡報篇幅。

設計參考 `docs/World Models x Tracking Review.pdf` 與其 PPTX：白底、Arial 大標題、少量文字與青色重點。`C:/Users/danny/Downloads/Trackers_Audit.pdf` 尚未提供於 PACE，因此未宣稱已檢查該 Windows 草稿。原兩片簡報保留於 `results/presentation/`，原報告保存於 `results/comparison_20260905_2clips/`。
