# PhD progress presentation: speaker notes



28 core slides + 8 backup slides. Traditional Chinese, editable PPTX text/diagrams. PDF is a static same-layout preview, not native Office rendering.



## 01. Deformable tracking：錯誤在哪裡，會限制什麼？



17 SEP 2026  |  Controlled inference + material-identity diagnostics  |  No training

01

從 μ0-style trace extraction
走向可驗證的 world-model 瓶頸

26–37 pp

原五設定 rigid − deformable 的 2D δ 差距

+9.58 pp

LSFO 修正深度流程後的 2D δ 改善

尚未



**Speaker notes**



建議用 30 秒開場：我們想知道的不是哪個 tracker 排第一，而是 deformable 的 supervision 在哪裡失真，以及這是否影響未來預測。目前六片的落差存在，geometry 介入也有效；但 world-model 的因果鏈尚未完成。26–37 pp 是五種設定的近似範圍，精確值為 26.37–37.38 pp。+9.58 pp 是 LSFO 原 pipeline 到 native-input initialization＋boundary-aware 的改善，不能當成六片 deformable 的改善量。



**Sources**



17 SEP 2026  |  Controlled inference + material-identity diagnostics  |  No training



## 02. 研究主張需要三段證據，現在完成到第二段



Tracker 使用整段影片做量測；world model 根據觀察預測未來。兩者不能混為一談。

μ0: arxiv.org/abs/2606.13769  |  docs/Experiment_Summary_zh_TW.md

02

① 觀察差距

Deformable clips
追蹤分數較低

已觀察；非因果材質效應

→

② 定位 trace 錯誤

初始深度／取樣
材料身分／結構約束

已有受控介入

→

③ 驗證模型影響



**Speaker notes**



這張圖區分三個研究層次。Tracking 使用影片來量測已發生的運動；forecasting 預測尚未觀察到的未來。我們已找到 trace 製作中的可介入因素，尚未替換 world-model 訓練 targets。Teacher 有誤差不等於 student 存在相同硬上限；系統性的身分跳換比零均值隨機抖動更值得研究。μ₀ 原論文：https://arxiv.org/abs/2606.13769 。



**Sources**



μ₀: arxiv.org/abs/2606.13769  |  docs/Experiment_Summary_zh_TW.md



## 03. 三套資料，各自回答不同問題



跨資料集的分數不直接比較；不能把合成幾何實驗當成布料因果證據。

Six_Clip_Comparison_Results_zh.md  |  phase1/RESULTS.md  |  phase2/PROTOCOL.md

03

真實 3＋3

3 deformable＋3 rigid
人工材料點 2D reference

問：落差有多大？
不能驗證：3D 正確性

LSFOdyssey ×20

固定相機、depth 介入
合成 2D／3D reference

問：幾何處理影響多大？
不是專門 cloth benchmark

DOT ×2



**Speaker notes**



真實六片中，deformable 包含 ALOHA 紙巾、shirt folding、table wiping；rigid 是 block、tray、cube。只有稀疏、單人 2D reference。LSFO 使用 20 個一般合成片段，依來源合併成 8 組，不是 cloth benchmark。DOT 只接受 C01/C05 的前 120 幀、36 個 graph nodes，depth/mask 由 reference mesh 建立。這些資料互補，但不能把其絕對分數跨資料集比較。



**Sources**



Six_Clip_Comparison_Results_zh.md  |  phase1/RESULTS.md  |  phase2/PROTOCOL.md



## 04. 2D 指標：位置對不對，以及可見性判得對不對



共用 GT 分母；模型說「看不見」不能免除人工可見點的位置錯誤。

scripts/metrics.py  |  sparse-tapvid-first-v1  |  Official TAP-Vid formula parity checked

04

δ avg ↑：位置命中率

e：換算至 256×256 的像素誤差
PCKτ = 可見 GT 中 e < τ 的比例
δ = 五個 PCK 的平均
τ = 1、2、4、8、16 px

AJ ↑：可用的可見追蹤

Jτ = TPτ /（可見 GT 數＋FPτ）
TP：可見且位置正確的預測
FP：誤報可見，或可見但位置錯
AJ = 五個 Jτ 的平均

例：GT 可見 A、B；A 誤差 <4 px，B 預測不可見；另誤報遮擋點 C 可見。



**Speaker notes**



e = sqrt(((xp−xg)·256/W)^2 + ((yp−yg)·256/H)^2)。V 只含 query 後、GT 可見且有位置的樣本。PCKτ=mean_V[e<τ]，δ 是 τ=1、2、4、8、16 的平均。GT 可見但模型判隱藏，位置仍要評。AJ 的 TP 必須同時位置命中且預測可見；FP 是預測可見但 GT 隱藏或位置錯。Jτ=TP/(|V|+FP)，再對五閾值平均。例子中的 B 預測不可見，所以不多加 FP。Ambiguous、未標與 query 當幀排除，GT 不插值，缺失位置設無限誤差。先各片計分再等權平均。



**Sources**



scripts/metrics.py  |  sparse-tapvid-first-v1  |  Official TAP-Vid formula parity checked



## 05. Deformable 較差，而且落差不只出現在 μ₀-style



每組三片等權平均；右側為 rigid − deformable 的百分點差距。

results/common_metrics.json  |  Human reference v0; no matched-material design



**Speaker notes**



