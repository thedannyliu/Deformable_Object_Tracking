# μ₀ cloth tracking audit

**繁體中文版（對應最新版英文 37 頁）：**[PPTX，內含逐頁中文講者備註](results/phd_progress_20260917_zh_TW/Deformable_Tracking_PhD_Progress_zh_TW.pptx) · [PDF 預覽](results/phd_progress_20260917_zh_TW/Deformable_Tracking_PhD_Progress_zh_TW_Preview.pdf) · [中文講者備註](docs/experiments/2026-09-17-review/zh_TW/SPEAKER_NOTES_zh_TW.md) · [重建與驗證紀錄](docs/experiments/2026-09-17-review/zh_TW/README.md)。保留第 3 頁 tracker 概覽、白底、L40S 重測與 SpatialTracker 更正。

**English PhD progress deck — updated L40S evidence:** [PowerPoint](results/phd_progress_20260917_english/Deformable_Tracking_PhD_Progress_EN.pptx) · [PDF layout preview](results/phd_progress_20260917_english/Deformable_Tracking_PhD_Progress_EN_Preview.pdf) · [Six-tracker table](results/phd_progress_20260917_english/Six_Tracker_Evidence_Table_EN.pdf) · [Browser preview](results/phd_progress_20260917_english/index.html) · [L40S results](docs/experiments/2026-09-17-l40s/RESULTS.md). Executive summary first; explicit 2D/3D tracker labels; 72 valid same-device runs, including corrected SpatialTracker inference. No training.

**SpatialTrackerV2 validity correction:** the original FP32 path silently skipped attention. Its prior local scores are invalid; [correction and replay record](docs/experiments/2026-09-17-l40s/SPATIAL_CORRECTION.md). Other methods are unaffected.

**PhD progress review — 2026-09-17:** [Traditional Chinese slides (28 core + 8 backup)](results/phd_progress_20260917/Deformable_Tracking_PhD_Progress_zh_TW.pptx) · [PDF layout preview](results/phd_progress_20260917/Deformable_Tracking_PhD_Progress_zh_TW_Preview.pdf) · [Browser preview](results/phd_progress_20260917/index.html) · [English results](docs/experiments/2026-09-17-review/RESULTS.md) · [Reproduction](docs/experiments/2026-09-17-review/RUNBOOK.md). Adds 32 inference runs, a six-method evidence table, depth-lifting and structural-prior interventions, material-identity diagnostics, and explicit limits on world-model claims. No training.

**前兩輪實驗的繁體中文總結：**[依前後實驗接續說明目的、結果與結論](docs/Experiment_Summary_zh_TW.md)（2026-09-17）。

**Phase 2 complete — P0–P3, no training:** [Findings](docs/experiments/2026-09-16-phase2/FINDINGS.md) · [Full results](docs/experiments/2026-09-16-phase2/RESULTS.md) · [English execution log](docs/experiments/2026-09-16-phase2/EXECUTION_LOG.md) · [Reproduction](docs/experiments/2026-09-16-phase2/RUNBOOK.md) · [30 comparison videos and 3D viewers](results/3d_audit_phase2/index.html). Covers depth/query initialization, common material-point comparisons, corner/contour ablations, and frame strides. Includes negative results and explicit coverage controls.

**2026-09-16 inference-only 3D audit — first batch complete:** [Findings and next decisions](docs/experiments/2026-09-16/FINDINGS.md) · [English results](docs/experiments/2026-09-16/RESULTS.md) · [Execution log](docs/EXPERIMENT_LOG.md) · [Reproduction commands](docs/experiments/2026-09-16/RUNBOOK.md) · [Interactive 3D views and videos](results/3d_audit/index.html). Includes the existing six clips, official TrackDeform3D samples, all 20 selected LSFOdyssey clips, eight sensor comparison settings, and one DOT material-reference diagnostic. Exact output counts are in `completion.json`; no training was performed.

**GDrive sharing:** [23-slide lightweight PPT, static video posters (~6 MB)](results/presentation_v3/sharing/Trackers_Audit_EN_6clips_Posters.pptx) · [7-slide core PPT (~0.83 MB)](results/presentation_v3/sharing/Trackers_Audit_EN_6clips_Core.pptx) · [90 named videos, organized by object group and clip](results/video_upload/Tracking_Audit_Videos.zip). Extract the ZIP and upload the entire video folder separately.

