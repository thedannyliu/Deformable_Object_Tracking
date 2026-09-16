# Deformable tracking：模型選擇與公平比較協定

2026-09-05。研究目標是 μ₀ TraceExtract 的材料點監督品質；對照模型提供替代追蹤方案，不能取代 μ₀ 主線。

**執行更新：CoTracker3 online、BootsTAPIR、AllTracker × ALOHA／YouTube cloth 的六個工作已全部完成。** [實際結果與作業](Two_Clip_Comparison_Results_zh.md)、[共同 metrics 公式](Common_Tracking_Metrics_zh.md)、[共同分數表](../results/common_metrics.html)。

## 建議模型順序

| 優先級 | 模型 | 主要用途 | 本機狀態 |
|---|---|---|---|
| 主線 | VGGT + TAPIP3D，progressive／continuous 分列 | μ₀-style 幾何、3D 追蹤及跨段接續 | ALOHA 與 YouTube cloth 均已完成 |
| 第一輪 | CoTracker3 scaled | 已有可重現的 RGB-only sparse point baseline；長片用官方 online/sliding-window checkpoint，offline 另列 | online 兩片完成；offline 僅 ALOHA |
| 第一輪 | BootsTAPIR | TAPIR 家族對照；以實際影片自監督強化的 checkpoint | 兩片均已完成 |
| 第一輪 | TAPNext++ | 長時間材料身分保持、遮擋後重現診斷 | 尚未安裝／推論 |
| 第一輪 | AllTracker | dense correspondence 路線；固定稀疏 query 可由 dense output 取樣，高解析度另作設定 | 兩片均已完成 |
| 第二輪 | SpatialTrackerV2 | 另一套聯合估計 geometry／camera／3D tracking 的完整系統 | 尚未安裝／推論 |