原五種設定的 rigid−deformable gap 都存在。Progressive 為 29.82 pp，continuous 為 37.38 pp，AllTracker 為 26.37 pp。這不是 deformation 的因果效應，因為場景、物體大小、紋理、速度與遮擋未匹配；也不是相同架構或算力下的比較。我們實作的是 μ₀-style reconstruction，不是作者完整 TraceExtract 的重現。 新增 CoWTracker 六片也完成：deformable δ=38.14%、rigid δ=71.16%，差33.03pp。CoW deformable AJ=26.54%，略低於All的27.22%，位置領先不等於visibility與位置合併指標也領先。CoW採window16、width560、FP16 V100，不是release預設設定，未匹配所有方法算量。



**Sources**



results/common_metrics.json  |  Human reference v0; no matched-material design



## 06. 新分析：拿掉最難的擦桌片，差距仍然存在



平均值不是全部：比較逐片表現，並檢查結果是否被單一片段主導。

results/common_metrics.json  |  review/six_clip_sensitivity.json  |  Post hoc descriptive analysis

06



**Speaker notes**



這是本次新增的開發集敏感度分析。移除最困難的 wiping clip 後，TAPIP3D continuous 的 gap 仍有 27.55 pp，AllTracker 為 15.33 pp。完整結果仍為主結果，不能以刪除困難片來替代。另做每次僅移除一片的 leave-one-out；其最小最大範圍不是信賴區間。AllTracker 相對 continuous 的平均改善在 deformable 比 rigid 大約多 11 pp，但這仍是場景混淆下的描述性 interaction。



**Sources**



results/common_metrics.json  |  review/six_clip_sensitivity.json  |  Post hoc descriptive analysis



## 07. 差距體現在可見點的位置，不只是可見性閾值



同一批資料，多個位置閾值都觀察到落差；曲線呈現容許誤差增加後能救回多少點。

results/common_metrics.json: group_macro.pck  |  δ ignores predicted visibility



**Speaker notes**



這裡只看位置，不使用模型 visibility threshold 篩掉難點，因此 δ 的落差不可能完全由 threshold 不同解釋。放寬閾值後曲線的改善反映粗位置與精確位置之間的差別。這還不是折疊、接觸或遮擋事件的定量歸因：我們沒有獨立的逐幀事件標籤。六片座標 missing rate 為零，但有座標不等於追對材料點。



**Sources**



results/common_metrics.json: group_macro.pck  |  δ ignores predicted visibility



## 08. 為什麼 2D tracker 在我們的標註上更好？



2D 評估獎勵像素 correspondence；3D tracker 的幾何錯誤也可能改變它追到的位置。

Six-clip scores; LSFO fixed-query depth interventions; SpatialTrackerV2 Sec. 4.3

29

有本地介入證據

TAPIP3D 的 2D 投影分數
會隨 depth／初始化改變。

RGB tracker 不受這條
幾何回饋路徑影響。

有表現差異，原因未分離

All − continuous TAPIP3D
Deformable：+13.85 pp
Rigid：+2.84 pp

是系統比較，不是架構消融。

尚待控制的候選



**Speaker notes**



我們已支持兩件事：AllTracker 比 continuous TAPIP3D 的 deformable 宏平均高 13.85 百分點；同一 TAPIP3D 換 depth 處理與初始化，投影位置分數也會改變。因此不能把差距全部歸因於 learned correspondence。直接 2D 路線避免把 depth/pose 誤差送回匹配，但 lifting 仍有幾何風險。高解析度、多資料、時間 context 與遮擋訓練都是合理候選，目前沒有各自隔離。SpatialTrackerV2 自身的 2D/3D branch 消融提供外部機制線索，不能替代本地控制實驗。



**Sources**



Six-clip scores; LSFO fixed-query depth interventions; SpatialTrackerV2 Sec. 4.3



## 09. 先縮小原因：分段與選點 support 都不是完整解釋



同一份幾何／人工 probes 的小介入，可以削弱「單一因素就能解釋全部」的說法。

Six_Clip_Comparison_Results_zh.md  |  First-batch and phase2 results

08

假設

已做介入與結果

目前判斷

都是外部 chunk 接續

Deformable δ：15.66 → 21.70%

有影響；仍落後 2D trackers

加 DINO support 就能救回

15.66 → 16.02%；uniform 15.49%

改善小；不是主要修正

加 depth 就可當 3D GT

六片回投誤差接近零

只證明轉換一致

換 reference depth 一定更準

初版 LSFO δ：86.07 → 77.95%



**Speaker notes**



這些介入只能削弱單一原因解釋，不能完全排除各因素。Continuous 移除外部 tracker 重初始化，但仍用分段估計的 VGGT 幾何。DINO support 只測同一批人工 probes 加 64 點的效果，不是 DINO 自動材料點準確率。六片 lifting 的回投一致只驗證轉換，無法驗證深度。初版 reference-depth 反而下降，促使我們控制 initialization 與 resampling。



**Sources**



Six_Clip_Comparison_Results_zh.md  |  First-batch and phase2 results



## 10. Geometry 介入：初始深度與取樣能大幅改變排名



相同 20 個 LSFO clips、相機、query IDs、checkpoint；兩種初始化協定分開看。

phase2/depth_summary.json  |  80 common-GT-init + 40 native-input-init runs



**Speaker notes**



左圖都從第一幀輸入 depth 初始化；native variants 不讀 GT 軌跡深度，但它們仍使用 supplied depth 和 reference cameras，不代表純單目部署。右圖全部有相同 GT 3D query，是特權診斷，不能和左圖混成排行榜。GT bilinear 85.88%→nearest 88.26% 顯示後續 depth 處理仍重要；左圖原始 77.95%→87.54% 顯示實用修正能縮小平均差距。Depth-dependent ROI 也隨處理改變，因此我們定位到 pipeline，而非單一數學算子。相機誤差尚未介入。 原有固定 strata 的新彙整：GT init 下 bilinear→edge-aware 的 δ 改善在深度邊界為3.28 pp、非邊界2.26 pp；不只邊界有收益，且這不是隨機分層因果比較。



