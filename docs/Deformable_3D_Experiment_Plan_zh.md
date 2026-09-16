# Deformable tracking：不訓練的 3D 診斷與 TrackDeform3D 評估計畫

> Execution update (2026-09-16): The user approved this proposal. Its original planning text is preserved below; current English execution status, protocol adjustments and results are in [EXPERIMENT_LOG.md](EXPERIMENT_LOG.md) and [RESULTS.md](experiments/2026-09-16/RESULTS.md).

日期：2026-09-16。狀態：待使用者批准；本輪僅查核文件／原始碼，未安裝新模型、下載 benchmark 或提交實驗。

## 研究目標

1. 幾何介入：固定 RGB、queries、相機與追蹤設定，改善輸入 depth 是否改善 TAPIP3D 的 2D correspondence 與 3D 定位？
2. 方法評估：TrackDeform3D 能否提供更準確的材料點軌跡，而不只是更整齊、貼合表面的 keypoint graph？
3. 運行條件：速度、depth 品質、遮擋、mask 與 end-effector (EE) 輸入，如何改變各方法的可用性？

這輪不訓練 tracker 或 μ₀，不主張已證明 forecasting 的 supervision bottleneck。所有 checkpoint 固定。

## 已查核的起點

- 現有 `Six_Clip_Comparison_Results_zh.md` 有三段 deformable、三段 rigid 的人工 reference v0 與 42 組已評分結果；不是 20 段已完成標註。
- 本地已跑的是 CoTracker3 online、AllTracker 等；CoWTracker 出現在候選計畫，尚未找到已完成結果。兩者不能混稱。首輪以已有 runner 為準；若使用者提供外部 CoWTracker 結果再納入。
- TAPIP3D 已有 LSFOdyssey loader，讀 RGB、depth、intrinsics、extrinsics、tracks、validity、visibility；但 estimated/reference 設定的 filter 不同，不能直接用兩份原設定當控制實驗。
- TrackDeform3D 官方 core repo 提供四類 sample chunks、mask／RGB-D／calibration／EE pose 格式，核心無需 object-specific training。
- TrackDeform3D 原論文假設物體沒有遮擋；自遮擋摺疊應列為超出原假設的壓力測試。
- 論文主要數值是 edge-length error 與 point-cloud agreement，並非獨立材料點 3D EPE。sample 格式尚未確認有獨立 material-point GT。
- `fabric_tracking.py` 用同一輸入 depth/mask 生成評估 point cloud；raw tracks 計分、smoothed tracks 製作影片，並逐 clip 重新初始化。重現時需記錄這些差異。

## 執行順序與交付門檻

### E0：資料和 evaluator 校正

批准後先取得 TrackDeform3D 官方 fabric、T-shirt sample，另取一段 rope 作工程校正；下載 LSFOdyssey test split，不取 training set。

建立 manifest：來源／版本、sequence ID、原始 FPS／timestamps、解析度、深度單位、相機座標、query ID、visibility／validity、mask／EE provenance。鎖定片段清單，不按模型好壞篩片。

新增 3D scorer，驗證 backprojection→projection、camera↔world round trip、GT 對自身近零誤差、m/mm、resize intrinsics、query frame 排除、invalid／missing 處理。保留來源片段／場景分組，避免同來源的短片當獨立樣本。

TrackDeform3D 在獨立 Python 3.11 環境安裝，固定 commit，不改既有 `.venv`。用 Slurm 執行 CPU／GPU 工作。

### E1：TrackDeform3D 原始設定與公平對照

先跑 fabric、T-shirt 各一個官方 chunk 中固定的 10 秒片段，以及 rope 校正片段。結果只稱 sample reproduction，不冒稱重現整篇論文。

第一組：官方預設、原始 resolution／depth／mask／EE，保留原生 keypoint graph。記錄自動初始化失敗、重啟、keypoint ID 是否延續，分開 raw／smoothed 輸出。

第二組：將第一幀 graph nodes 投影作為所有 baseline 的共同 queries，以同一 RGB-D 和 calibration 比較：

| 方法 | 輸入與用途 |
|---|---|
| TrackDeform3D official | 作者設定與 EE 支援的系統效果 |
| TrackDeform3D observation-only | 去除整個追蹤路徑的 EE 使用，包含初始化、matching、replacement，量額外訊息收益 |
| TAPIP3D | 相同感測 depth／calibration |
| AllTracker + depth lifting | 相同感測 depth／calibration |
| CoTracker3 + depth lifting | 沿用既有 runner 作第二個 2D baseline |

共同 graph 初始化使本組測 tracking；自動初始化效果另外報。TrackDeform3D 額外使用 masks／topology，故這是明示輸入條件的 pipeline 比較，不能宣稱相同資訊下的純 architecture 排名。EE-only 替換所固定的節點與自由 interior nodes 分開計分。

