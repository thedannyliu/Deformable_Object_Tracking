# μ₀ deformable tracking：PACE-ICE 執行方案與第一輪結果

更新：2026-09-05。承接原 `Mu0_Experiment_Plan_zh.md`，依實際環境與下載結果縮小第一輪範圍。原計畫、文獻 PDF、20 段來源影片均保留。

## 2026-09-05 研究主線修正（優先於下文舊階段排序）

使用者明確要求驗證 μ₀ 的 TraceExtract：DINOv2 query selection + VGGT global/local geometry + TAPIP3D progressive tracking。已完成的 ALOHA CoTracker3 僅是外部 baseline 與評分流程校正，不能作為 μ₀ pipeline 失敗的證據。下一項模型工作優先接通 VGGT + TAPIP3D，不再把增加 CoTracker3／AllTracker 實驗當主線。

拆成兩個必要實驗：

1. **固定人工 queries 的受控診斷**：沿用既有人工 reference，讓 VGGT + TAPIP3D 追蹤同一批材料點，以便與 CoTracker3 比較。這個實驗刻意固定 query selection，不能冒稱完整 TraceExtract。
2. **DINOv2 queries 的流程驗證**：依論文 entity clustering、跨幀身分傳播、peak-frame 選點，再接 global/local VGGT 和跨 chunk TAPIP3D。凍結自動 query 集合，對其確切材料點補人工 reference；不能拿鄰近人工角點的 GT 代替。保留選到背景、無法辨识和追蹤被濾除的比例，避免只評容易的 surviving tracks。

既有 2D reference 可以評估 3D tracks 在各實際觀測相機中的投影。須保留原影格對應，使用 arc-length 重參數化前的 raw tracks；固定 reference-camera 的 μ₀ 訓練 traces 不能直接與各幀人工像素比較。2D 正確仍不能證明深度正確；公制 3D 評估另需獨立 depth／多視角 reference。

本次重新核對官方 TRAINING.md 仍標示 TraceExtract 待公開。依論文重建時須列明未公開參數與自定實作，標為 μ₀-style reconstruction，不能宣稱 exact reproduction。原始人工標註繼續保留。**後續進度：作業 5704299 已完成 ALOHA 全部 250 幀的 VGGT + TAPIP3D 固定人工 query 推論與評分**；DINOv2 選點仍待接入。參見 [執行設定與結果](VGGT_TAPIP3D_Run_zh.md)。下方未安裝 CUDA／TAPIP3D 等敘述為先前階段環境快照，目前已編譯並通過實際推論。

