# Tracking 實驗總結：從 2D 落差到 3D 問題定位

更新：2026-09-17。依實際研究順序整理，所有實驗均使用既有模型推論，**沒有訓練 tracker 或 world model**。早期兩片、三片結果後來納入六片比較，不算獨立重複實驗。

**目前最重要的發現：深度初始化與取樣方式，能解釋相當一部分 TAPIP3D 的落差；TrackDeform3D 的形狀一致性，則不能直接代表材料點追蹤正確。** 尚未證明 tracking 品質限制 μ₀ 的 forecasting，也尚未得到全面優於 baseline 的新方法。

## 閱讀數字前

- **2D δ avg ↑**：多個像素誤差閾值下的平均命中率；不是單一成功率。**AJ ↑** 同時考慮位置與可見性。
- **3D material EPE ↓**：預測點與「同一個材料點」reference 的距離。例如追住布上同一個花紋，而非每幀找一個最近的布面位置。
- **形狀誤差 ↓**：邊長、表面距離等；形狀看似合理，仍可能追錯材料點。
- **Coverage**：有有效 3D 輸出的比例。EPE 只計有效輸出，因此要同時看 coverage；PCK 將缺失點計為失敗。
- LSFOdyssey 的 3D 數字使用資料集單位；DOT 使用 PLY mesh 單位，尚未確認公制尺度。兩者不可直接當成 mm。
- 實際測試的是 **CoTracker3**，不是 CoWTracker。

## 1．先確認評分流程，再檢查真實操作影片

**做什麼：**核對自建 evaluator 與官方 TAP-Vid 公式；用 CoTracker3 跑兩段 RoboTAP，各取 8 個有官方標註的點。另外跑一段 DROID 摺布影片，再對 ALOHA 的 4 個人工材料點正式評分。

| 實驗 | 關鍵結果 | 結論 |
|---|---|---|
| RoboTAP 評分校正 | plush：δ 90.51%、AJ 84.54%；gear：δ 99.61%、AJ 99.24% | 評分與推論流程可運作；不是完整 benchmark，也不能用兩片推論材質效應 |
| DROID 摺布推論 | 302 幀完成，但沒有獨立人工 reference | 只能作視覺診斷，不能報準確率 |
| ALOHA 人工 reference | CoTracker3 offline：δ 24.30%、AJ 4.50%；人工可見點的模型可見召回率只有 8.86% | 此片同時存在位置與可見性問題，值得測 μ₀-style pipeline |

DROID／Unitree 另做過資料與時間索引檢查；下載與檢查資料不等於完成 tracking accuracy 實驗。

## 2．接上 VGGT＋TAPIP3D：是不是分段接續造成問題？

**做什麼：**固定同一份 VGGT 幾何與人工 queries，比較外部每 32 幀接續的 **progressive**，以及取消外部重新初始化的 **continuous**。兩者仍保留 TAPIP3D 內部滑動視窗。

**結果：**ALOHA 的 δ 從 14.18% 升至 15.19%。後來擴到三片 deformable，平均從 **15.66% → 21.70%**；三片 rigid 則從 **45.48% → 59.08%**。

**結論：**外部分段方式確實影響表現，但取消它仍有明顯追蹤誤差。兩組共用估計幾何，因此尚不能排除 depth、camera 或初始化問題。

## 3．擴成 3 deformable＋3 rigid：落差是否穩定存在？

**做什麼：**先比較 ALOHA 與 YouTube 布料，再加入擦桌影片，最後加入三片 rigid controls。所有方法使用相同人工 queries 與 reference，每片先計分，再於各組等權平均。

| 方法 | Deformable δ ↑ | Deformable AJ ↑ | Rigid δ ↑ | Rigid AJ ↑ |
|---|---:|---:|---:|---:|
| VGGT＋TAPIP3D progressive | 15.66% | 7.59% | 45.48% | 27.39% |
| VGGT＋TAPIP3D continuous | 21.70% | 13.09% | 59.08% | 36.94% |
| CoTracker3 online | 32.65% | 25.74% | 64.44% | 46.40% |
| BootsTAPIR | 34.99% | 22.38% | 62.41% | 48.09% |
| AllTracker | 35.55% | 27.22% | 61.92% | 45.90% |

**結論：**這批 deformable 影片上，2D trackers 優於目前重建的 VGGT＋TAPIP3D pipeline。所有方法在這三片 deformable 都比 rigid 差。

