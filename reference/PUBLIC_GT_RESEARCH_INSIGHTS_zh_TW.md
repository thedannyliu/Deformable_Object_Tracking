# 公開 GT 擴展：目前證據與研究決策

2026-10-13。原始四 baseline 288組、初始化／重啟188組、校正VR40baseline＋36controls
已完成；主報表496組（舊VR版本不重複納入）。learned verifier72clips已完成；matching DINOv3
144次公開推論及整批評分已完成，overlay正在H100生成。下表只使用已完成證據，
不把排程當結果。統一數字與更新時間見[已完成結果總結](RESEARCH_RESULTS_zh_TW.md)。

## 已測量的結果

RoboTAP split0 的自訂 frame-zero 8-query 子集：29 個 held-out trial groups，
一個 trial 僅取一個 camera。不是官方 265-video 全 benchmark，也不是 cloth-only。

| 方法 | source macro PCK@4 | 大位移 PCK@4（20 groups） | 官方 AJ_RD（23 groups） |
|---|---:|---:|---:|
| AllTracker | 94.0% | 86.2% | 59.9% |
| CoTracker3 online | 92.9% | 81.6% | 52.3% |
| TAPNext++ | 86.9% | 55.8% | 41.9% |
| Track-On2 DINOv2 | 88.2% | 75.6% | 40.8% |

[完整 source 數據與 CI](../docs/experiments/2026-10-13-public-gt/ROBOTAP_SPLIT0_RESULTS.md)。
同一組 GT 下，四模型 per-frame 候選聯集 PCK@4 為 98.2%。這是使用 GT 的
候選可用性上限，不是 learned verifier、連續可靠軌跡或可部署 ensemble 的成果。

額外 GT-only 診斷：再出現後前 5 個 exported frames 的候選聯集 PCK@4 為
89.1%（23 groups；95% descriptive source bootstrap 約 80.9–95.6%）。
先在 source 內平均事件，再平均 source；有多事件的 source 不增加獨立樣本數。
[事件候選證據](../docs/experiments/2026-10-13-public-gt/robotap_recovery_candidate_ceiling.json)。
這與整段 29-group macro 的分母不同，不能直接作配對效果或顯著差異推論。
它顯示「沒有任何正確候選」仍是實際問題：單純 verifier 不會創造新候選。

DOT 的 20 held-out motions 在目前 PCK@4 下接近飽和（99.7–100%），
**固定初始座標、不做追蹤也有98.8% PCK@4**（20groups；[GT-only對照](../docs/experiments/2026-10-13-public-gt/dot_stationary_control.json)）。
只有 1 個 source 具備距離初始點至少 16 normalized pixels 的可見 GT。
因此不能以 DOT 的高整體分數宣稱已解決大位移恢復；n=1 的大位移結果不提供 CI。
DOT 的幾何 self-visibility 也不能驗證機械手臂外部遮擋。

## VR 參考校正的解讀

固定 v1 的 RGB、query、材料 ID、GT 座標與預測，只更新 visibility reference，
8 個 held-out 資產的四模型 PCK@4 平均下降約 10–11 percentage points。
這是分母／可見性參考的修正，沒有模型更動。
見 [參考敏感度](../docs/experiments/2026-10-13-public-gt/VR_REFERENCE_CORRECTION.md)。

原始 mesh-ID 的 5 個初始化疑點（3 個資產）是同一材料節點的重複表示，
不是已證明的人工標註錯誤。校正版本固定原有 query，所有初始點都通過
連續幾何 visibility 檢查。等價類以 canonical、初始位置與完整已匯出 poses
的一致性驗證，但只用來定義 reference，沒有未來座標進入 tracker 或 query refinement。
相同 canonical 座標本身不足以合併材料點。

新 VR 使用同一批 10 資產的全部 466 exported frames；原版共 310 frames。
主報表已用 material-ray-v2 取代 pixel-proxy v1，不能把版本差異算成新的獨立樣本。
它是新 cloth-only 相機渲染、uniform appearance、無手，且目前都是 Trousers；
8 held-out 資產仍是探索性規模。薄殼兩面等價不能驗證 surface-side 身分。

## 接下來的判斷順序

1. **先量 candidate coverage，再量 verifier。** 用相同四候選、相同 source、
   相同 query 比較 learned selection 與各 teacher。若候選聯集已有答案而
   verifier 選錯，才有 selection／identity evidence 的研究空間；若聯集也失敗，
   優先研究重新搜尋的範圍、尺度、外觀或候選生成。
2. **區分位置、可見性與持續性。** 官方 verifier 位置取最高排名，visibility
   用 teacher 的嚴格多數票。正確位置仍可能被 majority 判 hidden；重新可見也
   可能是錯點。分別報 PCK、correct+visible、事件恢復率、delay 與後續 survival。
3. **用匹配 oracle 檢查可恢復性。** 未來 GT＋fresh state 是 privileged control。
   比較相同 ID／query budget／post-anchor frames，保留 stationary control。
   收益不等於證明 memory 是原因，因為位置、當前 query appearance 與 state 一起改變。
4. **避免把 2D 正確等同材料身分已證實。** 接觸／重疊時，不同材料點可以投影到
   同一位置。需要後續分離時的持續一致性、可靠 material GT 或獨立多視角證據；
   表面貼合和短窗 PCK 不能單獨證明材料／層次身分。