沿用原 code 的 Chamfer／edge 指標，但先查核公式、sampling 與 aggregation，避免混用論文表格、文字和 release 的不同定義。無獨立 reference 的 sample 只報幾何一致性，不報 material-point accuracy。輸出 raw／smoothed 2D overlays 和可旋轉的 3D viewer。

### E2：用現成 3D GT 分離 depth 與 correspondence

LSFOdyssey 先預選 20 個片段作診斷 pilot；按來源場景分組。確認 loader 實際 inventory 後再固定清單。pilot 用於查錯／設定，剩餘 test clips 在凍結設定後作確認；已看過的 pilot 不冒充獨立 held-out 結果。LSFOdyssey 支援一般 3D 機制診斷，不視為 cloth benchmark。

固定 dataset intrinsics/extrinsics，用現有 VGGT frontend 產生 estimated depth；只替換 depth，不混入估計 camera。採共同 query、resolution、validity、frame mapping 和 preprocessing。

| Tracking | Estimated depth | Dataset reference depth |
|---|---|---|
| TAPIP3D | A | C |
| AllTracker → lifting | B | D |

AllTracker 只跑一次；B/D 共用同一份 2D tracks。CoTracker3 留到主效果確認後作 robustness 對照，避免首輪膨脹。

query 的 2D pixel 與時刻固定，3D query depth 從各組的輸入 depth 取得，禁止 loader 默默把 GT query depth 洩漏到 estimated-depth 組。若要分離 query-depth 影響，再加共同 reference query-depth 的明示診斷組。

VGGT 尺度處理：若需要對齊公制，以第一幀有效 reference pixels 擬合單一正尺度，凍結套用整段，明標 reference-calibrated diagnostic；不逐幀或對 predicted trajectories 做 GT alignment。另報尺度誤差。參考 depth 本身須查 invalid／outlier 與 track-depth 一致性。

加一個便宜的 evaluator-only 組：GT 2D tracks + estimated depth lifting（可見點）。它用於檢查完美 2D 對應下仍殘留多少幾何誤差，不作可部署 baseline，也不假設誤差可線性相加。

主要量測：

- 2D：EPE、沿用既有 δ_avg／AJ（有 visibility 輸出者）、missing rate。
- 3D：dataset 單位的 EPE median／mean／P90、PCK 曲線、有效輸出比例；僅確認公制單位後才用 mm。
- 主比較使用相同 GT-visible & valid 點；模型預測 invisible 不能逃避位置計分。缺失在 PCK 算失敗，conditional EPE 必須附 coverage。
- occluded／reappearance 分表。2D lifting 在遮擋時沒有可靠的 hidden-point depth，不能拿前景表面深度冒充隱藏點位置。
- 按 sequence 等權聚合，配對比較，再按來源場景 bootstrap；同來源的多 camera／clip 不視為額外獨立樣本。

解讀：A→C 的 2D 提升支持 depth 影響追蹤對應；只有 3D 提升支持主要改善定位。C 仍低於 D 說明 depth 不能完全解釋差距，但剩餘差距仍可能包含架構／訓練分布／推論設定。

E2 不強行加入 TrackDeform3D：一般場景的 sparse queries 不滿足其 cloth／rope graph 與 segmentation 前提。

### E3：TrackDeform3D 的獨立材料點驗證（資料可用性 gate）

首選調查 DOT 已公開的 paper／rope sequences：官方說明有 UV-derived 2D/3D correspondences，tracker 僅用無 UV 的正常外觀影像。cloth 頁面仍標待公開，不預設它已可下載。

批准後先檢查檔案清單和一個最小樣本，確認連續 RGB、calibration、depth／可合法重建的 surface、穩定 point IDs、時間同步和可見性。paper 對 rectangular-fabric tracker 的應用應標成材料 domain transfer。

只有 reference 3D、沒有 native depth 時，不能冒稱 RGB-D sensor benchmark：若從 reference mesh rasterize depth，明示為 oracle-geometry 診斷，所有方法用同一 depth；其 independence 是相對 tracker predictions，而非独立感測器。

若 DOT 不能滿足輸入條件，檢查 VR-Folding 最小 example；公開 schema 有 cloth mesh vertices／NOCS／grip IDs，但 RGB-D／camera／跨幀 vertex identity 和可選擇下載方式仍需確認。若只能由 mesh 重新 render，明示為重建 benchmark，不稱原始 benchmark。首輪不下載 501 GB 全集。