**限制：**兩組的紋理、遮擋、物體尺寸與動作沒有配對，不能把差距全部歸因於變形。擦桌片尤其困難且標註稀疏。這是六片開發資料，不是普遍排名；本地 pipeline 也不是完整官方 TraceExtract 重現。

## 4．加入 DINO 選點：多一組語意 support 能否救回？

**做什麼：**每片抽取 64 個 DINO 點；將它們加入原人工 queries 共同追蹤，只對原人工點評分。另加 64 個均勻分布點，控制「只是多了 support」的影響。也完成六片 automatic-only 推論，但自動點沒有獨立 GT。

| TAPIP3D progressive 設定 | Deformable δ ↑ | Rigid δ ↑ |
|---|---:|---:|
| 原始 baseline | 15.66% | 45.48% |
| 加 DINO support | 16.02% | 47.32% |
| 加 uniform support | 15.49% | 44.63% |

**結論：**DINO support 有小幅改善，但不足以解決主要落差。這只驗證 support 對人工點的影響，不能宣稱 DINO 自動選點的材料軌跡已被驗證。

前述六片合計有 **42 組已評分設定＋6 組 automatic-only 推論**。

## 5．將既有 3＋3 加上 depth：能否直接評 3D？

**做什麼：**凍結 AllTracker／CoTracker3 的 2D 預測，使用同一份 VGGT depth／camera lift 成 3D，共 12 組。

**結果：**人工可見標註位置都有可用 depth；3D 再投影回 2D 的最大誤差僅 0.0000208 原圖像素。原本 2D 分數不變。

**結論：**座標轉換正確，但 **估計 depth 不會讓這六片變成 3D GT benchmark**。要判斷 3D 準確率，必須改用有獨立幾何／材料軌跡 reference 的資料。

## 6．實跑 TrackDeform3D：速度、形狀與輸入頻率

**做什麼：**跑官方 fabric、T-shirt、rope 範例的前 300 幀，含重複執行、EE 約束消融與 stride 1／2／3／6，共 15 組。比較頻率時，統一在 49 個相同時間點評分。

**速度結果：**CPU 核心吞吐約為 fabric **1.88 FPS**、T-shirt **0.96 FPS**、rope **30.90 FPS**。不含載入、mask 產生、繪圖與評分；fabric／T-shirt 在此配置無法即時處理名義 30 FPS 輸入。

| 輸入頻率標籤 | T-shirt 邊長 RMSE ↓ | Fabric 邊長 RMSE ↓ |
|---|---:|---:|
| 30 FPS | 1.947 mm | 2.243 mm |
| 15 FPS | 2.942 mm | 2.264 mm |
| 10 FPS | 3.205 mm | 2.264 mm |
| 5 FPS | 7.688 mm | 2.299 mm |

**結論：**T-shirt 的形狀一致性隨降頻明顯惡化，fabric 則相對穩定。但這些是形狀指標，尚未回答是否追住同一個材料點。FPS 標籤沿用官方 driver，未取得實際拍攝 timestamps。

**EE 消融：**fabric 移除 EE 後預測有變；T-shirt 完全相同。程式檢查顯示該 T-shirt 路徑直接使用幾何角點，這次 EE 消融實際沒有改變有效約束，不能解讀成「EE 沒有用」。

## 7．同一批 RGB-D 範例加上其他 tracker：3D 差距來自哪裡？

**做什麼：**兩個物體 × 四種輸入頻率，各跑 TAPIP3D、AllTracker、CoTracker3，共 24 組神經網路推論。凍結 2D tracks，再比較縮放 depth 與原始解析度 depth 的 lifting。

**結果：**T-shirt 名義 30 FPS 下，僅改 depth 取樣：

- AllTracker 邊長 RMSE：**100.44 → 34.68 mm**，有效 3D 點占 86.0%。
- CoTracker3：**103.64 → 21.59 mm**，有效點占 82.9%。
- TrackDeform3D／TAPIP3D 分別為 **1.89／2.05 mm**，均有完整有限輸出。

**結論：**即使 2D correspondence 不變，depth 處理也會大幅改變 3D 結果。圖結構與 3D 方法在這些形狀指標上較好，但 TrackDeform3D 本身就最佳化形狀約束，仍不能據此判定材料點追蹤最準。

## 8．LSFOdyssey 四組對照：reference depth 為何反而更差？

**做什麼：**在 20 個合成片段上固定 reference cameras，比較 TAPIP3D／AllTracker＋lifting，分別使用 estimated depth／reference depth；另用 GT 2D tracks 做 lifting 診斷。