這一輪尚未提出或訓練新的材料關係方法。若要研究 material-neighborhood scoring，
先對同一候選池比較既有視覺／時間 verifier，再將可部署的初始關係與 GT topology
oracle 分開。測試 source 的結果不能用來反覆選閾值；下一輪必須使用 development
sources 與新的 held-out source plan。

下一輪擴展應先改善**任務覆蓋**：真實 cloth-only query role、長遮擋／再進入、
接觸後分離，以及 VR 的新 garment types。RoboTAP 的混合 fixture／object points、
DOT 的低投影位移與 VR 的無手渲染，不能靠增加相同類型影片數就消除。
新增 source 數可用本輪配對 source 變異估計，目標有意義效果預設 5 pp；
不能一直加樣本直到顯著，也不能把幀數當獨立樣本數。

## 新 baseline 狀態

官方 verifier 使用 CoTracker3 CNN，**不需要 DINOv3**。212 checkpoint tensors
（含 44 CNN tensors）已完成 CPU strict equality 驗證；72clips GPU推論、評分與overlay完成。另在相同development8幀驗證native forward與efficient forward：
ranking及選出座標max差異皆0，共54次reference attention；[CPU實作一致性](../docs/experiments/2026-10-13-public-gt/verifier_cpu_parity.json)，不當作GPU速度或完整clip分數。
本輪是 TAPNext++／DINOv2 Track-On2／CoTracker3 online／AllTracker 的自訂四候選池，
不是官方六 teacher leaderboard。完整序列的 verifier temporal attention 是
bidirectional，不能稱 causal online。成本包含所有 teacher 加 verifier。

Track-On-R student 與配對 DINOv3 Track-On2 的exact ViT-S+授權已取得；
backbone固定在c93d816fc9e567563bc068f01475bec89cc634a6與權重SHA256。
CPU載入與三個公開development sources共6組GPU smoke通過；原六片12組已完成，
擴展source數只由smoke時間決定；144推論與整批評分完成，成績見統一總結。

## 校正主結果與對照結論

[主結果表](../docs/experiments/2026-10-13-public-gt/RESULTS.md)與
[496-run overlay](../results/public_gt_20261013/primary_review/review.html)已完成。
校正後VR8held-outassets，四模型整體PCK4約64.2–65.5%，大位移僅0.5–5.3%。
四候選聯集大位移PCK4也只有10.9%（95%descriptive source bootstrap5.4–16.5%），
對照RoboTAP大位移候選聯集95.1%（20groups）。資料／GT／渲染／query角色不同，
不作跨dataset因果比較；VR的低候選涵蓋支持先研究候選生成，不能期待selector
單獨超過現有候選上限。這仍是無手、uniform two-sided renderer的探索性任務。

GT requery匹配原query budget与post-anchor frames，完整尾段RoboTAP23groups：
TAPNext++平均+6.3pp，95%CI[-6.8,+19.9]；CoTracker3平均-2.9pp，
95%CI[-12.2,+5.8]。皆跨0，沒有穩健通用oracle收益的證據；不等同證明oracle
永遠無效。VR只有3個reappearance與2個motion-control sources，不能confirm機制。
表現可能同時受當前query appearance、狀態、保留歷史與後续運動影響。

初始foreground footprint對大位移定位的關聯，在7個可比較VR source的四模型
CI均跨0。這是幾何patch proxy的事後觀察，不是實際encoder attention或causal
initialization intervention；不能以此證明或否定background feature污染。

初始化+8normalized x-offset對照保留原material GT；它測annotation-noise敏感度，
本來就會改變實際query到的點。大幅掉分不能當作新的模型缺陷，更不能倒推
原六片標錯。公開GT exact-condition的query由同幀GT產生（float32存檔最大roundoff約1.39e-5）；
四原baseline在57個held-out來源的第一幀輸出最大0.49822normalizedpixel，可排除顯著座標／時間對齊錯誤，但不保證feature身分綁定正確。

## 已完成的 learned verifier 與新的配對干預

[官方custom4 verifier](../docs/experiments/2026-10-13-public-gt/VERIFIER_RESULTS.md)：
RoboTAP29來源PCK4 95.16%、correct+visible92.47%；VR8來源69.18%、correct+visible55.87%。
VR大位移僅3.72%，候選不足仍是限制；不能將overall增益當作翻面後身分恢復。
相對AllTracker的Robo source-paired差值CI跨0，VR差值為探索性的8來源效果。

[新對照協定](../docs/experiments/2026-10-13-material-cues/PROTOCOL.md)已固定：
同材料點與motion/camera/light，uniform vs material-attached texture；1 vs3相同影格更新。
用12新資產確認候選聯集大位移PCK是否增加，實際數量依開發耗時在fresh inference前固定。
新H2006236383的12組開發推論已完成，新來源對照準備中，完成與假設成立分開報告。

## 新完成的matching DINOv3測量

[整批評分](../docs/experiments/2026-10-13-public-gt/DINOV3_SCORED_RESULTS_zh_TW.md)：
RoboTAP29來源DINOv3-2 PCK4 87.31%、R92.67%；R−DINOv3-2 +5.36pp
（95%descriptive CI2.98–8.24）。VR8來源DINOv3-262.30%、R66.19%；
大位移分別4.13%、1.43%。同backbone／architecture／config的released checkpoint
比較仍未隔離單一training因素；較高overall不等於大位移材料恢復已解。
DINOv3-2−DINOv2-2在Robo及VR的配對CI均跨0，不建立encoder-only收益。