**Sources**



phase2/depth_summary.json  |  80 common-GT-init + 40 native-input-init runs



## 11. 但 3D 仍未解決：典型點改善，離群尾端還在



同一組資料；mean 與「各片 median 的平均」必須分開解讀。

phase2/depth_summary.json  |  3D uses dataset units; not mm

10

設定

平均 3D EPE ↓

平均片內 median ↓

原 TAPIP3D reference pipeline

5.5915

3.2849

Native init + boundary-aware

4.0499

0.0433

AllTracker + native nearest lift

6.6848

0.0472

GT 2D + native nearest lift

4.4542

0.0318



**Speaker notes**



Median 欄是各片 median 的平均，不是將全部點混合後的 median。Native depth 讓典型誤差下降，但大離群值仍主導平均。GT 2D lifting 還有平均 4.4542 的 3D EPE，顯示正確像素位置不足以保證正確 3D。這可能涉及 depth/trajectory reference 一致性、邊界層混合或初始表面位置，不能一律歸因於 depth estimator。單位是資料集單位，非 mm。



**Sources**



phase2/depth_summary.json  |  3D uses dataset units; not mm



## 12. 已有方向：TrackDeform3D 加入幾何與運動約束



論文假設全程可觀測；主表評邊長／表面誤差，並非獨立材料點 GT。

arxiv.org/abs/2603.17068  |  github.com/roahmlab/trackDeform3D-core-tracking  |  Local 15 runs

11

RGB correspondence 路線

依影像辨認同一個點
AllTracker／CoTracker3／BootsTAPIR

優勢：外觀身分線索
缺口：depth 與遮擋後 lifting

幾何圖結構路線

表面、邊長、運動一致性
TrackDeform3D

優勢：形狀與有效輸出完整
缺口：形狀合理 ≠ 材料身分正確



**Speaker notes**



TrackDeform3D 是相關的既有方向：用 RGB-D 與圖結構的幾何、運動一致性追蹤 deformable objects。我們重現其 released core；這裡不引用論文排名作我們的結論。本地 fabric/T-shirt CPU throughput 約 1.88/0.96 FPS，排除載入、mask 製作、渲染、評分。不能與 L40S neural throughput 當成公平架構競速。它另外使用 masks/topology，部分路徑有 EE；T-shirt 的 EE toggle 在本地路徑是 no-op，不能據此說 EE 無用。來源：https://arxiv.org/abs/2603.17068 ；https://github.com/roahmlab/trackDeform3D-core-tracking 。



**Sources**



arxiv.org/abs/2603.17068  |  github.com/roahmlab/trackDeform3D-core-tracking  |  Local 15 runs



## 13. 3D 評估：同一個材料點，比貼近同一張表面更嚴格



DOT 固定初始 triangle ID＋barycentric binding；後續不以最近表面重新配對。

scripts/evaluate_dot_phase2.py  |  GT visible masks; post-initialization samples

12

材料點誤差

EPE = ||預測 XYZ − 同一點 GT||
越小越好；DOT 單位非 mm

例：追到另一層布，
表面距離很小但材料 EPE 很大。

完整性也要評



**Speaker notes**



固定初始 triangle ID 與 barycentric weights，之後跟著 mesh 同一材料位置移動，不能每幀重新指定最近表面。Material e_it=||Xhat−Xgt||₂；EPE 只對有效輸出平均，coverage 是 GT 可見點中有限輸出比例。PCK₂%=mean_V[e/diag₀<0.02]，缺失設無限誤差；diag₀ 是初始 36-node graph 的包圍盒對角線，不是 depth 或每幀包圍盒。Shape consistency 是不同問題：一個點沿布面滑動，形狀可仍合理。



**Sources**



scripts/evaluate_dot_phase2.py  |  GT visible masks; post-initialization samples



## 14. DOT 比較：TAPIP3D 有競爭力，沒有全面贏家



柱：完整可見集合 PCK@2%；黑線與上方數字：finite coverage。Stride 1。

phase2/dot_results.json  |  C01/C05, 120 frames, 36 nodes, reference-derived geometry



**Speaker notes**



Full-set PCK 是主結果，stride 1 的兩片均為 TAPIP3D 最好（本頁 strict lifting 協定）。若只看各方法自身有效點 EPE，AllTracker 在 C05 較低，但 coverage 也較低。為拆解分母差異，另看四種方法都有限的共同子集：C01 是 TrackDeform3D 最低，C05 是 AllTracker 最低。這個次要子集不能取代主結果。GT 2D lifting 也只有約 91% coverage，源自嚴格 bilinear depth lookup 在 rasterized mask 邊界缺值；缺失不全是 RGB correspondence 錯。 本頁 2D 方法為 strict bilinear lifting。後續的固定取樣介入會改變排名，因此不能將本頁排名解讀成 correspondence 或 tracker architecture 排名。



**Sources**



phase2/dot_results.json  |  C01/C05, 120 frames, 36 nodes, reference-derived geometry



## 15. 固定 2D 軌跡，只改 lifting：3D 排名就會改變



同一 native depth；nearest-valid 半徑固定 1.5 px，找不到仍缺失；不移動 2D 預測、不讀材料 GT。

review/lifting_coverage.json; adaptive single-radius diagnostic; reference depth, nearly unoccluded DOT

37

