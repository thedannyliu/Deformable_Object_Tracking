# Three exploratory rigid controls (2026-09-06)

入口：`annotations/rigid_reference/index.html`；離線包：`annotations/rigid_reference/rigid_3clips_browser.zip`。目前未人工標註、未執行模型。

| Clip ID | DROID episode | External camera | Source frame interval [start,end) | Prepared frames | Labels for 3 points, query 0 |
|---|---|---|---|---:|---:|
| rigid_yellow_block | RAIL+d027f2ae+2023-06-22-14h-56m-38s | 20521388 | [40,140) | 100 | 99 |
| rigid_patterned_tray | PennPAL+c5f808b7+2023-06-16-16h-13m-31s | 25455306 | [65,197) | 132 | 132 |
| rigid_rubiks_cube | AUTOLab+84bd5053+2023-10-13-20h-18m-36s | 24400334 | [0,100) | 100 | 99 |

## 選片理由與限制

三種視覺條件：無紋理長方體實體角点、有格紋的近似剛性托盒、具有色塊與視角改變的方塊。均有真實機器人操作、抓取／搬移與局部遮擋。這是為了快速建立探索性 rigid controls；沒有看 tracker 輸出後挑片，也沒有預先產生 queries 或 GT。托盒只標盒身，魔術方塊只標固定色塊材料點；若人工觀察到側板彎折或魔方層旋轉，應記錄並重新評估是否可納入整體剛體組。

從 `results/droid_rigid_candidates.json` 的語言候選，分兩批檢查共 12 個 episode，其中 4 個 raw MP4 不可取得。已下載 8 個 episode 的三路 mono RGB 用於人工視覺篩選。原始抓取紀錄見 `data/droid_rigid_candidates/manifest.json`、`manifest_round2.json` 及各 episode JSON；每個下載檔案記錄 URL、GCS generation、大小和 SHA256。

未選：RAIL 綠色圓柱（低紋理、輪廓不能確定材料身分）、ILIAD 杯子（外部視角物件小、可用固定點少）、GuptaLab 小積木（目標小）、RAIL 橘色積木（已有同場景長方體）、TRI 木盒蓋（其餘三片更適合這批快速點位標註）。未選不代表模型表現較好或較差。

## 時間與影像協定

所有新片以相同整張畫面 1280×720 → 960×540 轉換，不做空間裁切；時間僅裁掉無關開頭，所選區間全部 decoded frames 保留在 `data/rigid_prepared/<clip>/rgb.npy`。同一 RGB 陣列輸出 lossless WebP 作人工標註。每 3 幀取樣一次，加最後一幀；遮擋事件可人工逐幀補標。

MP4 封裝為 60fps；trajectory camera clock 約數十毫秒一幀，且所選三片 trajectory 長度各比 MP4 多一行，因此尚未驗證 capture timestamps 與 MP4 的逐幀對應。`frame_mapping.csv` 的 `source_time_sec` 明確只記 MP4 PTS，`fps` 保持原容器 60。介面和 `_preview_15fps.mp4` 是改播放速率方便觀察，並非真實採集時間重建；沒有改影格內容或插入影格。未將未驗證的 HDF5 行號當 GT 對齊。

準備腳本 `scripts/prepare_rigid_annotation.py`；固定 metadata/protocol hashes 在 `data/rigid_prepared/manifest.json`。標註開始後不要重建這批頁面或更改協定，除非另立新版 clip ID。

## 標完後接回模型

每部三個匯出檔放到 `annotations/completed/`：`<clip>_queries.json`、`<clip>_annotator_A.csv`、`<clip>_annotator_A_backup.json`。validator 與 Slurm wrapper 已支援新 clip IDs。人工標註完成後先跑 validator，再依現有設定提交：

```bash
.venv/bin/python scripts/validate_annotation_exports.py --clip rigid_yellow_block --annotator annotator_A
sbatch scripts/run_rgb_tracker.sbatch cotracker3_online rigid_yellow_block
sbatch scripts/run_rgb_tracker.sbatch bootstapir rigid_yellow_block
sbatch scripts/run_rgb_tracker.sbatch alltracker rigid_yellow_block
sbatch scripts/run_vggt_tapip3d.sbatch rigid_yellow_block annotator_A
```

VGGT job 依序跑 TAPIP3D progressive 和 continuous；所有 wrappers 包含同一 reference scorer 與 GT/prediction overlays。另兩片替換 clip ID 即可。本次未提交模型作業。

結果應分 rigid/deformable 列每片與 macro average，維持既有 δavg／AJ 定義及同片的完全相同 queries/GT/RGB。三個新片與既有布料片在機器人、人類、鏡頭、物體尺寸、紋理、遮擋比例及取樣密度上未配對；不能把任何差距全歸因於形變。可額外報告匹配物體像素尺寸、運動及遮擋條件的子集，並把僅固定取樣與含事件加標的分數分開，避免事件取樣影響比較。

官方來源：https://droid-dataset.github.io/droid/the-droid-dataset