材料 ID 比較：只在初始化時做一次 graph node 到 reference surface 的 material-coordinate 綁定（mesh 可用 triangle+barycentric coordinates）；以固定 ID 傳遞 GT，禁止每幀 nearest-neighbor 重配。DOT 的 sparse GT 如果不能對應完整 graph，就只評確切可對應的 subset，報 coverage；不能把附近 landmark 的 GT 貼給 graph nodes。

若上述都不能給出可靠配對，E3 如實列資料缺口。E1/E2 繼續完成，但不宣稱已證明 TrackDeform3D cloth 材料點 accuracy 更好。既有六片保持原人工 queries，不把新 graph nodes 硬配現有 GT；僅對確切對應點評估或另外取得使用者同意後新增標註。

## Frequency：同時測算得多快、吃多少幀才準

1. 原生幀率的完整 sequence 跑計時，固定 CPU threads、hardware、resolution、query count。記錄初始化成本、tracking-only throughput、p50/p95 update latency、peak RAM／VRAM。GPU 同步後計時，warm-up 後重複三次。
2. 另報 RGB→tracks 的端到端成本（包含所需 depth／mask 前處理），已提供 sensor depth／mask 的 core timing 明示 cache 邊界；rendering 和檔案輸出另列，不混入 core FPS。
3. 同一 30 FPS sample 真正降採樣成 15、10、5 FPS，時間跨度與 query 相同，EE／masks 同步取樣。先跑 TrackDeform3D、TAPIP3D、AllTracker；只在共同 timestamps 比較各頻率的 accuracy，另報所有被處理幀結果，不用插值補高分。
4. 帶未來 context 的 offline 模型只報吞吐，不稱即時延遲；chunk 模型記 buffer/lookahead。對稱 smoothing 屬 offline，主結果採 raw tracks。
5. 原生 keypoint 數的部署表和同點數的控制表分開；T-shirt 與 fabric 的速度不能直接歸因於材質，因 topology／點數也不同。

## 有訊號後才執行的小型消融

- E2：reference depth 加 controlled bias、holes、邊界混層，固定 camera，做劑量反應；強度從 dev 上的實測 depth residual 設定。
- E1/E3：EE on/off、edge constraint on/off、raw/smoothed、reference mask/固定品質的估計 mask。先以少量代表片測，不跑所有變因笛卡兒積。
- 若有獨立 3D reference，按 deformation、occlusion、邊界／interior 分組；分類不得從方法失敗結果倒推。
- 必須保留初始化失敗與重啟數，不能只挑成功片段；長片主比較不偷偷每 10 秒重置。

## 由結果決定方法方向

| 觀察 | 值得接著嘗試 |
|---|---|
| reference depth 明顯救回 TAPIP3D | 深度可靠度、邊界／多層幾何，而非先換 world model |
| 可靠 depth 下 2D tracker lifting 仍更準 | 以 appearance correspondence 約束 3D refinement |
| TrackDeform3D 幾何一致性佳但 material EPE 差 | 維持材料身分的 appearance term，避免沿表面滑動 |
| 去掉 EE／遇到遮擋就退化 | 偵測 anchor 可靠度、visibility-aware surface constraint |
| 低 FPS 明顯崩潰但原生 FPS 良好 | 長位移 correspondence／恢復機制，而非只做 smoothing |

上述是候選推論，不預先宣稱 novelty。簡單的 AllTracker+lifting 必須先當 baseline。

## 批准後的第一批範圍與交付

第一批：E0 + E1 三個官方樣本 + E2 二十段 pilot + E3 最小資料可用性檢查；frequency 先限 fabric、T-shirt。GPU 以現有 1×L40S 配置分批，CPU core tracker 分開排程；跑兩段後依實測秒／幀估剩餘成本，不預承諾未量過的工期。資料若需數十／數百 GB 才能取得一例，先列明瓶頸，不自動抓全集。

交付：版本與 run manifest、逐片 CSV/JSON、2D/3D accuracy 對照、speed–accuracy 曲線、GT+prediction overlays（無 GT 時明標 prediction-only）、3D viewer、失敗案例及因果解讀。先完成這批，再根據資料品質與 pilot 決定是否擴至完整 LSFOdyssey test 及額外真實 3D sequences。

## 查核來源

- TrackDeform3D paper：https://arxiv.org/html/2603.17068v2
- Core repo／sample 資料入口：https://github.com/roahmlab/trackDeform3D-core-tracking
- Released fabric runner：https://github.com/roahmlab/trackDeform3D-core-tracking/blob/main/fabric_tracking.py
- LSFOdyssey：https://huggingface.co/datasets/wwcreator/LSFOdyssey
- TAPIP3D loader：https://github.com/zbw001/TAPIP3D/blob/main/datasets/providers/lsfodyssey_provider.py
- DOT：https://fluorescentdot.github.io/
- VR-Folding schema：https://huggingface.co/datasets/robotflow/vr-folding