Scene

方法

Strict PCK

Nearest

Bounded

材料 EPE

C01

AllTracker

77.81

80.29

85.24

1.77→1.71

C01

CoWTracker

90.45

94.54

97.52

1.06→1.04

C05

AllTracker

92.90

97.92

100.00

0.68→0.70

C05

CoWTracker

90.69

95.87

99.91

0.38→0.41



**Speaker notes**



這個控制是在 CoWTracker 有效點 EPE 很低、coverage 卻限制 PCK 後追加，必須標為 adaptive。原 strict bilinear 要求周圍深度全部有效；nearest 使用最近原生像素，bounded nearest 只在最近像素無效時，找距原2D座標1.5px內最近有效深度。始終沿原預測射線反投影，沒有移動UV或用未來材料GT挑深度。C01 CoW bounded PCK97.52%，高於原TAPIP93.20%；C05 All/Co bounded PCK100%，CoW99.91%，TAPIP99.44%。不把這兩片視為調參後的held-out test，也不宣稱單眼或遮擋時成立。它排除的是「原 strict-lift 排名只反映 correspondence 能力」的解釋。



**Sources**



review/lifting_coverage.json; adaptive single-radius diagnostic; reference depth, nearly unoccluded DOT



## 16. SpatialTrackerV2：2D 對得上，不代表 3D 分支一致



同一 checkpoint／reference geometry／初始 query；比較 native 3D 與 native 2D＋共同 depth lifting。

review/extended_dot_results.json; supplied-geometry mode, fixed camera, window 60; not full monocular evaluation

35

Scene

輸出路徑

材料 EPE ↓

PCK@2% ↑

Coverage

C01

Native 3D

44.91

3.6%

100.0%

C01

Native 2D + lift

3.54

69.7%

93.9%

C05

Native 3D

39.85

2.9%

100.0%

C05

Native 2D + lift

1.71

89.7%

94.4%



**Speaker notes**



這是本地記錄設定下的結果，不代表完整 monocular pipeline 的一般能力。官方 API 提供同一初始 t/u/v/z，但 3D 分支未硬性保持初始位置；第一幀就有 XYZ 偏差。檢查 camera 是 identity、intrinsics 與輸入一致，camera-to-world 轉換遵循官方 app.py。原生 2D 和投影後 2D 必須分別計分。Native 2D lifting 與原生 3D 的缺失率不同，因此表列完整分母 PCK 與 coverage。加入 valid-depth mask 的八組 follow-up 是 bitwise no-op，因原分支本來就計算 depth-valid ROI；不把此 no-op 解釋成 mask 不重要。更強結論需要不同場景、設定與 release parity 測試。



**Sources**



review/extended_dot_results.json; supplied-geometry mode, fixed camera, window 60; not full monocular evaluation



## 17. 新診斷：剩餘誤差主要沿著布面，而非離開布面



同一批 GT 可見且輸出有效的點；用當前 GT triangle normal 分解 3D error。

review/surface_identity_diagnostic.json; fixed material binding; two DOT development scenes

30

Scene

方法

材料 EPE ↓

距離表面 ↓

切向能量占比

C01

TrackDeform3D

1.610

0.042

99.9%

C01

TAPIP3D

1.505

0.216

97.4%

C01

AllTracker

1.766

0.001

99.9%

C05

TrackDeform3D

1.738

0.036

99.9%

C05

TAPIP3D

1.002

0.221

94.1%

C05

AllTracker

0.682

0.001

100.0%



**Speaker notes**



令 e=預測−GT、n=GT 當前三角面的單位法向量，法向誤差為(e·n)n，切向誤差為 e−(e·n)n。表列切向平方誤差能量占比，不是錯誤點比例。最近 mesh 表面距離是另一個獨立數值。TrackDeform3D 的 residual 幾乎切向，支持 surface consistency 不足以限制材料身分。2D lifting 使用同一 reference surface，因此其表面誤差小有建構上的原因。GT 曲面局部切平面不等於真正 geodesic；此結論不推廣到強折疊／遮擋。



**Sources**



review/surface_identity_diagnostic.json; fixed material binding; two DOT development scenes



## 18. 新消融：邊長 prior 確實幫助材料點，但仍非充分條件



初始化相同；只在後續 tracking 把 edge_weight 0.5 → 0，保留 anchors／surface projection。

review/extended_dot_results.json; scripts/run_review_edge_ablation.py; no parameter tuning

31

Scene

介入

Edge RMSE ↓

材料 EPE ↓

材料 PCK@2% ↑

C01

原方法

1.760

1.610

88.3%

C01

edge force = 0

7.204

6.374

51.1%

C05

原方法

1.795

1.738

88.9%

C05

edge force = 0

8.508

14.328

19.0%



**Speaker notes**



這是事前寫入協定的單一干預。原方法與 edge force=0 使用相同種子、初始化、深度、mask、迭代數與輪廓 anchors。Edge RMSE 是預測鄰接邊長相對初始 graph 邊長的均方根，並列 full-visible material EPE。關閉 edge force 後二者都惡化，支持此 prior 不只使自己的評分目標變好，也對材料追蹤有用。不能因此認為固定邊長適用於拉伸布或大彎曲；DOT 的兩個短場景不足以驗證那點。



**Sources**



review/extended_dot_results.json; scripts/run_review_edge_ablation.py; no parameter tuning



## 19. 原因消融：角點重偵測假設不成立，erosion 有取捨



同一初始化；先關閉 corner replacement，再事後追加 contour erosion 消融。

phase2/dot_results.json  |  No-corner predeclared; no-erosion adaptive follow-up