CoTracker3 官方提供 offline 與 online 變體。[官方程式](https://github.com/facebookresearch/co-tracker)

BootsTAPIR 與 TAPIR 架構相近，BootsTAP 加入大量未標註實際影片訓練，因此第一輪可先選 BootsTAPIR，無須兩者全跑。TAPNext++ 官方提供長序列與遮擋後重現的 checkpoint／PyTorch demo；這是選入的理由，不代表已證明在布料上更好。[TAP 官方程式與 checkpoints](https://github.com/google-deepmind/tapnet)

AllTracker 輸出 query frame 到其他影格的 dense correspondence、visibility/confidence，具有高解析度設定；其 dense outputs 應對同一組原始 query 座標取樣，不能挑最近且追得好的 pixel。[官方程式](https://github.com/aharley/alltracker)、[官方方法介紹](https://alltracker.github.io/)

SpatialTrackerV2 聯合估計深度、相機運動與 3D tracking，適合整套系統對照。除非確認官方介面能注入固定幾何，不能宣稱它與 TAPIP3D 使用相同 VGGT geometry。[官方方法介紹](https://spatialtracker.github.io/)

TAPNext++ 與 SpatialTrackerV2 仍為後續建議，不在本次三個新增模型內。

## 三種比較回答不同問題

### A. 固定人工 queries：現在即可做

所有方法讀相同影片與精確相同的 `(frame_id,x,y,point_id)`，對同一份盲標 reference 評分。ALOHA 為 250 幀、4 點；YouTube cloth 為 761 幀、6 點。每片方法間比較配對，不能把兩種素材差異當模型差異。

RGB → CoTracker3／BootsTAPIR／TAPNext++／AllTracker → 2D tracks；RGB → VGGT + TAPIP3D → 世界座標 → 各觀測相機的 2D 投影。此表回答「從同一 RGB 和 queries 出發，哪個實際系統更能符合材料點 reference」。

**VGGT 深度由同一 RGB 算出，不等於額外取得感測器 GT。整套 pipeline 比較可以同原始輸入公平進行，但必須計入 VGGT 的時間／記憶體／未來影格使用。** 這種結果不是固定訓練資料、固定架構、固定內部表示的因果比較。

### B. 固定 DINOv2 queries：接回 μ₀ 選點

先固定 DINOv2 entity clustering／選點程式、seed、模型與 query budget，產生一份 query manifest，所有追蹤方法共用。每個點的確切材料身分另作人工 reference；不能套用附近原人工角點的 GT。

同時報選到布料／背景的比例、可辨識率、每個實體的 coverage、被 filter 丟掉的比例。對無法辨識的點標 ambiguous，另報占比；不能只評選得好且追得成功的 subset。A 與 B 各自成表，避免把選點和 tracker 差異混在一起。

若進一步評估各自不同的 selection 系統，需另外固定物體表面 reference／coverage 定義，不能把不同難度點的平均 PCK 直接排名。

### C. 幾何／tracker 原因隔離

先用同一 VGGT cache 比較 TAPIP3D progressive vs continuous；兩者均保持官方 tracker 內部滑動窗，差異是外部重新初始化。這個對照不會消除 VGGT 的分段幾何誤差。

可再將同一組 2D tracker trajectories 用相同 VGGT depth/cameras lift 到 3D，與 TAPIP3D 同一幾何下的输出對照，但這是在比較「2D tracking + lifting」和「3D tracking」，不是已知 3D 真值。單目深度造成的共同誤差不會因此被消除。

若目標是公制 3D accuracy，另需 calibrated RGB-D、多視角或 simulation material-point GT。遮擋點不能以當幀可見表面 depth 去 lift 為原材料點的 GT。

## 實際固定的比較條件

1. **相同資料與 GT**：原影片版本、影格、query、reference hash 固定；不能挑不同影片、截短某方法的難段或修改 GT 配合模型。長片跑不了就報 OOM／失敗，或把所有方法另設相同短片協定。
2. **空間設定**：共用工作影像與同一座標定義。記錄每個模型的實際 internal resolution、resize／pad 和回投矩陣。先跑官方建議配置，比較可部署系統；要研究解析度，再作所有方法支援下的共同解析度 ablation。不能把「輸入同檔案」宣稱成模型內部解析度完全一致。
3. **時間資訊**：TraceExtract 是事後抽取，可以用完整影片；主表是 offline extraction，清楚列出模型使用的 look-ahead、window、外部 chunks。官方 online 方法也可在此任務參與，但其因果限制須標明。若另做即時 causal 表，VGGT 的全影片 global pass 不符合，不能直接沿用。
4. **Queries 與 support**：評分 queries 完全一樣。保留官方合理 support-grid／dense computation 設定並記錄數量及成本；不能為湊成一樣 support 數破壞某模型原設計。AllTracker dense flow 用官方座標慣例轉為 absolute tracks，再在固定浮點 query 做取樣；不能以事後最近點匹配提升分數。
5. **初始化與重現**：只在固定 query 影格提供人工座標。遮擋後／chunk 邊界不得讀 GT 重新初始化。後续新增 query 的協定另列，不混入同一條 material ID 的長期追蹤分數。
6. **Checkpoint／threshold**：各模型固定官方 checkpoint、commit、precision、seed。不同 visibility／confidence 輸出定義不同，主結果用各官方 decision rule；不能強迫每個模型都用數值 0.9。若校正 threshold，只用独立 dev set，凍結後評估。記錄訓練資料與 checkpoint 差異，結果不能單獨歸因於架構。
7. **成本**：報 end-to-end GPU 時間、峰值顯存與總處理時間；VGGT cost 計入主 pipeline，另列 cache 後 tracker-only 成本。計時區分首次載入／warm-up 與穩態 inference。報每片進度與失敗，不能只報成功子集。

## 分數與輸出

- δ avg、PCK 曲線：所有人工可見且有位置的 reference 都在分母，即使模型判不可見／缺失。
- AJ、可見召回率、false-visible、missing rate，搭配 P90 位置誤差；不能用高 occlusion accuracy 掩蓋「全部不可見」。
- 分層報告：一般可見、遮擋前、重現後、chunk 邊界附近。Recovery 定义预先固定，例如重現後首次在 8px@256 内且連續三個人工取樣符合；稀疏標註下只報取樣級 recovery，不能假裝有逐幀精度。
- 先出每個影片／每個點結果，擴充資料後以影片／場景為統計單位做配對比較；同影片幀與同衣物六個點不是獨立樣本。現有少量 dev 影片不能做一般 cloth 性能結論。
- 每個已評分 run 必須有 `reference_overlay.mp4`（全幀、原 FPS）與 `reference_labeled_overlay.mp4`（只有實際 GT 取樣、2 fps 檢視），附原始 predictions、visibility scores、metrics、metadata。GT 不插值；遮擋／ambiguous 明確顯示。

目前 overlays 集中於 `results/index.html`。判定某替代 tracker 更準後，仍需等資料／coverage／訓練 compute 的 supervision intervention 才能驗證 μ₀ 下游是否受 tracking 品質限制。