**結果：**TAPIP3D 使用 estimated depth 的 δ 為 **0.8607**，換 reference depth 反而降到 **0.7795**。AllTracker 的 2D 分數均為 **0.8763**，因為 lifting 不改變其 2D tracks。

接著檢查 depth：與軌跡 reference depth 相差不超過 5% 的可見點比例，縮放＋雙線性取樣只有 **60.4%**，原始解析度 nearest 取樣則為 **94.4%**。

**結論：**reference depth 經過前處理後，不等於完美幾何輸入。此時不能把 TAPIP3D 的剩餘差距全部歸因於 correspondence，必須進一步控制取樣與初始化。

LSFOdyssey 是一般合成場景，**不是專門的 deformable／cloth benchmark**。

## 9．P0／P0b：拆開初始深度與後續 depth 處理

**做什麼：**沿用同 20 片，先固定正確的第一幀 GT 3D query，比較四種 depth 條件，共 80 組；再用「原始第一幀輸入 depth」初始化，測 nearest／boundary-aware 兩種處理，共 40 組。後者沒有使用 GT 軌跡深度初始化。

| 設定 | 2D δ ↑ | 平均 3D EPE ↓ |
|---|---:|---:|
| 原本 reference-depth pipeline | 0.7795 | 5.5915 |
| GT 初始化＋bilinear depth | 0.8588 | 0.0459 |
| GT 初始化＋nearest depth | 0.8826 | 0.0404 |
| GT 初始化＋boundary-aware depth | 0.8834 | 0.0400 |
| GT 初始化＋estimated depth | 0.6639 | 0.2975 |
| 原始輸入 depth 初始化＋nearest | 0.8753 | 4.0502 |
| 原始輸入 depth 初始化＋boundary-aware | 0.8754 | 4.0499 |
| AllTracker＋原始 nearest depth lifting | 0.8763 | 6.6848 |

**結論：**初始化與 depth 處理都很重要。無需改模型權重，使用輸入 depth 的兩組就將 2D 平均分數提升至接近 AllTracker；boundary-aware 相對簡單 nearest 幾乎沒有額外收益。

**尚未解決：**3D 平均誤差仍有很大離群尾端。甚至 GT 2D＋原始 nearest depth 的平均 EPE 仍為 **4.4542**。因此「2D 追對」不保證直接 lifting 就能得到正確 3D。

GT 初始化是診斷條件，不能與從 2D query 估初始深度的條件混成同一排行榜；正確初始化與錯誤後續幾何也可能不相容。現有結果不足以宣稱優於 AllTracker 或兩者統計等效。

## 10．DOT：第一次直接檢查材料點，而非只看形狀

**做什麼：**利用 DOT mesh 建立 depth／mask，將初始追蹤點綁定到固定 triangle 與 barycentric 座標，未來不重新配對最近表面。先檢查 10 個場景的前 120 幀校正與座標一致性。

**結果：**只有 **C01、C05** 通過目前未修改影像座標的檢查。其餘場景有影像座標尺度不一致，未偷偷修正後納入比較。C01 的第一輪結果：

| TrackDeform3D 點類型 | Material EPE ↓ |
|---|---:|
| 角點 | 7.651 |
| 非角點邊界 | 0.973 |
| 內部 | 0.739 |

**結論：**角點從第一次更新就出現明顯偏差，不能只描述成長期累積漂移。這引出了後續的角點更新機制實驗。

DOT 此處使用 **reference-derived depth／mask**，不是一般實際感測器輸入測試；兩個短場景也不構成廣泛 benchmark。

## 11．P1：在 DOT 比較各方法的真正材料點誤差

**做什麼：**在 C01／C05 使用相同 36 個初始點，比較四種方法；加上靜止 baseline 與 GT 2D lifting。主要評估 GT 可見點，缺失預測計為 PCK 失敗。

下表為 stride 1；PCK 閾值是初始圖結構包圍盒對角線的 2%。

| 方法 | C01 EPE／coverage／PCK | C05 EPE／coverage／PCK |
|---|---|---|
| TrackDeform3D | 1.610／100%／88.3% | 1.738／100%／88.9% |
| TAPIP3D | 1.505／100%／93.2% | 1.002／100%／99.4% |
| AllTracker＋depth | 1.766／91.3%／77.8% | 0.682／92.9%／92.9% |
| CoTracker3＋depth | 1.523／92.7%／83.1% | 0.926／94.0%／94.0% |