**Speaker notes**



原假設是重偵測角點改變材料身分，但關閉 replacement 幾乎不變，這是保留的負結果。移除 erosion 將角點 EPE 從約 7.7 降到 2.3，卻使全圖平均從約 1.6–1.7 升到 2.4–2.5。兩者同時關閉也沒有整體改善。此頁用 all-node 平均呈現全圖取捨，不混稱 GT-visible 主指標。結果支持 erosion 參與角點偏差，但不支持直接移除它就是新方法。



**Sources**



phase2/dot_results.json  |  No-corner predeclared; no-erosion adaptive follow-up



## 20. 低頻率不是所有 deformable 場景的共同原因



同 19 個 DOT source timestamps；stride 不是 physical FPS。

phase2/dot_results.json  |  First-batch sensor-frequency matched timestamps



**Speaker notes**



官方 T-shirt 名義 30→5 FPS 時，matched-timestamp 邊長 RMSE 為 1.947→7.688 mm；fabric 2.243→2.299 mm。DOT 的材料點錯誤沒有同樣崩潰，方法也不是一致隨 stride 惡化。資料、motion、geometry 和指標不同，因此兩個結果不矛盾。這只反對一刀切的頻率解釋，不表示低頻率永遠無害。 圖改列所有完成方法在共同時間戳上的 PCK，缺失算失敗；不同硬體不影響 input stride 定義。



**Sources**



phase2/dot_results.json  |  First-batch sensor-frequency matched timestamps



## 21. 頻率、吞吐量與延遲：需要分開回答



Input stride 測量追蹤對較大幀間位移的耐受性；processing FPS 測量執行成本。

Per-run JSON timings; CPU core vs GPU forward are not a controlled hardware race

32

方法

C01／C05 core FPS

執行硬體

時間資訊

TrackDeform3D

2.01／2.00

CPU

逐幀

TAPIP3D

51.79／53.48

L40S

window／offline

AllTracker

15.36／45.91

L40S

window／offline

CoTracker3 online

44.18／75.93

L40S

window／offline

CoWTracker

1.99／2.05

V100 16GB

window／offline

SpatialTrackerV2

7.87／9.14

V100 16GB

window／offline



**Speaker notes**



Processing FPS=T/同步量測秒數；第一次 forward 包含在內，模型載入通常不含於 core。CPU tracker 計時包含初始化且不含 loading/segmentation；神經模型 GPU 計時含自己的前處理程度不同。因此只報部署成本，不作公平算法速度排行。離線或滑窗方法能看未來影格，即使吞吐量大於來源 FPS，仍可能有等待延遲。所有方法都尚未做同機同解析度的 steady-state 或 camera-to-output latency 測量。DOT source FPS 未確認，只報 stride。



**Sources**



Per-run JSON timings; CPU core vs GPU forward are not a controlled hardware race



## 22. 六種方法：哪些資訊可用，哪些能力已有證據？



實：DOT PCK@2%，取整數（C01／C05）；箭頭：strict→bounded lifting。文：原論文。

METHOD_COMPARISON.md + local six-clip / DOT / intervention results; no universal ranking

33

Method

Correspond.

3D geometry

Topology

Occlusion

Deformable

Training

TrackDeform3D

warm start
幾何投影

RGB-D＋mask
表面約束

graph／邊長
anchors

文：假設
全程可觀測

實：88/89
prior 有益，仍偏移

核心免訓練

TAPIP3D

3D feature
matching

外部 depth
＋camera

無材料圖

visibility
非布料專用

實：93/99
geometry 敏感

Kubric＋
Co3 encoder

SpatialV2

2D／3D
分支互動

joint depth
pose／tracks

無材料圖

visibility
＋動靜判斷

實：4/3
2D／3D 不一致*

17 datasets
混合監督

CoTracker3

joint sparse
2D matching

外部 lifting

無材料圖

文：跨點資訊
改善遮擋追蹤

實：83/94→90/100
lifting 有缺失

Kubric＋
real pseudo

AllTracker

dense flow
cost volume

外部 lifting

無材料圖

visibility
＋confidence

實：78/93→85/100
2D 有競爭力

Kubric＋
track／flow

CoWTracker

dense warp
無 cost volume

外部 lifting
VGGT 特徵

無材料圖

visibility
＋confidence

實：90/91→98/100
低 EPE／邊界缺失

Kubric＋
VGGT 預訓練



**Speaker notes**



六個比較角度由使用者指定。表中的無 topology 是無顯式材料／物體連接圖，不是否認模型學到隱式空間先驗。Visibility head 不代表能重辨認布料材料點。TrackDeform3D 核心不用訓練，但需 RGB-D、mask、graph，且論文假設不遮擋。TAPIP3D 的 Kubric tracker 繼承 CoTracker3 encoder pretraining；CoW 的 Kubric-only 也不排除 VGGT backbone pretraining。SpatialTrackerV2 的 17 datasets 不是全部都提供材料 GT。數據實測欄只摘要本地證據，不混不同 paper leaderboard。Sources: https://arxiv.org/html/2603.17068v2 ; https://arxiv.org/html/2504.14717v1 ; https://arxiv.org/html/2507.12462v1 ; https://arxiv.org/html/2410.11831v1 ; https://arxiv.org/html/2506.07310v1 ; https://cowtracker.github.io/ .



**Sources**



METHOD_COMPARISON.md + local six-clip / DOT / intervention results; no universal ranking



## 23. 新實驗：B-spline 是瓶頸，還是把錯誤平滑保存？



官方 μ0 basis，H=32、D=10；DOT 三個固定 future blocks／scene，沒有訓練。