**Latest English presentation (6 clips):** [PowerPoint with 48 embedded videos](results/presentation_v3/Trackers_Audit_EN_6clips.pptx) · [Static PDF preview](results/presentation_v3/Trackers_Audit_EN_6clips_Preview.pdf) · [All six clips, results and overlays](results/audit_6clips.html). 7 core slides + 16 video slides; desktop PowerPoint for playback. [Previous three-clip deck](results/presentation_v2/Trackers_Audit_EN_3clips.pptx) and [two-clip deck](results/presentation/Mu0_Tracking_Audit_EN.pptx) are preserved.

**2026-09-07:** All three new rigid clips have been evaluated with the original five settings. All six clips also have DINO support and matched-budget uniform support runs, totaling 42 scored results plus 6 automatic-only extractions. [DINO audit](results/dino_audit.html) · [Protocol, results and limitations](docs/Six_Clip_Comparison_Results_zh.md). DINO extraction is a documented paper-inspired adaptation; official TraceExtract remains unreleased. Only unchanged human probes receive GT scores.

**所有已評分結果的 GT＋模型預測影片：[results/index.html](results/index.html)。** 每個有人工 reference 的模型結果都輸出全幀來源 MP4 速率 overlay 與僅標註影格的慢速 overlay；不能只有 prediction-only 影片。

[更多模型選擇與公平比較協定](docs/Tracking_Model_Comparison_zh.md)

**六部影片共同分數：[比較表](results/common_metrics.html) · [metrics 公式與公平性協定](docs/Common_Tracking_Metrics_zh.md) · [本輪作業與結果](docs/Six_Clip_Comparison_Results_zh.md)。**

ALOHA、YouTube cloth 與 YouTube wipe table 已完成 **VGGT + TAPIP3D progressive／continuous、CoTracker3 online、BootsTAPIR、AllTracker**，全部有 GT overlay。擦桌 queries 位於第 102 幀；已支援共同非零 query 初始化與原始影格對應。其餘 YouTube 影片可繼續獨立標註：

- [YouTube 四部影片標註入口／各片離線 ZIP](annotations/youtube/index.html)
- [YouTube 操作與匯出說明](annotations/youtube/QUICKSTART_zh.md)
- [VGGT + TAPIP3D／連續追蹤對照／CoTracker3 比較入口](results/vggt_tapip3d_comparison.html)
- [VGGT + TAPIP3D 人工 reference 對照（作業 5704299）](results/aloha_high_ep000_5to10_vggt_tapip3d_5704299/review.html)
- [VGGT + TAPIP3D 設定、實作差異與重跑說明](docs/VGGT_TAPIP3D_Run_zh.md)
- [ALOHA 人工標註與模型對照](results/aloha_high_ep000_5to10_cotracker3_5704198/review.html)
- [ALOHA 初步結果與限制](docs/ALOHA_reference_v0_results_zh.md)

先前選定的 **Unitree cam_right_high** 與 **ALOHA cam_high** 短片介面仍可使用：

- [直接開啟兩段短片標註介面](annotations/reference_pilot/index.html)
- [下載離線瀏覽器標註包](annotations/reference_pilot_browser.zip)
- [第一次操作說明](annotations/reference_pilot/QUICKSTART_zh.md)

每段先選可辨識的材料點，鎖定 query 後獨立標註。ALOHA 已有單人 reference v0；既有 DROID 頁面是前一輪工程示範。

實際環境、資料選擇、已完成結果與下一步：[PACE-ICE 執行方案](docs/PACE_ICE_Execution_Plan_zh.md)。

- [新 robot data 檢視頁](results/data_review.html)
- [Unitree 雙臂摺毛巾總覽](results/unitree_storyboard.jpg)
- [DROID 擦拭／摺布／搬移總覽](results/droid_storyboard.jpg)
- [獨立人工標註頁](annotations/droid_fold_blind.html)
- [CoTracker3 真實摺布推論](results/cotracker3_droid_fold/overlay.mp4)
- [RoboTAP 評分校正](results/robotap_pilot/summary.json)

上述三片布料與三片 rigid controls 已有人工 reference v0，其餘資料仍待標註。不能將 prediction、depth estimate 或影片平滑度當 GT。原有計畫與文獻保留於 docs/。

在 PACE GPU allocation 內執行：

```bash
.venv/bin/python -m pytest -q tests
sbatch scripts/run_pilot.sbatch
```

環境重建：

```bash
uv venv .venv --python 3.10
uv pip install --python .venv/bin/python torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cu124
uv pip install --python .venv/bin/python -r requirements-lock.txt --extra-index-url https://download.pytorch.org/whl/cu124 --index-strategy unsafe-best-match
```

所有 source repo commit、checkpoint/data SHA 與完整實驗限制見 results/ 和執行方案。下載資料各自保留原授權與來源；external/ 內容使用其原授權。