來源：[論文 §2、Appendix A.1–A.4](https://arxiv.org/html/2606.13769v1)、[官方訓練說明](https://github.com/Yoonkyo/mu0/blob/main/docs/release/TRAINING.md)。

## 1. 決策：更換主資料，先測 correspondence

主資料採 **DROID 原始布料操作 + Unitree G1 雙臂摺毛巾**。作者頁短片只用於工程除錯。這輪先不重訓 μ₀：先找出可重現的 material-point error，再比較 tracker，最後才決定要做 geometry、representation 或 supervision intervention。

三個問題分開回答：

1. **追蹤是否準確？** 固定影片／queries，對獨立人工 reference 評分。
2. **哪一階段造成問題？** correspondence、geometry、chunk propagation、query selection、filter／spline 分別介入。
3. **是否限制 μ₀？** 需要等資料、等 coverage、等 compute 的 supervision-quality 訓練介入。單一 tracker overlay、較高 rigidity penalty、frozen history sensitivity 都不是訓練因果證據。

### 官方程式的實際可用性

此次 checkout 的 μ₀ commit：`68dd89de03c1b2afca8ce998c7510231d2412bd8`。其 [TRAINING.md](https://github.com/Yoonkyo/mu0/blob/68dd89de03c1b2afca8ce998c7510231d2412bd8/docs/release/TRAINING.md) 第 13 行仍寫 **TraceExtract coming soon**。因此這次沒有完成 exact μ₀ TraceExtract reproduction。TAPIP3D + 自建 VGGT frontend 必須標成 μ₀-style approximation；CoTracker3 更不能直接稱為 μ₀ 的 teacher。

官方 TAPIP3D 的 monocular demo 使用 MegaSAM/MoGe frontend，與 μ₀ 的 VGGT global/local 設計不同。當前 shell 沒有 `nvcc`，TAPIP3D 的 pointops2 extension 尚未編譯；之後需載入匹配 CUDA toolkit，不能以 driver 顯示 CUDA 13.2 代替 compiler 檢查。[TAPIP3D 官方程式](https://github.com/zbw001/TAPIP3D)

## 2. 推薦資料與實際取得狀態

| 優先級／資料 | 對本研究的用途 | 已有標註／限制 | 本次 PACE 實際狀態 |
|---|---|---|---|
| **A：DROID raw cloth subset** | 抹布擦拭、抓取、摺疊、攤平；不同環境、視角、遮擋 | RGB、多相機、robot state/action 與 capture timestamps；沒有獨立 material tracks。raw stereo 可另外取，不把單目 depth 當 GT | 已下載 12 episodes × 3 cameras、metadata、trajectory.h5，共約 260 MB；1280×720 raw，主輸入保留全部 frames 並 resize 至 640×360 |
| **A：Unitree G1_Dex1_Fold_Towel** | 真實雙臂攤開、對摺、放置毛巾；長序列及不同顏色／圖案 | 官方 release 200 episodes、4 個 RGB streams、30fps、robot state/action。沒有 material-point GT，也未驗證相機 calibration | 已下載 episode 0/50/100/150，4 episodes × 4 cameras、parquet 與 metadata，約 245 MB；完整影片為 45.23／63.47／51.47／76.20 秒 |
| **B：Flat’n’Fold** | 最適合後續多視角 RGB-D geometry audit；887 robot demos，另有 1,212 human demos、44 garments | 已發布的 benchmark 是 grasp prediction／subtask decomposition，不是 dense material tracking GT | 官方 Glasgow deposit 指約 2TB，需 request data；未取得原始影片，未發送申請或聯絡作者 |
| **B：RoboTAP** | 有人工複核 point tracks + occlusion，立即校正 evaluator | 本次 shard 主要為 gear、plush、shoe 等；不是專門摺布資料，也不能把 plush 當 cloth | 透過 HTTP Range 只取 split0；壓縮傳輸約 1.84 GB，解壓 6.20 GB；53 clips，ZIP CRC 驗證通過 |
| **C：VR-Folding / GarmentTracking** | simulation mesh vertices／NOCS，可建立 material-coordinate reference，分離真實 motion 與 sensing 誤差 | 是 virtual manipulation，不能當真實 robot cloth 證据；camera projection／visibility 尚需驗證 | 檢查到公開檔案與 examples，未下載約 501GB 全集；不列已完成測試 |
| **C：RGBench** | 真實 cloth dynamics 的 geometry／shape 補充 | 已核對 release 主要是 segmented PCD、robot CSV、calibration、mesh；不能假設現有 release 就包含連續 RGB 或逐點 correspondence GT | 已查核目錄；未當成 RGB tracker 主資料下載 |

來源：[DROID 官方 raw schema](https://droid-dataset.github.io/droid/the-droid-dataset)、[Unitree 官方 dataset card](https://huggingface.co/datasets/unitreerobotics/G1_Dex1_Fold_Towel)、[Flat’n’Fold 官方存放頁](https://researchdata.gla.ac.uk/1881/)、[RoboTAP 官方資料格式](https://github.com/google-deepmind/tapnet/blob/main/tapnet/tapvid/README.md)、[VR-Folding 官方 release](https://huggingface.co/datasets/robotflow/vr-folding)、[RGBench release 說明](https://github.com/hwk0809/RGBench/blob/main/docs/DATASET.md)。上述容量中「本次下載」由本地 manifest 的實際檔案 bytes 計算；全集大小為來源頁資訊。

**名稱查核修正：**下載檢查 `lerobot/aloha_static_towel` 後，metadata 的任務為拿紙巾放到灑出的液體上，並非摺毛巾。已取得的 50 episodes／4 streams 約 590 MB 僅保留為薄片抓取對照，不列 cloth folding 主資料。[官方資料](https://huggingface.co/datasets/lerobot/aloha_static_towel)

### DROID 抽樣與資料多樣性

從官方 raw manifest 和 language annotations join 後，取得 **2,898 個 keyword-matched 候選**；這是待視覺審核的候選數，並不是 2,898 個人工確認 cloth episodes。固定依 episode ID 的 SHA-256 排序，每個 collector 最多兩個，從 wipe／fold-or-spread／pick-place 各選 4 個有 raw MP4 的 episodes；沒有依 tracker 表現選片。

12 episodes 涵蓋 6 個 labs、10 個 `(lab, scene_id)`。scene ID 不保證環境獨立；同 collector／近似背景應保守分組。紙巾／tissue 和真正紡織布料須在人工 screening 時分層，不能混成單一 cloth accuracy。Unitree 4 episodes 則是同類 setup，不能當成 4 個獨立場景。

**目前這 16 episodes 都是 exploratory/dev acquisition。** 已看過 storyboard，不能之後把它們追認為未看過的 confirmatory held-out。正式評估需另抽未看的 scene／garment groups，且把相同 episode 的所有相機放在同一 split。

### 時間與同步：實測，而非相信 dataset card

- DROID：36 支影片全數可解碼、PTS 遞增；每支 decoded frame count 都比 trajectory rows 少 1。MP4 nominal fps 是 54 或 60；capture timestamps 反映約 14Hz 的 robot 取樣，episode capture span 約 9.0–57.4 秒。
- 目前不自行認定少的是第一幀或最後一幀。**MP4 PTS 只作播放時間；先按 decoded frame index 評分 correspondence，不計物理速度、physical recovery seconds 或跨相機 triangulation。** 接下來以官方 export code、影像／robot motion 對齊釐清 offset。
- Unitree：16 支影片完整解碼，frame counts 全部與 parquet rows 相同；video PTS 與 parquet timestamp 最大差異約 `3.56e-6` 秒。這證明 released video/index 的時間一致性，不是感測器硬體同步或 metric camera calibration 的證明。

逐項證據：`results/data_inspection/droid_inventory.json`、`results/droid_time_audit.json`、`results/unitree_media_audit.json`。

## 3. PACE 可执行的分階段實驗

### 第一階段：E0 + E1a，獨立 reference 與 2D baseline

目前使用已分配的 Slurm job 5698220：coc-gpu／coc-ice，1×L40S 48GB、8 CPU、128GB host RAM。建立專案 `.venv`，沒有更改 base Python。PyTorch 2.6.0+cu124，CUDA 可用。日後用 `scripts/run_pilot.sbatch` 在相同 partition 申請 1 GPU、8 CPU、64GB RAM、30 分鐘即可重跑已完成的短 pilot。

1. 先對 DROID fold、wipe 各一段，以及 Unitree episode0 完成 query/annotation dev。每段先 6–8 個可辨識 object material points，另列 gripper/background controls。查詢點若位於 silhouette，要複核 pixel 是否真的在布上；固定 query 後各 tracker 共用。不可辨識的素色 interior 明標 ambiguous。
2. 雙人各自標註、先不看 predictions。主標註每 5 frames，加上 query、最後可見和 occlusion/reappearance 邊界；dense windows 逐幀標。兩位標註者分歧 >4px@256 的點複核／裁決。先測一段工時再估擴充成本。
3. 用 CoTracker3-offline、TAPIP3D projection、AllTracker 做固定輸入比較；先確保 baseline 和 scorer 已跑通，再裝 challenger。Full Unitree 1,358–2,287 frames 不直接照搬短片 offline 配置：先量測 128/256-frame dev windows 的顯存；長片用 online 或明確命名的 chunk protocol，保留 boundaries。online/offline 分表，不將截短片結果冒稱 full episode。
4. 主指標保留 video-averaged object δ_avg；同時報 AJ、P90 EPE、pred-visible recall、false-visible、missing rate。query frame 不計分；ambiguous、未確認插值不當 GT；pred invisible 不能逃避 GT-visible PCK 分母。
5. 固定 dev 設定後，再抽新的 cloth／rigid 場景評估。先在同一影片比較 tracker A/B，再談材料差異。scene-cluster bootstrap，保留每片結果；不同 camera 不是額外獨立樣本。正式 rigid controls 尚未補齊，不把目前 12 DROID 當成 matched cloth-vs-rigid 設計。

**可執行的初步資源安排：**短片 inference 先 1×L40S；CPU decode 和 annotation 準備 8 cores。首輪設定每批最多 30 分鐘，依 peak memory 再調 window。沒有預先提交大型 training job，沒有下載多 TB corpus。48GB 不代表每個 tracker 都能吃同樣長度；各 model 實測後記錄。

### 第二階段：E1b／E2，接回 μ₀ teacher

- 先完成 TAPIP3D dependencies 和 known-geometry demo 的 smoke test；之後 cache VGGT depth/camera，以固定 query 做 projection audit，清楚標 μ₀-style approximation。
- CoTracker3/AllTracker 的 2D tracks 與 TAPIP3D projected tracks 比較：前者 RGB-only，後者額外使用 estimated geometry，不能聲稱為完全相同輸入模態的公平 architecture 比較。
- 要定位 geometry，用同一組 2D tracks 更換 geometry，或固定 geometry 比較 tracker；需標定、多視角 reference／可靠 RGB-D 才報公制 3D error。不能只靠另一個 monocular model 自我驗證。
- 若 errors 集中在 query 邊界，先比較經人工裁決的原 query 與明確的 inward-offset sensitivity；此項是 query robustness，不是事後替換主 query 來提高分數。

### 第三階段：E3／E4，再決定是否重訓

- Unitree 的長 episode 用於 chunk boundary 和遮擋重現；同一長片、相同 sampling 下比較 single-pass（若可容納）與 progressive chunks。不要用複製短片製造長序列。
- 正確 reference 和 auto traces 分別經官方 spline/normalization/valid masks，量 `E(a,g)`、`E(S(a),g)`、`E(S(g),g)`；沒有 reference 就不報 representation accuracy。
- 本次已下載 μ₀ checkpoint config／normalizer stats，checkout 官方 basis／rigidity code；**尚未執行 exact target-processing experiment**。
- 若可重現 systematic tracking bias，且替代方法改善 accuracy 同時 coverage 不下降，再做 equal-coverage／equal-compute label-quality intervention，多 seeds，獨立 reference 與 downstream task success 評估。這才支援「目前訓練 recipe 存在 supervision bottleneck」；不是所有 world models 的理論上限。

## 4. 已實際完成的驗證

### DROID 真實摺抹布推論

- Episode：`REAL+4f8ca688+2023-07-25-12h-59m-10s`，ext1，全部 **302 decoded frames**，640×360；CoTracker3 內部原生 resize 384×512。
- 6 個由 assistant 看 frame0 指定的 queries；尚未由人類裁決，不能當 reference。
- 官方 CoTracker3 scaled_offline checkpoint；FP32，seed0，原 visibility threshold0.9，6×6 support grid。
- CUDA-synchronized forward 約 **1.42 秒**，peak allocated GPU memory **18.32 GiB**。此數字不含模型載入、decode、影片編碼，不能當端到端吞吐率或其他模型資源保證。
- 完整 predictions、queries、checkpoint SHA、code commit、run metadata、MP4 overlay 已保存於 `results/cotracker3_droid_fold/`。
- 已看過 storyboard：有些 prediction 在布被提起後仍留在桌面，是值得複核的失敗候選。但起點靠近 cloth boundary；**尚不能排除 query 初始化誤差，沒有 cloth accuracy 結論**。

### 有獨立 reference 的 evaluator 校正

通過 perfect prediction、固定 offset、missing、false-visible、query exclusion、ambiguous exclusion、非方形 scaling，以及與官方 TAP-Vid `compute_tapvid_metrics` 隨機資料逐值比對；3 個測試函數全部通過。官方函數從原檔 AST 提取執行以避免安裝不相關 TensorFlow reader dependencies；沒有改寫官方函數內容。

此外真實執行兩段 RoboTAP，每段固定前 8 個 annotation IDs、各 query 獨立推論、first-visible protocol、完整 frames：

| Calibration clip | frames | δ_avg | AJ | finite EPE@256 |
|---|---:|---:|---:|---:|
| plush5-robot0_camera1_rgb_img | 251 | 90.51% | 84.54% | 1.025 |
| gear_v2_9-basket_front_right_rgb_img-0 | 296 | 99.61% | 99.24% | 見 metrics.json |

這是 **兩段／各 8 points 的 evaluator calibration**，不是 RoboTAP 全 benchmark score。選點包含未做 role 分類的官方 points；兩片不同場景和解析度，**不能用兩數差距推論 cloth/rigid 材料效應**。plush 是毛絨物，不是摺布。primary cloth 指標仍等待人工 reference。每片完整數字、reference/prediction overlay 在 `results/robotap_pilot/`。

## 5. 現在可打開的交付物

- `results/data_review.html`：16 個新 robot episodes 的素材入口、原始影片與 storyboard。
- `results/unitree_storyboard.jpg`：四種顏色的完整雙臂摺毛巾流程。
- `results/droid_storyboard.jpg`：12 episodes 的操作流程。
- `annotations/droid_fold_blind.html`：獨立、無 prediction 的逐幀標註頁。可直接在本地瀏覽器打開；輸入標註者 ID，點擊位置或標 occluded/out_of_frame/ambiguous，匯出 CSV。標註暫存於各自瀏覽器，務必另存 CSV。
- `results/cotracker3_droid_fold/overlay.mp4`：已完成的 CoTracker3 真實推論，畫面清楚標無 human GT。
- `results/robotap_pilot/summary.json`：已完成的 reference-based 校正結果。

標註者要先使用 blind page 再看 tracker overlay。另一位標註者在不同 browser profile／電腦獨立標，裁決前不交換結果。未操作瀏覽器的人機互動測試；已檢查生成 JavaScript 語法，CSV scorer 與座標約定見腳本。

## 6. 重跑命令

以下均在 project root 執行；GPU inference 用 Slurm allocation，勿在 login node 跑。

```bash
# 環境已建立；requirements-lock.txt 是本次完整版本快照
.venv/bin/python -m pytest -q tests

# 重跑已下載資料的準備與檢查
.venv/bin/python scripts/prepare_droid.py
.venv/bin/python scripts/inspect_data.py
.venv/bin/python scripts/audit_timestamps.py
.venv/bin/python scripts/inspect_unitree.py

# GPU pilot；目前 allocation 可直接執行
.venv/bin/python scripts/run_cotracker.py \
  --clip data/prepared/droid_REAL+4f8ca688+2023-07-25-12h-59m-10s \
  --queries configs/droid_fold_queries.json \
  --output results/cotracker3_droid_fold_repeat
.venv/bin/python scripts/run_robotap_pilot.py

# 或在 login node 送入已核實可用的 coc GPU partition
sbatch scripts/run_pilot.sbatch

# 人工 reference 到位後，評分單一 annotator 或裁決版本
.venv/bin/python scripts/score_reference.py \
  --reference annotations/adjudicated.csv \
  --run results/cotracker3_droid_fold \
  --output results/droid_fold_human_metrics.json
```

`adjudicated.csv` 尚不存在：上面最後一條是 reference 完成後的命令，不是已產生的結果。Queries 若經裁決修改，必須重跑模型並重新生成對應標註頁，不能混用舊 predictions。

下載 manifest：各 dataset 目錄下的 `download_manifest.json`，記錄 URL、HF commit/GCS object generation、bytes、SHA-256。`scripts/download_*.py` 為可重跑下載腳本；DROID 候選 manifest／language snapshot、Unitree pinned revision 存在 `results/`。原始影片不覆寫；所有 prepared arrays／overlays 是衍生資料。

**下一個最小必要步驟：完成第一段摺抹布的 query 複核與雙人 reference，外加 Unitree 毛巾的 query 選定。** 同時可在 GPU 配好 TAPIP3D frontend；在沒有獨立 reference 前，多跑 tracker 只能增加 predictions，不能回答哪個更準或 μ₀ 上限是否被 tracking 限制。