review/spline_diagnostic.json  |  Official bspline_basis.py; μ0-style fit, not full TraceExtract reproduction



**Speaker notes**



這是本次新增、沒有訓練的表示診斷。直接載入官方 μ₀ cubic B-spline basis，H=32、D=10；每片 anchors=0/32/64，future blocks 不重疊。以固定相機的 u/W、v/H、z/初始對角線做 anchor-relative masked least squares，沒有 clipping、regularization 或 arc-length retiming，並非完整 TraceExtract targets 重現。GT 壓縮 EPE 為 C01 0.337、C05 0.225。Tracker fitting 後的平均誤差均未消失，部分略升；不能期待平滑自動修正偏差。圖中 raw/fit 是每方法內的共同有效集合，方法間分母可能不同，不用此圖另排名。GT 壓縮誤差與 teacher 誤差不可直接相加或當成可分解比例。



**Sources**



review/spline_diagnostic.json  |  Official bspline_basis.py; μ₀-style fit, not full TraceExtract reproduction



## 24. 回到 world model：需要哪一種「正確」？



對 trace forecasting，低像素誤差只是起點；shape-only 模型的需求可能不同。

μ0 / TraceGen trace supervision; local material/surface/spline diagnostics; proposals clearly separated

34

需求

為什麼與 forecasting 有關

本次證據／仍缺什麼

材料身分跨時間一致

避免把兩個物理點串成一條目標

DOT：表面準不保證材料準

幾何／接觸相對位置可靠

避免深度偏差改變動作結果

Depth：2D 對仍有 3D tails

標明不可觀測與不確定性

遮擋不能拿前景 surface 當 label

本次沒有強遮擋材料 GT

表示能保留重要運動

平滑不能代替正確 supervision



**Speaker notes**



Trace forecasting 若把第 i 條 trace 當成同一物理點的未來，identity swap 會把不同材料點的運動串成錯誤訓練目標。3D depth 偏差可能扭曲接觸與相對位置；長時跳點經 spline 後還可能變成平滑但錯誤運動。並非所有 world models 都需要 dense material correspondence，例如 point-set reconstruction 可以使用 permutation-invariant loss。應先依下游目標決定 label 欄位。離線 teacher 使用未來影格是允許的，但 world-model history 必須遵守推論時可觀測性，避免資料洩漏。



**Sources**



μ₀ / TraceGen trace supervision; local material/surface/spline diagnostics; proposals clearly separated



## 25. 目前證據支持到哪裡？下一個反證是什麼？



「支持」限定目前資料與協定；不把觀察、機制與下游因果混在一起。

Six-clip audit + P0–P3 + 2026-09-17 offline diagnostics

17

主張

判斷

補什麼證據

Deformable clips 較難

支持這六片；敏感度分析仍有差

配對難度、獨立場景

原因就是 deformation

尚未隔離

控制遮擋／紋理／速度／尺寸

全是 correspondence 問題

不支持；geometry 介入有效

固定 depth 後測材料身分

TrackDeform3D 能解決

不支持全面成立

材料 EPE＋PCK＋coverage

錯誤 traces 會影響模型

有機制與文獻線索

乾淨／原始 targets 的對照

已是 μ0 主要瓶頸

尚未驗證



**Speaker notes**



這是整場討論的主張檢查表。第一列支持觀察到的樣本差距；第二列提醒還沒有 isolated deformation effect。第三列已有反例，不能把全部誤差推給 correspondence。第四列避免把相關方法當成已驗證解法。第五列是合理機制；第六列一定要真正的 label intervention，不能只畫 teacher error 與 student error 的相關圖。



**Sources**



Six-clip audit + P0–P3 + 2026-09-17 offline diagnostics



## 26. 三個核心問題：什麼結果能支持下一個方法？



先以不訓練的 refinement 建立優勢，再決定要改 teacher 還是 world-model loss。

Proposals grounded in depth / material-identity interventions; novelty not established

18

P1．幾何如何不破壞對應？

候選：分開 2D／depth confidence
固定可靠對應，修正深度與初始化

要贏：bounded nearest lifting
反證：僅 reprojection 變好

P2．材料身分如何維持？

候選：外觀身分＋持續材料 graph
保留有效 prior，允許彎折／伸縮

要贏：TrackDeform／CoW＋lift
反證：形狀好、材料 EPE 不變

P3．哪種 label 偏差有害？



**Speaker notes**



P1 針對同一系統的 correspondence–geometry 耦合；P2 針對形狀約束無法唯一辨識材料身分；P3 針對哪種系統性 teacher 偏差會傳到 forecasting。每個問題都列候選方法、必須超過的簡單 baseline 與反證條件。幾何約束與遮擋 motion prior 已有先前研究，例如 https://arxiv.org/abs/2011.00627 ，所以泛稱加入結構或時間約束不是新貢獻。Novelty 尚未成立；應落在具體失敗機制、嚴格材料 GT 與下游可重現的因果收益。



**Sources**



Proposals grounded in depth / material-identity interventions; novelty not established



## 27. 下一輪先不 training：用三個測試區分剩餘原因



目前結果不足以把 deformation、label noise 與 model bias 合成同一個瓶頸。

New proposals; not executed. Existing development clips must not become a claimed held-out test.

19

問題

實驗／固定項

哪個結果會改變研究方向

變形有額外影響嗎？

同物體低／高變形；匹配可見性與速度

控制難度後 gap 消失 → 改查遮擋／紋理

模型約束是否排斥正確變形？

乾淨 targets 的 spline／rigidity 壓力測試