**結論：**TAPIP3D 在兩個場景的完整集合 PCK 最好；AllTracker 在 C05 的有效點平均 EPE 更低，但缺少部分點。若另外限定四種方法都能輸出的共同點集，C01 換成 TrackDeform3D 最好，C05 仍是 AllTracker 最好。**沒有全面勝出的 tracker。**

即使使用 GT 2D，嚴格 bilinear lifting 也只留下約 91% 可見點，原因包含 rasterized depth 邊界缺值。不能把所有缺失都算成 correspondence 錯誤，也不能只看剩下點的低 EPE。

## 12．P2／P2b：角點誤差是不是重新偵測造成？

**做什麼：**保持官方初始化完全相同，先關閉 corner replacement。看到負結果後，再加入「是否移除 contour erosion」的 2×2 消融。

| 改動 | C01／C05 角點 EPE ↓ | C01／C05 全部點平均 EPE ↓ |
|---|---|---|
| 官方設定 | 7.651／7.737 | 1.611／1.738 |
| 關閉 corner replacement | 7.656／7.752 | 1.628／1.784 |
| 移除 tracking contour erosion | 2.251／2.327 | 2.412／2.459 |

**結論：**「角點重新偵測是主要原因」這個假設沒有得到支持。Erosion 確實影響角點偏差，但移除後，全部點的平均 material EPE 反而變差；同時關閉兩者也沒有解決問題。

這是具體的機制發現與取捨，**不是成功的新方法**。部分形狀指標改善、材料點平均誤差卻惡化，也再次說明兩種評估不能互相取代。

## 13．P3：降低頻率會不會破壞材料點身分？

**做什麼：**兩個 DOT 場景各跑 stride 1／2／3／6，在相同 19 個時間點評分。這次評的是 material EPE，補上官方 RGB-D 範例只有形狀指標的限制。

| 方法 | C01：stride 1 → 6 | C05：stride 1 → 6 |
|---|---:|---:|
| TrackDeform3D material EPE ↓ | 1.613 → 1.625 | 1.763 → 1.827 |
| TAPIP3D material EPE ↓ | 1.527 → 1.560 | 1.022 → 0.833 |

**結論：**這兩段沒有出現大幅崩潰，其他神經 tracker 也不是一致隨 stride 惡化。先前 T-shirt 的形狀退化不能直接推廣成「所有 deformable tracking 都怕低頻率」。缺少拍攝 timestamps，因此只稱 stride，不宣稱真實 FPS。

## 目前能回答什麼？

| 問題 | 目前答案 |
|---|---|
| 既有 deformable 影片上，2D tracker 是否比較好？ | 是，相對於本地重建的 VGGT＋TAPIP3D；限這三片 |
| 能否證明原因就是 deformation？ | 不能；rigid／deformable 的其他難度尚未配對 |
| Geometry 是否拖累 TAPIP3D？ | 有直接介入證據，尤其是初始 query depth 與 depth 取樣 |
| 改好 depth 處理是否已解決 3D？ | 沒有，離群誤差仍大 |
| TrackDeform3D 是否全面更準？ | 沒有；形狀、材料點、coverage 與場景會改變排名 |
| 是否已有有效的新方法？ | 尚未；目前得到機制診斷與簡單 baseline 改善 |
| 是否證明能改善 μ₀？ | 尚未；沒有做 forecasting 或訓練介入 |

研究優先方向是 **可靠的初始深度** 與 **維持材料點身分的約束**。新方法需要超過簡單 nearest／native-depth baseline，並在獨立、校正可靠且折疊／遮擋更強的場景驗證。

## 紀錄與完整結果

第二輪 P0–P3 完成 **164 組新推論＋2 組硬體故障後重跑核對**，另有 30 支對照影片與 8 個 3D viewer。硬體故障、負結果及事後新增的消融均保留紀錄。

- [六片 2D 比較與 DINO 實驗](Six_Clip_Comparison_Results_zh.md)
- [第一輪 3D 實驗完整結果](experiments/2026-09-16/RESULTS.md)
- [P0–P3 完整數值](experiments/2026-09-16-phase2/RESULTS.md)
- [英文執行紀錄](experiments/2026-09-16-phase2/EXECUTION_LOG.md)／[重跑指南](experiments/2026-09-16-phase2/RUNBOOK.md)
- [影片、圖表與互動 3D](../results/3d_audit_phase2/index.html)

尚未執行的項目包括 labels × rigidity 訓練、B-spline target-fitting 實驗、forecasting／Action Expert 評估，以及獨立 held-out 泛化測試。CoWTracker、TAPNext++、SpatialTrackerV2 也不在已完成模型名單內。
