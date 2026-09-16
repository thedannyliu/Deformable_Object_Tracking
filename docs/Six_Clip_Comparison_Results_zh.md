# Six-clip tracking audit (2026-09-07)

已完成三部新剛體影片與原五種設定；新增 DINO automatic extraction、DINO support 與相同 64 點數量的 uniform support 對照，兩項 support 都涵蓋三部舊布料與三部新剛體。共 42 組相同 GT 的已評分結果，另有 6 組 automatic-only 追蹤。舊布料五種設定直接沿用已驗證結果，沒有不必要的重跑。

## 交付

- `results/audit_6clips.html`：總入口。
- `results/presentation_v3/Trackers_Audit_EN_6clips.pptx`：英文簡報，7 頁核心內容＋16 頁影片，48 支 MP4 內嵌。
- `results/presentation_v3/Trackers_Audit_EN_6clips_Preview.pdf`：靜態版面預覽，非 Office 原生轉 PDF。
- `results/common_metrics.html/json/csv`：同 GT 的每片與分組數值。
- `results/dino_audit.html/json`：DINO 選點圖、自動追蹤影片、人工 probe 對照。
- `results/index.html`：全部 GT＋prediction 原 MP4 速率與標註影格 2fps overlay。

## 分組結果

| Method | Deformable δ | Deformable AJ | Rigid δ | Rigid AJ |
|---|---:|---:|---:|---:|
| VGGT + TAPIP3D progressive | 15.66% | 7.59% | 45.48% | 27.39% |
| VGGT + TAPIP3D continuous | 21.70% | 13.09% | 59.08% | 36.94% |
| CoTracker3 online | 32.65% | 25.74% | 64.44% | 46.40% |
| BootsTAPIR | 34.99% | 22.38% | 62.41% | 48.09% |
| AllTracker | 35.55% | 27.22% | 61.92% | 45.90% |
| DINO support + VGGT/TAPIP3D (paired probes) | 16.02% | 7.65% | 47.32% | 29.93% |
| Uniform support + VGGT/TAPIP3D (64-point control) | 15.49% | 7.21% | 44.63% | 28.42% |

每片先計分，再對組內三片等權平均；主指標 δ avg、次指標 AJ，定義沿用 `sparse-tapvid-first-v1`。GT 可見且有位置才納入位置分母；模型隱藏仍評位置，缺失算失敗。只評 query 後；ambiguous、未標不納入，GT 不插值。不同模型的原生可見判定、內部解析度與時間 context 保留並記錄。

## DINOv2 的比較邊界

**這不是官方 TraceExtract 的完整重現，也沒有執行 μ₀ world-model forecasting。** 官方 `TRAINING.md` 在 2026-09-07 仍標 TraceExtract coming soon。這次依 Appendix A.1/A.2 的描述建立明確參數的抽取實驗：

- DINOv2 ViT-B/14 官方權重，整張圖等比例 518 寬、14 倍數高；patch descriptors、12 群 spherical kmeans。
- 每 32 幀取起始／中間／末尾代表幀；以 cosine similarity 與 mask IoU 等權 Hungarian matching 傳遞 cluster ID。
- 每群至少 2 點，其餘依可見 patch 數分配，群內 farthest-point sampling，共 64 點；seed 0。
- **與論文的差異：** 為與人工初始化時間一致，全部 query 在同一個既定影格選取；沒有各 entity 的高可見時刻初始化、逐 chunk 新點補入、task-object/saliency mask。後續 cluster matching 只作診斷，不會回頭改初始點。沒有 captioning、arc-length 重參數化。論文未提供的模型大小、K、N、權重與 resizing 都是本 audit 固定的實作選擇。
- 自動點單獨接 VGGT＋TAPIP3D progressive；用同一 baseline geometry cache，不讀未來 GT。自動點沒有独立 GT，所以不報它們的 tracking accuracy，不以最近 GT 點轉移標籤。
- DINO support：另把原封不動的人工作為 probes 加到 64 自動點，共同追蹤，只抽回原人工點計分。
- Uniform support：人工 probes 加 8×8 均勻 cell-center queries，共同追蹤。點數、geometry、seed、支持網格與人工順序和 DINO support 一樣，用以控制額外點數／joint inference 的影響；仍不等於完整 DINO選點效果。
- 自動點 moving rule：固定 query 參考相機，預測可見時刻的最大兩兩距離，深度權重 0.1、閾值 40 working-image pixels。VGGT 深度尺度未校準，這只是保留率診斷，不能視為真實物體運動或準確率。
- Query proximity：人工 landmark 到最近 auto query 的 256-normalized 距離；只代表這些稀疏 landmark 鄰近程度，不代表全物體 coverage。

| Clip | DINO support Δ vs baseline (pp) | DINO support Δ vs uniform64 (pp) |
|---|---:|---:|
| aloha_high_ep000_5to10 | +0.51 | +0.51 |
| youtube_cloth | +0.19 | +1.09 |
| youtube_wipe_table | +0.41 | +0.00 |
| rigid_yellow_block | +0.92 | +3.49 |
| rigid_patterned_tray | +3.51 | +2.60 |
| rigid_rubiks_cube | +1.10 | +1.98 |

## 可以與不可以推論

這批剛體與布料上有明顯分數差異，可支持把材料點追蹤品質列為 supervision audit 的重點；但場景、物體像素尺寸、紋理、遮擋、動作與時間取樣未配對，不能把差距全歸因於形變。只有六片、單一標註者，不提供統計顯著性或一般化模型排名。2D 投影評估能找出可觀測追蹤錯誤，無法驗證深度、3D 幾何精度，也無法直接證明 μ₀ 的下游上限。

高價值下一步：盲審有爭議的 GT；匹配 rigid/cloth 的物體尺寸與遮擋條件；在不知道預測結果時抽樣標註 DINO 自動 query 的真正材料軌跡；把 raw/moving-filter 後的品質與保留率共同評估；以更乾淨的 supervision 做下游介入實驗。

## 驗證与重現

新剛體 GT 為 4＋4＋3 點、407 筆標註，沒有缺少既定取樣。queries 由使用者 backup 原樣還原；CSV 與 backup、來源影格、protocol/source hashes 一致。已評分模型只使用初始化 query，不用未來 GT 重置。

查驗輸出：`results/six_clip_validation.json`、`results/presentation_v3/presentation_validation.json`、`results/slurm_20260907_completed.txt`。測試限定本專案 `tests/`；12 個既有 metric/geometry/query/aggregation tests 及 3 個新 selection invariants 通過。一次未限定目錄的 pytest 收集進外部 MegaSAM 測試，因未安裝其 lietorch 而失敗，已停止；該外部模組不在本 audit 執行路徑。

來源：[μ₀ paper Appendix A](https://arxiv.org/html/2606.13769v1#A1)、[官方發布狀態](https://github.com/Yoonkyo/mu0/blob/main/docs/release/TRAINING.md)、[DINOv2](https://github.com/facebookresearch/dinov2)、[DROID](https://droid-dataset.github.io/droid/the-droid-dataset)。