GT 可表達且 penalty 不異常 → 不先改表示

更好幾何能救 3D tails 嗎？

同 2D tracks＋不同 depth refinement



**Speaker notes**



這三個是未執行的下一輪提案。第一，可用同物體低/高變形或現有 mesh 的 rigid counterfactual，但必須控制或分層遮擋、速度等，合成結果不能冒稱真實因果。第二，正確 targets 的 rigidity penalty 應連 rigid rotation 一起測，因實作在 normalized anchor-relative control-point space，不等同物理 XYZ 剛體不變量。第三，固定 2D tracks 改幾何，必須在獨立 reference 上改善 material EPE 與 tails，不能只降 reprojection error。開發集不能事後變成 held-out。



**Sources**



New proposals; not executed. Existing development clips must not become a claimed held-out test.



## 28. 最終必須接回 forecasting：最小因果驗證



這一步需要小規模訓練；不必先重做完整 pretraining，也不能以 tracker 分數代替。

Proposed labels × regularization intervention; no world-model training has been run

20

相同資料／初始化／預算

原 rigidity

關閉／調整 rigidity

原始 trace labels

M1：baseline

M2：模型約束效應

改善 trace labels

M3：label 品質效應

M4：兩者交互作用



**Speaker notes**



這是下一階段的最小因果介入，不是已完成實驗。M1–M4 使用相同影片、queries、captions、history、初始化、steps、有效 supervision 數與 seeds；第一輪只換未來 targets。Held-out reference 按場景/物體隔離，預測有多模態時固定 sampling budget。M3>M1 支持此訓練 recipe 存在 label 品質影響；M2>M1 支持約束影響；M4 的額外收益才檢查交互作用。小規模續訓不能證明所有 pretraining 的硬上限。Action Expert 使用 trace features，若要評控制，應等預算重訓各 action experts，不能只塞 oracle 座標。



**Sources**



Proposed labels × regularization intervention; no world-model training has been run



## 29. 附錄 A｜完整六片數值與敏感度



common_metrics.json  |  review/six_clip_sensitivity.json

21

方法

Deform. δ / AJ (%)

Rigid δ / AJ (%)

LOO gap (pp)

TAPIP3D / prog.

15.66 / 7.59

45.48 / 27.39

23.2–37.2

TAPIP3D / cont.

21.70 / 13.09

59.08 / 36.94

27.5–50.5

CoTracker3 online

32.65 / 25.74

64.44 / 46.40

18.3–46.4

BootsTAPIR

34.99 / 22.38

62.41 / 48.09

12.4–35.9

AllTracker

35.55 / 27.22

61.92 / 45.90

15.3–39.1

CoWTracker

38.14 / 26.54

71.16 / 52.28



**Speaker notes**



LOO 每次從 deformable 或 rigid 組刪一片，其餘保留，列出 gap 的最小最大值；不是統計信賴區間。這是開發集穩健性診斷。原始五設定的座標 missing 為零，但可能位置錯或可見性錯。稀疏單人 GT 尤其會影響嚴格的 1px 閾值，仍應量化標註不確定性。



**Sources**



common_metrics.json  |  review/six_clip_sensitivity.json



## 30. 附錄 B｜資料有效性與幾何公平性



phase2/dot_gate.json  |  phase2/PROTOCOL.md  |  scripts/run_dot_phase2_gpu.py

23

DOT gate

10 場景檢查，只有 C01／C05 通過
相機重投影、座標尺度、mesh 拓樸

Depth／mask 由 reference mesh 產生
不等同一般 noisy RGB-D input

公平比較邊界



**Speaker notes**



DOT gate 在評分前检查投影、尺度與拓樸。C01 TXT→PLY 固定乘 2，在所有選定幀驗證，但無法由此宣稱公尺尺度。其餘 8 個場景有影像座標尺度不一致，未自行改完後混進主表。TAPIP3D 的 depth/query 用第一幀正深度 median 正規化，預測再還原 PLY 單位。不同方法保留合理原生解析度，TrackDeform3D 有額外 mask/topology；這是系统比較，不是同架構比較。



**Sources**



phase2/dot_gate.json  |  phase2/PROTOCOL.md  |  scripts/run_dot_phase2_gpu.py



## 31. 附錄 C｜Coverage 會改變 EPE 排名



phase2/dot_results.json  |  Same four-method finite intersection is secondary only

24

Scene

方法

有效點 EPE

Coverage

共同點 EPE

C01

TrackDeform3D

1.610

100.0%

0.990

C01

TAPIP3D

1.505

100.0%

1.483

C01

AllTracker

1.766

91.3%

1.770

C01

CoTracker3 online

1.523

92.7%

1.536

C05

TrackDeform3D

1.738

100.0%

1.196

C05

TAPIP3D

1.002

100.0%

0.987

C05

AllTracker

0.682

92.9%

0.684

C05

CoTracker3 online

0.926

94.0%



**Speaker notes**



共同有效集合約保留 C01 90.8%、C05 91.7% 的 GT 可見點，四種方法使用完全同一分母。這說明平均 EPE 排名會受可用點集影響。主結果仍是 full-set PCK＋coverage。不要跨 scene 混合 raw PLY EPE，因公制尺度未確認。



**Sources**



phase2/dot_results.json  |  Same four-method finite intersection is secondary only



## 32. 附錄 D｜GT 初始化不是可部署結果；統計也要按來源分組



phase2/depth_summary.json  |  phase2/depth_paired.json

25

保留負結果

Estimated depth：
原初始化 δ 86.07%
GT 3D 初始化 δ 66.39%

