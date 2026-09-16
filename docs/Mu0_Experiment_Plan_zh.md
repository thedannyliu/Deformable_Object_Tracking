# μ₀ 布料追蹤：實驗計畫

版本 1.0｜文獻查核截至 2026-09-04｜供 PhD student / robot-learning lab 執行

**目標：驗證 deformable material points 是否被追錯，定位誤差在哪個 supervision 階段出現，並公平比較現成 trackers 的準確度。**

本計畫與投影片分開。投影片介紹核心論文；這份文件提供可執行的 data、annotation、metrics、ablation 與判讀流程。本輪不訓練模型，只做預訓練 tracker inference、人工 reference、target-processing audit，以及可選的 frozen μ₀ 評估。

**第一輪能得到：**布料 correspondence error 的量化證據、替代 tracker 是否更準、深度／chunk／filter／spline 的錯誤定位。

**第一輪無法直接得到：**「追蹤 supervision 決定 μ₀ 上限」的訓練因果證明。這需要後續固定資料與 compute 的 label-quality intervention；本文件明確區分兩者。

**已準備的素材：**20 段官方真實 robot rollout MP4（5 毛巾、15 對照）、逐檔來源／SHA-256／媒體資訊、影片總覽。影片尚未人工標註，也未執行 tracker 或 world-model 實驗；文內沒有實測 accuracy、勝出模型或捏造 overlay。

**優先順序：**E0 跑通標註／評分 → E1 檢驗 tracking → 根據誤差型態選 E2 geometry、E3 chunk/filter、E4 representation → 有條件才做 E5 frozen μ₀。先把 primary endpoint 固定為 cloth 的 video-averaged δ_avg。

## 1. μ₀ 的 supervision 路徑與查核基準

### 1.1 資料端與模型端要分開

| 階段 | μ₀ 的實際方法 | 需要 audit 的失敗 |
|---|---|---|
| 選取查詢點 | DINOv2 patch features 聚類，跨幀匹配 entity，entity 內取分散點 | 布料被拆錯／合錯、把手或桌面算進去、關鍵角落沒取到 |
| 重建幾何 | 稀疏全域 VGGT pass；密集 local chunks 對齊到全域座標；共用 intrinsics | 深度跳到桌面／另一層布；pose 漂移；局部尺度或邊界不連續 |
| 追蹤 material points | TAPIP3D 在 3D world space 追蹤並輸出 visibility；跨 chunk 用最後有效位置傳遞 query | 同一物理點的 identity switch、遮擋後回不來、錯誤往後傳 |
| 建立 training episode | 轉到 reference camera 的 screen-aligned 3D traces，移動篩選、速度重參數化、事件 caption | 真實小動作被丟掉；錯誤 trace 改變事件切分 |
| 建立 model target | anchor-relative、per-axis normalized trace；B-spline control points | 急轉彎、接觸瞬間、快速摺疊被失真或被 clip |
| 學習／控制 | VLM-conditioned trace expert 用 flow matching 預測未來；action expert 讀取 frozen trace features | 模型學到系統性偏差；trace 訊號是否對控制有用 |

前四列依據 [μ₀ Appendix A](https://arxiv.org/html/2606.13769v1#A1)。最後兩列可由 [官方 repository](https://github.com/Yoonkyo/mu0) 與 [evaluation interface](https://github.com/Yoonkyo/mu0/blob/main/docs/release/EVALUATION.md) 核對。

**TAPIP3D 不是把 CoTracker3 的 2D 輸出單純補一個 depth。** 它承襲 iterative point tracking 架構，把 RGB features 放進由 depth/pose 建立的 persistent 3D feature clouds，在 3D 鄰域尋找 correspondence。CoTracker3 是其架構基礎，不能因此把 μ₀ 的 tracker 簡寫成「CoTracker3」。[TAPIP3D 方法 §3](https://arxiv.org/html/2504.14717v3)

### 1.2 在 released implementation 找到的關鍵設定

| 查核項 | 查到什麼 | 對實驗的影響 |
|---|---|---|
| 公開 checkpoint | `history_len=8`、`trace_bspline_n_ctrl=10`、`trace_done_head=true`、`rigidity_loss_weight=5.0` | regularization 確實啟用；不要以 class default 0.0 誤判 |
| rigidity 實作 | 在 predicted clean control points 上，對同 cluster 的 point pairs 計算距離沿 control-point index 的 variance | 要對照此實作，不只抄論文公式 |
| 論文／程式差異 | 論文式 (9) 寫 squared distance 的 variance；公開程式用 distance norm 的 variance | 這是可核實差異；報告兩種診斷，不自行認定哪個導致失敗 |
| spline basis | cubic；10 control points 的 internal knots 在 1/3、2/3 各重複三次 | 不要拿任意 uniform cubic spline 當成精確 μ₀ reproduction |
| 推論點／深度 | image-only evaluation 可從 dataset 取點，或透過 Grounded-SAM-2 / Depth-Anything-V2 合成 | 推論輔助模型與離線 TraceExtract 不是同一角色 |

來源：[checkpoint config](https://huggingface.co/furonghuang-lab/mu0/blob/main/final_ckpt/config.json)、[model implementation](https://github.com/Yoonkyo/mu0/blob/main/src/lerobot/policies/mu0/modeling_smolvla.py)、[spline basis](https://github.com/Yoonkyo/mu0/blob/main/src/lerobot/datasets/bspline_basis.py)、[dataset target fitting](https://github.com/Yoonkyo/mu0/blob/main/src/lerobot/datasets/trace_dataset.py)。

**rigidity 是另一個待驗證假說。** 摺布會改變同一物件上兩點的 3D Euclidean distance；即使布料不伸長，彎曲仍會改變直線距離。實作還是在 normalized anchor-relative control-point space 運算，並不是對真實時間的 metric XYZ 做物理剛性檢查。必須把「loss 偏好與布料不合」和「它實際讓模型變差」分開；前者可先量測，後者需要 ablation。

### 1.3 一條錯 trace 如何影響後面？

例如某個毛巾角在手掌遮擋後被追到另一層布：這首先是 material identity error。若取到桌面的 depth，又會出現 3D 跳動。接著移動篩選可能誤判，event boundaries 可能被移動，spline 可能把跳動變成一條平滑但錯誤的路徑，最後 flow model 學到這條路徑。**平滑度不是正確性的證明。**以上是因果機制假說，尚非 μ₀ 已觀察到的失敗案例。

## 2. 把假說拆成可被推翻的問題

| 假說 | 不重訓可取得的證據 | 什麼結果會削弱假說？ |
|---|---|---|
| H1：deformable 的 material tracking 特別差 | 同條件下 cloth 比 rigid 的 PCK/AJ、漂移、re-detection 顯著較差 | 可見且可辨識點的誤差接近標註者分歧；差距由視角／模糊解釋 |
| H2：主因是 2D correspondence | 換 tracker、固定 geometry 後 2D 與 3D 都改善 | 2D 已準，但 3D depth error 大；所有 tracker 同時失敗 |
| H3：主要是 geometry 或跨 chunk | 固定 2D 軌跡，換已量測 depth/pose；chunk boundary 周圍錯誤上升 | 改善 depth/pose 後問題仍在，或錯誤與 chunk 無關 |
| H4：target processing / rigidity 與 cloth 不合 | 人工 reference 經原 spline／filter 出現失真；正確 cloth motion 受到較強 penalty | 正確軌跡仍可低失真表示，regularizer 與 reference 相容 |
| H5：supervision 品質限制 μ₀ | 先對 frozen model 做 clean reference audit 與輸入 history sensitivity | 只看到 label errors，尚不能成立此因果結論；後續須等量 clean/noisy 訓練 |

**「teacher accuracy 是 student 上限」不是一般定理。** 若 y_auto = y_true + ε，且 E[ε | x] = 0，在 squared-loss 的理想化條件下，模型可能把 noise 平均掉而優於單次 teacher 標籤。比較值得擔心的是與摺疊、遮擋、材質相依的 systematic bias、visibility-dependent missing labels，以及 generative target 把 annotation noise 混入 motion uncertainty。這段是統計推理，不是 μ₀ 論文證明。

## 3. 影片：已取得 20 段，正式設計仍需平衡

### 3.1 已下載的啟動集

均來自 [μ₀ 作者頁的 real-world baseline videos](https://mu0-wm.github.io/)，不是生成未來影片。每個任務各有 μ₀、TraceGen、π₀、π₀.₅、VLM+action expert 五種 policy 的執行影片。檔案與精確 URL 見 `video_manifest.json`。

| 影片 ID 範圍 | 5 段素材內容 | 用途 |
|---|---|---|
| `cloth_3_*` | Unfold towel | 首先標註；檢查摺疊、自遮擋、gripper 遮擋 |
| `rigid_1_*` | Pick plum into sink | rigid object / grasp 對照 |
| `rigid_4_*` | Pick kettle into sink | 較大剛體、把手、反光對照 |
| `rigid_2_*` | Pour almonds into brown box | 只把容器／gripper 當穩定 material points；杏仁不是剛體 reference |

**限制：**五段 cloth 不是五種布料條件；同一場景、不同 policy 也不是 randomized matched pairs。作者選過的 demo 可能有 selection bias，公開影片也可能被 tracker 的訓練集涵蓋。只用這批估計「本啟動集的 tracker error」，不推論 μ₀ 整個訓練 corpus 或泛化上限。不同 policy 產生不同動作，不能將 policy 名稱當作 tracking accuracy 差異的原因。所有 trackers 必須在每一段相同影片上重跑。


**本批影片的時間資訊要特別處理：**20 段 MP4 皆為 640×480，片長約 1.7–5.7 秒；部分檔案的 nominal `r_frame_rate` 是不尋常的 `15360/1`。不能拿這個欄位直接當取樣 fps。先用 decoded frame 的 presentation timestamp（PTS）建立 `frame_id ↔ source_time_sec`；若產生固定 fps 工作版本，另存 mapping，所有 trackers 與人工 reference 共用相同影格。示範片可能有剪輯或加速，因此影片秒數不能直接解讀為實際 robot 物理時間。跨片速度、加速度與 recovery delay 先用 decoded-frame 或明確的播放時間單位報告，不外推真實秒數。

**影片套件與正式 pilot 分開：**本次 ZIP 是 5 段毛巾、15 段操作對照的啟動素材，尚未標註、尚未跑 tracker。正式的 10-pair 設計是建議另行拍攝／補齊的資料，不是宣稱已在 ZIP 中完成。

### 3.2 建議正式 pilot：20 段，10 個配對場景

| 配對場景 | Deformable，1 段 | 對照，1 段 |
|---|---|---|
| P01 | 有紋理布平面拖曳 | 同大小有紋理板拖曳 |
| P02 | 素色布平面拖曳 | 素色板拖曳 |
| P03 | 毛巾角抓取、慢速抬升 | 板角抓取、慢速抬升 |
| P04 | 手／gripper 擋住角落再放開 | 相近可見面積與遮擋時間的剛體 |
| P05 | 一次對摺、再打開 | 鉸鏈板關閉、再打開；另列 articulated control |
| P06 | 多層摺疊、同色層互遮 | 重疊同色板、再分離 |
| P07 | 弄皺後攤平 | 相近 image motion 的剛體 manipulation |
| P08 | 快速揮動／抖布 | 相近速度、motion blur 的板移動 |
| P09 | 布固定、相機移動 | 剛體固定、相機同路線移動 |
| P10 | 長遮擋後換位置出現 | 遮擋時長／出現位置相近的剛體 |

配對是控制 confounds 的設計，不保證 cloth/rigid 能完全相同；P05–P07 特別不能直接視為純材料因果實驗。記錄 camera、texture、motion speed、object scale、blur、occlusion fraction 和操作者。額外報告配對品質，必要時只把它們當分層描述。每段 8–15 秒，保留原始解析度／fps；統一解碼後建立 frame index。若重採樣，保留原始時間 mapping。

先指定完整 2 個 pairs（4 段）為工程調試集，其餘 8 個 pairs（16 段）鎖定評估；threshold、confidence calibration、選模型都不能反覆看後 16 段來調。這種規模適合決定是否值得深入，不能保證統計 power。

### 3.3 其他已核實資料來源

- [RoboTAP / TAP-Vid 官方資料與標註](https://github.com/google-deepmind/tapnet/blob/main/tapnet/tapvid/README.md)：適合校正 evaluator 與補 robot scenes；本次查到下載包約 13.6 GB，分成大型 pickle shards，未下載全包。
- [Cloth folding videos，45 段，CC BY 4.0](https://data.mendeley.com/datasets/c7y3hcrj7z/1)：有明確學術來源；本環境下載被 403 擋住，未把它寫成已取得。
- [Tracking cloth deformation，120 筆 motion capture recordings](https://fcoltraro.github.io/projects/dataset/)：本次實際檢查 27.4 MB release zip，內容是 CSV trajectories 和 MATLAB reader，**沒有 RGB videos**。可做 representation / rigidity 的補充物理 reference，不能拿它冒充 120 個可跑 RGB tracker 的影片。
- [TAPVid-3D](https://tapvid3d.github.io/)：用來測 3D evaluator 與來源域 robustness；不等同已有 cloth manipulation 的精確 reference。

## 4. 人工 high-quality reference 怎麼做

### 4.1 標的是同一塊材料，不是外形

同一物理點在影片所有時間保持同一 ID。穩定可追的例子：縫線交點、織紋／圖案、標籤角、真實布角。**不要以每幀最左邊的 silhouette、摺痕尖端、mask centroid 或當下接觸位置當作同一物理點**；它們會滑過布面。若目前表面無法辨識 material correspondence，標 `ambiguous`，不要猜。

每段先選 8 個 object material points（角／邊／內部紋理都涵蓋），另選 2 個 gripper/hand points 與 2 個 static-background points。Object 是 primary endpoint；其他角色分開報告，避免大量容易背景點把布料錯誤稀釋。固定 query frame 與座標，各 tracker 共用。首輪先評分在 frame 0 可清楚 query 的點；若某點之後才首次可見，固定其 first-visible query，並按各 tracker 官方接口處理或從該時刻開始共同的子片段。不得偷偷把原本不可見的點挪到更容易的 query。mid-clip query 作獨立協定。

### 4.2 逐幀狀態與品質控制

每個 `(clip, point_id, frame)` 記錄：`x,y`、`visibility ∈ {visible, occluded, out_of_frame, ambiguous}`、`position_labeled`、`visibility_labeled`、`role`、`annotator`，可加 annotation uncertainty radius。

兩位標註者先獨立標，先不看 tracker predictions；以原始影格放大逐幀／前後切換。角落清楚時標位置；被遮住時只標狀態。用 tracker-assisted interpolation 可以省時間，但只能當 proposal，人工逐一驗收的 keyframes 才進主指標，不能把沒檢查的插值當 GT。

稀疏主標註：若採用 15 fps 工作版本，每 5 frames 一次（加速示範片先保留完整 decoded frames，避免過度下採樣抹去遮擋事件），外加 query 與最後可見 frame。遮擋進出、摺疊、接觸周圍各抽 1–2 秒做 dense annotation；只在 dense windows 測高頻 jitter、連續失敗和 recovery delay。工時先用兩段試標實測，再估總量，不預設「一小時能標完」。

以 image diagonal normalization 計算標註者分歧；若超出預先規定容忍值，第三次共同裁決或改 ambiguous。報告 median / P90 annotator disagreement、ambiguous 比例和被排除點位分布。素色 interior 很可能無法高品質標，不能因此刪掉整個 hard subset 而不說明。

### 4.3 2D 與 3D reference 的證據不同

RGB 人工點位能驗證 projected material correspondence，不能提供遮擋時的真實 3D 位置。第一階段先做好 2D audit；要報 cm/mm 的 3D accuracy，需 calibrated multi-view triangulation、可靠 RGB-D 並做邊界／同步檢查，或已知 simulation material coordinates。另一個單目 depth model 只能是 reference estimate，不能標成 GT。

若用 marker / dot pattern 增加可辨識性，需單獨報告：marker 也讓 tracker 變容易。不可將有 marker 的精度直接外推到無紋理抹布；可用同步額外視角協助 reference，但主 tracker 只吃原定輸入。

## 5. 可量化 metrics：第一輪不需設計新 training loss

我們現在需要 evaluation metrics，先不透過 loss 更新模型。讓 i 是 material point、t 是原始時間、m_it 是人工確認可見且位置有效，v_it 是人工 visibility，vhat_it 是 tracker visibility。令 W,H 為原影像寬高。

### 5.1 主指標與標準定義

| 指標 | 定義／協定 | 為什麼要看 |
|---|---|---|
| visible EPE | mean ||phat_it - p_it||，只由 GT visibility 決定評分集合 | 不讓 tracker 宣稱 invisible 來避開難點 |
| EPE / image diagonal | EPE / sqrt(W²+H²)；報 median、P90、per-video mean | 比較不同解析度／災難性漂移 |
| PCK@{1,2,4,8,16} | 先將 x/y 各自 rescale 到 256×256，再按 Euclidean distance threshold 計算；平均得到 TAP-style δ_avg | 與 TAP 指標接口接近；不是把 longest side 改成 256 |
| Average Jaccard, AJ | 每個 threshold：TP = GT visible 且 pred visible 且位置正確；denominator = GT-visible count + pred-visible false positives；再平均 thresholds | 同時懲罰 missed tracks 與 false-visible tracks |
| visibility quality | OA 之外另報 occlusion precision/recall、false-visible rate | OA 會被 always-visible 多數類別灌高 |
| coverage | finite prediction rate、pred-visible recall、filter 後 retained fraction | 避免只保留容易點就宣稱更準 |

錯位但 pred-visible 的點在 AJ 同時造成漏掉正確位置與新增錯誤位置；照 [官方 TAP-Vid evaluator](https://github.com/google-deepmind/tapnet/blob/main/tapnet/tapvid/evaluation_datasets.py) 定義，不用簡化 PCK 取代 AJ。正式跨論文數字需再用同一 official query mode、版本與 aggregation；自行實作的 sparse human-reference audit evaluator，不能把輸出直接叫 official benchmark score。

### 5.2 對 deformable 特別有用的診斷

1. **Reappearance PCK / recovery delay。** 由人工 visibility 定义每次 reappearance，計算後 1、3、5 frames 的誤差與回復所需時間。無回復事件標 censored，不能當成功或 0。依遮擋時長分層。若要使用正式 AJ_RD，跑 TAPNext++ 的 record-invisibility event 選取協定；自訂 reappearance PCK 不冒用這個名稱。[AJ_RD 定義](https://tap-next-plus-plus.github.io/)
2. **Persistent drift / first failure。** 在 dense windows 定義連續 3 個 GT-visible frames 超過 8px@256；報首次失敗時間與沒有失敗的 censoring。稀疏標註只能說「被抽樣到的失敗」。
3. **Relative-motion error。** 比較 `(phat_i,t - phat_i,s) - (p_i,t - p_i,s)`。用相同時間間隔，檢查 motion amplitude、方向是否錯，而不只起始點偏移。
4. **Deformation error。** 比較 pairs 的相對位移／距離變化是否符合 reference，例如 `[(||phat_i,t-phat_j,t|| - ||phat_i,s-phat_j,s||) - (||p_i,t-p_j,t|| - ||p_i,s-p_j,s||)]`。2D 與 metric 3D 分開。**不能要求布料 pairwise distance 不變。**
5. **Boundary leakage / identity switch。** 在人工驗證 mask 上計算點跑到 cloth 外的比例；以影格判定跳到手、桌、另一層布。Mask containment 只能找明顯 leakage；在同一塊布內追錯另一點仍可能 containment 正常。
6. **Temporal residual jitter。** 在連續 reference frames 計算預測與 reference 的二階差分之差；不用原始 acceleration 大小直接懲罰真實甩布／接觸。
7. **Supervision retention。** 每個 stage 的可見點、moving points、至少 10/32 valid future points、最終 flow-loss participants 都分層計數；另算人工 moving points 被誤刪比例。只比較留下的點容易掩蓋 hard-cloth selection bias。

### 5.3 3D 誤差與座標轉換

在世界座標中，3D EPE = mean ||Xhat_world - Xref_world||；只在 scale 經 calibration 的子集報 mm/cm。補充 APD_3D、AJ_3D 請用 [TAPVid-3D](https://tapvid3d.github.io/) 原協定。

2D reprojection 需使用每一幀的 camera：`phat_t = project(K_t · T_cam_t_from_world · Xhat_world_t)`。μ₀ 的 reference-camera UVD 需先用 K_ref inverse back-project 到 reference XYZ，再轉 world，最後投到當下 camera。不能把固定 reference-camera 的 `(u,v)` 直接畫在移動相機影片上。

Mono-depth comparison 若做 scale alignment，只能每段／每個 reference frame 定一次，另報 unaligned 結果；不能逐幀 align 或 Procrustes 把 drift 與 scale error 消掉。


### 5.4 實際計算的 residual／diagnostic loss

這裡的 loss 是評估用 scalar，不進行 gradient update。所有集合與 mask 由獨立 reference 決定；query frame 本身不計分，評分時間需晚於 query。Ambiguous 的位置和 visibility 均不納入主指標，但必須報比例。

令 e_it = ||(256/W · (x_pred_it−x_it), 256/H · (y_pred_it−y_it))||₂。C 是人工確認 visible 且有位置標註的 point-frames；Q 是有確定 visibility 標註的集合。預測遺失／NaN 在 PCK 計為失敗；EPE 另報 finite-only 數值與 missing rate，不以靜默刪除改善成績。

- L_pos = mean_C e_it；另外報 median 與 P90。PCK_τ = mean_C 1[e_it < τ]，τ ∈ {1,2,4,8,16}；δ_avg = mean_τ PCK_τ。
- TP_τ = count_Q[GT visible ∧ pred visible ∧ e_it < τ]。FP_τ = count_Q[pred visible ∧ (GT occluded/out-of-frame 或位置錯誤)]。AJ_τ = TP_τ / (count_Q[GT visible] + FP_τ)。GT-visible 但位置未標者不進 position/AJ 聯合評分；可進獨立 visibility 評分。
- L_motion(Δt) = mean ||(p_pred_t−p_pred_s)−(p_t−p_s)||₂，t−s 固定；用它看方向／位移是否錯，而不是只看起始偏差。
- L_shape = mean |(||p_pred_i,t−p_pred_j,t||−||p_pred_i,s−p_pred_j,s||)−(||p_i,t−p_j,t||−||p_i,s−p_j,s||)|。只在四個 reference positions 都可靠時評分。它衡量形變的錯誤，不要求 cloth 保持剛性。
- L_jitter = mean ||D²_t p_pred − D²_t p||₂；D² 用固定 fps 的二階差分，或依實際 PTS 的非等距 finite differences。只在連續 dense-reference windows 使用。
- L_repr = E(S(g), g)，其中 S 是指定的 target processing，g 是獨立 reference。不能把 L_repr、tracker EPE、model forecast EPE 直接相加。

指標彙整順序：先在一部影片內對預先選定的 object points 平均，再對影片平均。Reappearance 額外先對每個事件彙整，避免一部長片的事件數主導結果。沒有事件的影片記 NA，不能記 0。Finite-only EPE 必須與 PCK / AJ / missing rate 一起解讀。

### 5.5 標註誤差與信賴區間

雙人位置分歧先投到 256×256 尺度；建議以 >4px 的分歧觸發共同複核，這是工程起始值，應在 dev set 固定。主結果用裁決後 reference，並補充以两位標註者各自為 reference 的敏感度分析。模糊點的 uncertainty radius 用於結果解讀，不能事後放寬某個 tracker 的容忍門檻。

對 tracker A→B 的 improvement，先算每部 held-out cloth clip 的 Δ_v = δ_avg(B,v)−δ_avg(A,v)。以 scene pair 為抽樣單位 bootstrap 10,000 次，取 percentile 95% CI；每次抽取一整組影片、所有點與時間。比較 cloth vs rigid 的差距時也保留配對。P05 的 articulated control 另報，P06–P07 的配對品質列為限制，不混稱純剛體材料因果效應。只有約 8 個 held-out cloth scenes 時，CI 可能不穩；應展示每片 Δ_v 與精確樣本數。

若會測很多模型，先在 dev set 選定一個 challenger 作 confirmatory comparison，其他模型比較標成 exploratory；或預先選定多重比較校正方法。不要在 held-out 上挑冠軍，再用同一組資料做未校正的「顯著勝出」宣告。

## 6. 具體實驗矩陣：先定位，再談改善

### E0：先跑通資料與評估

20 段啟動影片確認 frame count、fps、decode 一致；做 4 段小規模 annotation。在 synthetic fixtures 上驗證 perfect prediction、固定 offset、false-visible、missing output 都得到正確指標；fixtures 不算真實精度結果。這些是正式評分前必須通過的 evaluator sanity checks。

### E1：Tracking 本身真的比較差嗎？

固定人工 queries、同一影片、同一 working resolution / frame mapping，跑 TAPIP3D projection、CoTracker3-offline、AllTracker、CoWTracker；TAPNext++ 另註 online。保持原生推論配置的另一張表可反映實際可部署品質；統一解析度表與 native-recommended 表不要混合。

每部影片先彙整 object metrics，再對影片平均，bootstrap 以影片為抽樣單位；正式 paired set 以 pair 為單位。不要把上千 point-frames 當獨立樣本。報 per-video values、paired improvement、95% CI 和 failure count；20 段是 pilot，CI 寬就如實呈現。

### E2：2D correspondence 還是 geometry 出錯？

| 條件 | 2D / tracker | Depth + camera | 結論範圍 |
|---|---|---|---|
| A | TAPIP3D 原設定 | μ₀-style VGGT | anchor baseline；若只有 TraceForge 可跑，明標 approximation |
| B | CoTracker3 / AllTracker / CoWTracker | 同一組 cached geometry | 2D-first pipeline 對比；不是 TAPIP3D 的單一模組替換 |
| C | 同一組 2D tracks | measured / independently validated geometry | 固定 tracks，測 lifting 的貢獻 |
| D | TAPIP3D | 同一組 improved geometry | geometry 對 3D matching 的影響 |
| E | 人工 2D reference | 原 geometry | correspondence 近似 oracle 時仍剩下多少 geometry error |

沒有獨立 3D reference 時，C/E 不能變成 cm accuracy 的正式結論。完整 factorial 可能有 interaction，不以誤差相減強行歸因百分比。

### E3：跨 chunk 與 filtering audit

對 4 段較長影片比較 single-pass / progressive chunks，保持相同 query 和輸入 frames；額外量測 chunk boundary 前後的 error change。保留 raw tracks 與每層 filter decisions，統計 cloth vs control 被刪除情況。標註者不應只看到「成功留下來」的點。

### E4：正確軌跡經 μ₀ target processing 還正確嗎？

以 S 表示 exact target processing，g 是人工／measured reference，a 是 auto trace，分別量：`E(a,g)`、`E(S(a),g)`、`E(S(g),g)`。最後一項是 representation distortion probe。它不是一個可直接相加的 error decomposition；S(a) 也可能比 a 更準，代表 smoothing 有益。

用官方 basis、normalization stats、valid mask、ridge strength、clip 與 resampling 順序。分離「原始時間」與「arc-length-normalized path」結果：若每點各自 retime，點與點不再對應同一物理時間，不能計算 synchronous cloth geometry 或 contact timing。DTW 只能補充 path similarity，不作 tracking identity、timing 的 primary metric。

同時把正確 reference 轉成同樣 target space，計算 implemented rigidity penalty，檢查同 DINO cluster 的 cloth points 是否和 loss 偏好衝突；再報 label cluster 是否錯誤。**不能只因 cloth penalty 高就判定模型品質差。**

### E5：Frozen μ₀ 與 supervision 的關係

對具備 query/current/history 的 audit windows，固定 RGB、language、checkpoint、seeds 和生成樣本數，比較 `auto history`、`corrected history`、`no history`；評估未來輸出對獨立 reference 的 ADE/PCK 與 contact-region subset。Corrected history 只能使用目前與過去的影格，不能偷用未來 frame 決定輸入位置。隨機模型同時報平均樣本表現與固定 K 的 best-of-K；不同 K 不公平。

這能測量 inference input sensitivity。**不能證明換掉 pretraining supervision 就能提升 performance。** 另可固定模型輸出，分別對 auto labels 與 human reference 評估，檢查某些「看似預測錯」是否其實是 label error；這是 evaluation bias audit。

μ₀ action expert 讀的是 trace-denoising features，而不是一條可以直接替換的 raw future trace。因此「餵 GT trajectory 看 action 成功率」不是現成的無侵入 oracle experiment；需先確認 feature interface 或設計明確介入。預設先做到 trace forecast audit。

### 後續才做：訓練 supervision 的因果實驗

若 E1–E4 顯示值得追：固定資料影片、queries、validity coverage、architecture、初始化、compute 與 downstream action data，比較原 pipeline、改善 pipeline、人工修正小子集；至少多個 seeds。清理會改 coverage，需有 equal-coverage 對照及噪聲強度 dose-response；用獨立 reference 與 task success 評估。這才接近「label quality 在目前 recipe 下造成 performance bottleneck」，仍不宣稱所有 world models 的理論上限。

## 7. 「更好的 tracker」事先怎麼定義？

**主定義：**在相同 query、影片、輸入模態與評估協定下，對 cloth material points 的 video-averaged accuracy 更高，同時 visibility／coverage 沒有實質退步。本計畫預先指定 primary 為 cloth object points 的 video-averaged δ_avg；AJ、P90 EPE、reappearance、retention 必須一起看。PCK@4px@256 為 secondary，不能事後改選勝出的指標。

建議 pilot 的「值得深入」工程門檻：cloth primary 至少改善 5 percentage points，paired CI 支持改善，且 coverage 不下降超過 2 points、rigid 對照不下降超過 2 points。這些是預先設定的 decision margins，**不是公認標準，也不是保證 20 段能檢定出來**。若 uncertainty 大，結論是追加資料，而不是宣稱沒有差別。

資料標註用途優先看 accuracy / reliability，不必把即時 FPS 放第一；但仍記錄每段 wall time、peak GPU memory、輸入解析度、window、checkpoint commit/hash。若新模型 2D 明顯較準、用同一 geometry lift 後 3D 仍不改善，下一步應研究 geometry，而非繼續加 tracker。

## 8. PhD student 最終應收到的圖與表

1. **文獻 mapping 表：**world model → tracker → geometry → label／inference 用途，附核心方法和原始連結。
2. **同影片 overlay：**reference 為綠色空心點、prediction 為洋紅實心點、同 ID、誤差連線、短軌跡尾巴；GT occluded 標狀態，不畫想像 reference 位置。模型名稱、frame/time 與同一誤差尺度固定。overlay 的格式以此規格為準。
3. **Object-point error heatmap：**x=time、y=point ID、color=EPE，疊上 occlusion、contact 與 chunk boundaries；未標註為空白，不填 0。
4. **Per-video paired plots：**每個 tracker 的 cloth/rigid、texture、occlusion 分層；展示分布與 CI，不能只顯示平均。
5. **Raw vs processed trace：**a、S(a)、g、S(g)，用來辨認 spline 修正 noise 還是扭曲真實 motion。
6. **Retention funnel：**所有 queries → 可見 → moving → enough valid futures → flow supervision；cloth 和 control 並排，揭露「準確率上升只是多刪 hard points」。

尚未有 prediction 和人工 reference 時，只提供影片 contact sheet 與圖表規格，不製造帶有 tracker 名稱的假結果。

## 9. 建議執行順序與停止條件

**第一個工作週建議里程碑：**先以 4 段完成雙人 annotation / evaluator debug，跑 TAPIP3D、CoTracker3、AllTracker；若能安裝則加 CoWTracker / TAPNext++。接著鎖定參數跑 20 段，產出 overlays 與 per-video metrics，再依 error pattern 選 E2–E4；正式來源域／布料多樣性不足則優先補資料。工期取決於 GPU 與人工標註速度，這不是已執行的排程。

若 tracker error 接近人類標註分歧、或 errors 主要由 depth 解釋，就停止「換 tracker 必能救 μ₀」這條假說。若誤差集中於 cloth 重現且替代模型改善，就保留最有說服力的案例，進入同資料的 label intervention。若所有模型在人也無法辨認的素色遮擋片段失敗，問題更可能是單視角 observability，先補 reference sensing，不能靠更強 tracker 排名解決。

**可對 PhD student 清楚說的目標：**我們先建立 μ₀ trace supervision 的可重現 audit，找出布料錯誤在 correspondence、geometry、filtering 還是 target representation，並測出哪個現成 tracker 在固定條件下更準；有證據後才設計改善與 retraining。

## 10. 執行用資料契約與交付模板

### 10.1 每個 run 必須鎖定並記錄的資訊

| 類別 | 必填資訊 |
|---|---|
| 影片 | clip_id、pair_id、source SHA-256、frame count、PTS、工作影格到原始影格 mapping |
| Inputs | 原始／工作解析度、crop/resize、query frame/xy、query role、geometry hash、可否讀 future frames |
| 模型 | repository commit、checkpoint hash、推論模式、window/overlap、query chunking、visibility threshold |
| 資源 | GPU 型號、wall time、peak memory、seed；不把不同硬體時間直接排名 |
| Reference | 標註版本、兩位 annotators、裁決版本、有效位置／visibility masks、uncertainty |
| 結果 | 每片／每物件的 PCK、δ_avg、AJ、EPE、missing、coverage、reappearance；原始 predictions 永久保留 |

Reference 一列至少包含：clip_id, point_id, frame_id, source_time_sec, x, y, state, position_labeled, visibility_labeled, role, annotator, uncertainty_px。Occluded/out-of-frame 的 x/y 留空。Ambiguous 不擅自等同 occluded。Prediction 一列包含相同 IDs、pred_x, pred_y, pred_visible, confidence；3D 額外註明 coordinate frame、units、camera convention。

### 10.2 E0–E5 的操作、產出與下一步

| 實驗 | 實際操作／最少產出 | 何時往下做 |
|---|---|---|
| E0 | 2–4 片雙人標註、decode mapping、固定 queries、evaluator sanity checks；產一支真實 overlay | 人工點 ID 與座標 mapping 正確，才鎖 protocol |
| E1 | 相同影片跑 3 個基本 trackers + 2026 challenger；每片分數、paired CI、failure clips | 若 cloth error 高於 annotation uncertainty，選 E2–E4；若接近人類分歧，先補 reference |
| E2 | cache geometry；固定 tracks 換 geometry；固定 geometry 比 2D-first alternatives | 若 2D 好但 3D 壞，研究 geometry；要有獨立 3D reference 才報公制精度 |
| E3 | 留 raw tracks／filter masks；量 chunk 邊界誤差與 hard-point retention | 若只靠刪除困難點提高 precision，不能宣稱 supervisor 整體改善 |
| E4 | 同官方 target processor 處理 a 和 g；比較 raw/processed；量 rigidity preference | 若正確 cloth motion 也失真，進 representation ablation；不立刻歸咎 tracker |
| E5 | 固定 frozen μ₀ 的其他條件，改 history 品質；或比較 auto/human 評分差異 | 只判斷輸入敏感度或 label evaluation bias；訓練因果仍需下一階段 |

先確認官方 TraceExtract 的可用範圍。若只能用 TraceForge / TAPIP3D 自建近似 pipeline，run 名稱明寫「μ₀-style approximation」，不得寫成 exact μ₀ reproduction。E4 需要官方 normalization stats、valid mask 與處理順序；缺任何一項時，清楚列出已重現與近似部分。20 段官方短片通常不足以測 long-chunk drift，E3 應補較長原始片，而不是重複短片製造長序列。

### 10.3 一頁結果摘要的填寫順序

1. 資料範圍：已標註幾片 cloth／rigid／articulated，幾個獨立場景，有多少 ambiguous points。
2. Primary：每個 tracker 的 cloth δ_avg；challenger 對 anchor 的 paired Δ 與 95% CI；樣本數以影片／場景計。
3. 可靠性：P90 EPE、AJ、false-visible、missing、retention、reappearance delay；附標註者分歧。
4. 失敗位置：correspondence、geometry、chunk、filter、representation，對應真實 overlay 與 heatmap。
5. 結論等級：已量到 label defect／替代模型改善／frozen input sensitivity／尚未有 training-causal evidence。
6. 下一個最小實驗：只選最能區分目前兩種解釋的一項，避免未定位前全面 retraining。

### 10.4 最小可行版本與資源安排

**第一輪最小版本：**先用 4 段啟動片建立 E0；接著測 20 段，至少 TAPIP3D、CoTracker3-offline、AllTracker；2026 challenger 優先 CoWTracker，若關注遮擋恢復則加 TAPNext++。先只做 projected 2D accuracy、visibility、coverage 與人工錯誤分類，不因缺 3D sensor 停止整個驗證。

**人力：**一人負責資料／模型 adapters，一人負責 evaluator／視覺化；兩位標註者獨立標註與共同裁決，可由前述人員兼任但標註時隱藏 predictions。先量測兩片的實際標註工時，再排其餘資料。GPU 需求依模型 release 實測，不預設所有 3D trackers 能在相同記憶體配置跑。

**結束條件：**protocol 已鎖、held-out 已跑、每個 claim 有 per-video 數值與可回查影格、至少完成一個能排除替代解釋的診斷。若 reference 不可靠或信賴區間過寬，結論就是尚不足判斷；補資料的優先級高於設計新 loss。

## 11. 核心原始來源與閱讀位置

- [μ₀ 論文](https://arxiv.org/html/2606.13769v1)：§2、Appendix A 的 TraceExtract；§3 與 Appendix B 的 spline、flow、rigidity；§6 limitations。
- [μ₀ checkpoint config](https://huggingface.co/furonghuang-lab/mu0/blob/main/final_ckpt/config.json)、[model code](https://github.com/Yoonkyo/mu0/blob/main/src/lerobot/policies/mu0/modeling_smolvla.py)、[trace dataset](https://github.com/Yoonkyo/mu0/blob/main/src/lerobot/datasets/trace_dataset.py)、[spline basis](https://github.com/Yoonkyo/mu0/blob/main/src/lerobot/datasets/bspline_basis.py)：E4 exact-processing audit。
- [TAPIP3D](https://arxiv.org/html/2504.14717v3)：3D N2N attention、depth/pose ablations；[TraceForge](https://github.com/Yoonkyo/TraceForge)：可用 extraction 參考實作。
- [PointWorld](https://arxiv.org/html/2601.03782v1)：stereo lifting、pose refinement 與 pseudo-label quality；[MolmoMotion](https://arxiv.org/html/2606.18558v1)：AllTracker + ViPE 與人審 motion benchmark。
- [CoTracker3](https://github.com/facebookresearch/co-tracker)、[AllTracker](https://github.com/aharley/alltracker)、[CoWTracker](https://github.com/facebookresearch/cowtracker)、[TAPNext++](https://tap-next-plus-plus.github.io/)：第一輪候選與 inference protocol。
- [TAP-Vid evaluator](https://github.com/google-deepmind/tapnet/blob/main/tapnet/tapvid/evaluation_datasets.py)、[TAPVid-3D](https://tapvid3d.github.io/)：標準 metrics；[μ₀ 官方影片頁](https://mu0-wm.github.io/)：本次 20 段素材來源。

以上來源支援文獻與實作事實；假說、pilot 配對、decision margins、實驗操作與停止條件是本計畫提出的研究設計。