正確起點與後續錯誤幾何可能不一致。

保留統計邊界



**Speaker notes**



Estimated-depth 原初始化 δ=86.07%，改 GT initialization 為 66.39%；正確 initial 3D 可能與後續錯誤幾何不相容，這是重要負結果。Bootstrap 對相鄰 clips 與 camera variants 合併後的 8 個 source groups 做等權抽樣，與正文 20 片等權平均不是同一 estimand。Native edge-aware−AllTracker 組平均 +0.71 pp，探索區間 −0.96 至 +2.17 pp，不支持優越或等效。Estimated geometry 另有第一幀 reference scale 校正，也須揭露。



**Sources**



phase2/depth_summary.json  |  phase2/depth_paired.json



## 33. 附錄 E｜B-spline 診斷協定與限制



review/PROTOCOL.md  |  scripts/analyze_progress_review.py  |  spline_diagnostic.json

26

Scene

控制點 D

GT fitting EPE ↓

占初始對角線

C01

4

1.1133

0.5660%

C01

7

0.4938

0.2510%

C01

10

0.3372

0.1714%

C05

4

0.5483

0.2751%

C05

7

0.3707

0.1860%

C05

10

0.2254

0.1131%



**Speaker notes**



Official basis 支援 D=4/7/10；GT fitting 在兩片隨 D 增加而改善。D=10 的平均誤差約占初始 graph 對角線 0.171%／0.113%，但不能排除更強折疊或更長 horizon 的表示瓶頸。每條 teacher 軌跡只用自身有限樣本；要求 anchor 有效、至少 D 個有效樣本且 basis 滿秩。GT 只用於評估，不參與 teacher fit。Full coverage/PCK 與 raw/fitted 配對分母都存於 JSON。沒有做完整 μ₀ 的重參數化、regularization 或 forecast inference。



**Sources**



review/PROTOCOL.md  |  scripts/analyze_progress_review.py  |  spline_diagnostic.json



## 34. 附錄 F｜哪些 world models 與這個問題直接相關？



Primary sources verified 2026-09-17; full links in speaker notes and SOURCES.md

27

模型／方向

與 tracking 的關係

對本研究的意義

μ0 / TraceGen

自動 traces 直接成為學習目標

最適合做 label-quality intervention

PointWorld

3D flow；幾何／軌跡資料

作者報告 annotation noise 的行為線索

ParticleFormer

點雲重建，不要求 dense correspondence

提醒：不是所有 WM 都依賴同一種 labels

μ0 rigidity loss

同 cluster、normalized control-point space



**Speaker notes**



μ₀／TraceGen 將自動 traces 當學習目標，是最直接的研究對象。PointWorld 作者描述 real-only 模型在接觸後可能偏靜止，並歸因於應對 annotation noise 的強 regularization；這是作者的定性歸因，不是我們的因果證據。ParticleFormer 以點雲重建訓練，不要求 dense correspondence，因此不能宣稱所有 world models 都受同一 tracking pipeline 限制。μ₀ 原論文的整體 rigidity 消融有收益；我們要測 deformable 子集是否有例外。來源：https://arxiv.org/abs/2606.13769 、https://arxiv.org/abs/2511.21690 、https://arxiv.org/html/2601.03782v1 、https://arxiv.org/abs/2506.23126 。



**Sources**



Primary sources verified 2026-09-17; full links in speaker notes and SOURCES.md



## 35. 附錄 G｜遮擋有多少證據？目前不能作公平類別排名



只計「前次明確隱藏標註 → 本次可見」；不推測未標影格，也不把間隔當恢復時間。

review/annotation_events.json; single-annotator sparse reference; DOT visibility gate

36

影片

隱藏後可見樣本

其他可見樣本

ALOHA tissue

4

75

cloth

16

626

wipe_table

2

47

yellow_block

2

107

patterned_tray

1

130

rubiks_cube

0

91



**Speaker notes**



逐點依時間讀取原標註。遇 ambiguous 或缺 visibility label 就重置前態，避免把未知段強行連接。只在 post-query 可見且有位置樣本，辨認前一個有效標註是否 hidden/out-of-frame。這不是準確的遮擋結束時間，也不衡量 latency。三個 deformable 共22個、rigid共3個轉換樣本；樣本來自同一少數影片，不能當25個獨立實驗。DOT C01/C05 幾乎全可見，故不支援強 self-occlusion 評估。後續應加入有物理點 GT 的遮擋/重現案例，分開 visibility classification、hidden localization、re-identification 三個任務。



**Sources**



review/annotation_events.json; single-annotator sparse reference; DOT visibility gate



## 36. 附錄 H｜材料點與預測疊圖：先看同一張 reference



DOT C01／C05，最後一幀；綠色為 GT、紅色為預測。完整影片在交付資料夾。

assets/{C01,C05}_comparison_h264.mp4; six methods, same material queries

28

C01



**Speaker notes**



每段六個 panel 依序為 TrackDeform3D、TAPIP3D、SpatialTrackerV2、CoTracker3、AllTracker、CoWTracker。綠色是 GT，紅色是預測，灰色標隱藏點；顯示所有有限且位於畫面內的預測，不用模型 visibility 篩選。SpatialTracker 使用 native 3D 的投影；2D 方法顯示原生 2D，不能用此影片驗證 lifting 深度。固定最後一幀作海報，沒有挑最大誤差幀。15fps 是檢視速率，不是已確認的拍攝頻率。PPT 內嵌完整兩段 H.264 影片。



**Sources**



assets/{C01,C05}_comparison_h264.mp4; six methods, same material queries
