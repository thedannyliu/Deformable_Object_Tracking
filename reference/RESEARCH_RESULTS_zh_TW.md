# Deformable Object Tracking：已完成結果與研究洞見

更新：2026-10-13T20:29:32+00:00。本文件由既有評分產生；數據快照與SHA-256見 [results_snapshot.json](../docs/experiments/2026-10-13-research-summary/results_snapshot.json)。

目前最強的證據指向三個需分開評估的環節：**候選是否包含原材料位置、能否選對、選對後能否持續追蹤且正確判可見**。較高整體PCK尚不足以宣稱已解決翻面／自接觸後的材料身分恢復。

## 1. 完成與執行中範圍

| 批次 | 成功推論／計畫總數 | 狀態 |
|---|---:|---|
| 原四基線 | 288/288 | 推論完成 |
| 原初始化／oracle | 188/188 | 推論完成 |
| 校正VR基線 | 40/40 | 推論完成 |
| 校正VR對照 | 36/36 | 推論完成 |
| CNN verifier | 72/72 | 推論完成 |
| DINOv3公開smoke | 6/6 | 推論完成 |
| DINOv3公開擴展 | 138/138 | 推論完成 |
| DINOv3原六片 | 12/12 | 推論完成 |
| 材料對照開發 | 12/12 | 推論完成 |
| 新材料對照 | 96/96 | 推論完成 |

主報表有 **496 個評分列**，包含development與多種control，並非同等數量的獨立scene。校正VR與舊版使用相同資產，不重複計為新樣本。

推論完成與評分／overlay全流程完成分開：DINOv3公開配對推論、評分與overlay已完成。新材料對照全流程已完成。

## 2. 公開GT benchmark數字

PCK4：每軸縮放至256後距離嚴格小於4；排除query影格，只以GT確定可見且位置有標註的樣本評分。預測hidden仍評位置，缺失算失敗。先在來源內平均，再計source macro；下列為95% descriptive source bootstrap，不將幀或點當獨立實驗。大位移指離初始GT位置至少16 normalized pixels。

DOT是mesh投影與self-visibility；RoboTAP為split0自訂frame0八點／單camera trial子集，包含fixture與object點；VR是新cloth-only、無手、uniform渲染及校正material-ray-v2 reference。不是三個官方完整benchmark，分數不跨資料集混池。

### DOT

| 方法 | PCK4／95% CI | Correct+visible4 | 大位移PCK4／95% CI | AJ_RD／95% CI |
|---|---|---:|---|---|
| AllTracker | 100.00% [100.00, 100.00]（n=20） | 100.00% | 100.00%（n=1；CI不可估） | 不適用 |
| CoTracker3 online | 100.00% [100.00, 100.00]（n=20） | 99.99% | 100.00%（n=1；CI不可估） | 不適用 |
| TAPNext++ | 99.98% [99.96, 100.00]（n=20） | 99.97% | 100.00%（n=1；CI不可估） | 不適用 |
| Track-On2 DINOv2 | 99.69% [99.61, 99.76]（n=20） | 99.52% | 100.00%（n=1；CI不可估） | 不適用 |
| Track-On2 DINOv3 | 99.82% [99.77, 99.87]（n=20） | 99.76% | 100.00%（n=1；CI不可估） | 不適用 |
| Track-On-R | 99.96% [99.93, 99.98]（n=20） | 99.88% | 100.00%（n=1；CI不可估） | 不適用 |
| Verifier custom4 | 100.00% [100.00, 100.00]（n=20） | 100.00% | 100.00%（n=1；CI不可估） | 不適用 |

固定初始座標的GT-only對照：**98.83%**（20來源）；大位移分層有1來源。

### RoboTAP

| 方法 | PCK4／95% CI | Correct+visible4 | 大位移PCK4／95% CI | AJ_RD／95% CI |
|---|---|---:|---|---|
| AllTracker | 94.04% [89.97, 97.40]（n=29） | 92.98% | 86.22% [80.47, 91.32]（n=20） | 59.89% [49.97, 68.90]（n=23） |
| CoTracker3 online | 92.93% [88.47, 96.66]（n=29） | 91.25% | 81.64% [73.56, 89.17]（n=20） | 52.33% [41.13, 62.30]（n=23） |
| TAPNext++ | 86.86% [79.13, 93.11]（n=29） | 86.14% | 55.76% [42.14, 68.86]（n=20） | 41.93% [32.42, 51.83]（n=23） |
| Track-On2 DINOv2 | 88.23% [82.94, 92.74]（n=29） | 86.25% | 75.57% [66.65, 84.46]（n=20） | 40.84% [30.64, 51.95]（n=23） |
| Track-On2 DINOv3 | 87.31% [82.15, 91.68]（n=29） | 85.54% | 65.60% [53.45, 76.40]（n=20） | 32.95% [22.72, 43.39]（n=23） |
| Track-On-R | 92.67% [88.66, 95.99]（n=29） | 91.93% | 78.15% [67.74, 87.73]（n=20） | 48.03% [38.18, 57.52]（n=23） |
| Verifier custom4 | 95.16% [92.05, 97.80]（n=29） | 92.47% | 88.84% [83.20, 93.94]（n=20） | 55.19% [44.45, 64.71]（n=23） |

固定初始座標的GT-only對照：**66.72%**（29來源）；大位移分層有20來源。

### VR material-ray-v2

| 方法 | PCK4／95% CI | Correct+visible4 | 大位移PCK4／95% CI | AJ_RD／95% CI |
|---|---|---:|---|---|
| AllTracker | 64.28% [59.44, 68.44]（n=8） | 56.29% | 1.71% [0.66, 2.99]（n=8） | 2.81% [0.63, 5.81]（n=8） |
| CoTracker3 online | 65.51% [60.02, 70.53]（n=8） | 63.78% | 0.49% [0.00, 1.16]（n=8） | 11.66% [4.62, 19.11]（n=8） |
| TAPNext++ | 65.52% [60.84, 69.71]（n=8） | 55.19% | 4.47% [1.52, 7.32]（n=8） | 4.75% [0.45, 12.27]（n=8） |
| Track-On2 DINOv2 | 64.21% [61.47, 66.89]（n=8） | 51.85% | 5.31% [1.43, 10.63]（n=8） | 4.13% [0.74, 9.66]（n=8） |
| Track-On2 DINOv3 | 62.30% [58.52, 65.68]（n=8） | 52.04% | 4.13% [1.08, 8.02]（n=8） | 2.11% [0.43, 4.33]（n=8） |
| Track-On-R | 66.19% [61.06, 70.78]（n=8） | 60.77% | 1.43% [0.39, 2.52]（n=8） | 8.51% [1.04, 17.76]（n=8） |
| Verifier custom4 | 69.18% [65.74, 72.11]（n=8） | 55.87% | 3.72% [1.67, 5.93]（n=8） | 1.42% [0.39, 2.65]（n=8） |

固定初始座標的GT-only對照：**60.08%**（8來源）；大位移分層有8來源。

AJ_RD僅用完全已知visibility／有限GT的位置timeline；沒有合資格事件為不適用，不能填0。DOT大位移n=1無法估CI；DOT garment獨立性未確定，RoboTAP不同trial可能重用物體。VR八個資產仍屬探索性規模，薄殼material reference不認證surface-side或獨立3D身分。

[完整主結果與run provenance](../docs/experiments/2026-10-13-public-gt/RESULTS.md)；[官方custom4 verifier](../docs/experiments/2026-10-13-public-gt/VERIFIER_RESULTS.md)。Verifier使用完整序列的bidirectional attention，屬offline選擇器；位置最高rank與visibility嚴格多數票分開，其成本須加上四teacher。

## 3. 候選可用性、oracle與初始化

| 四模型GT候選聯集 | 全程PCK4／95% CI | 大位移PCK4／95% CI |
|---|---|---|
| DOT | 100.00% [100.00, 100.00]（n=20） | 100.00%（n=1；CI不可估） |
| RoboTAP | 98.20% [97.00, 99.22]（n=29） | 95.14% [92.41, 97.50]（n=20） |
| VR material-ray-v2 | 73.49% [71.97, 74.84]（n=8） | 10.88% [5.41, 16.46]（n=8） |

此聯集使用GT逐影格選正確候選，是診斷上限，並非learned方法或一致連續軌跡；selector無法創造池內不存在的位置。

| GT fresh requery－匹配原query條件 | Sources | PCK4差值／95% CI（pp） |
|---|---:|---|
| RoboTAP／TAPNext++ | 23 | 6.34 pp [-6.84, 19.87]（n=23） |
| RoboTAP／CoTracker3 online | 23 | -2.92 pp [-12.24, 5.82]（n=23） |

兩個Robo效果的CI均跨0，未建立通用重啟收益；也不證明oracle永遠無效。VR僅3個reappearance及2個motion-control來源，不能確認機制。未來GT query與fresh state是privileged干預，同時改變位置、當前外觀與歷史。原始協定另提供12-comparison family-adjusted區間；此處95% CI不是familywise顯著性主張。

公開GT的query由同幀GT產生；存成float32後，原始exact條件的最大座標roundoff為 **1.39e-05** normalized pixel。四個原baseline第一幀預測最大誤差在57個held-out來源為 **0.49822**，連development一起為 **0.53229**。可以排除顯著座標／時間映射錯誤，不能認證feature材料綁定，也不能倒推原六片人工query都正確。

預設+8 normalized x-offset會改變實際query點，卻保留原材料GT；大幅掉分主要是annotation-noise敏感度，不能當新模型缺陷。VR固定舊RGB／query／prediction只修visibility時，四模型PCK平均下降10–11pp，是reference／分母校正，不是模型收益。

## 4. 原六部影片：同一稀疏標註的四個新baseline

全部屬development。以下在每片內按visible GT樣本數pool各點（micro），不使用point-macro或人工主觀評分；不能與上述source-macro混池。Native resolution、temporal access、checkpoint與training不同，DINOv2-vs-DINOv3不是encoder-only ablation。

| 影片 | 可見GT樣本 | TAPNext++ | Track-On2 DINOv2 | Track-On2 DINOv3 | Track-On-R |
|---|---:|---:|---:|---:|---:|
| Paper towel | 79 | 32.91% | 34.18% | 2.53% | 65.82% |
| Shirt folding | 642 | 64.33% | 65.11% | 70.87% | 69.16% |
| Wiping cloth | 49 | 2.04% | 2.04% | 2.04% | 2.04% |
| Yellow block | 109 | 91.74% | 58.72% | 67.89% | 77.98% |
| Patterned tray | 131 | 55.73% | 48.85% | 51.91% | 66.41% |
| Rubik’s cube | 91 | 81.32% | 94.51% | 98.90% | 98.90% |

## 5. 擦桌密集GT、後續移動與自動重定位

密集覆核與上表原稀疏v0分開。138–198有37個可見GT樣本，282–306有25個；其餘unknown／occluded不充當visible位置GT。各baseline從原query開始，擦桌初始query為frame102。

| 模型 | 138–198：PCK4 | false-hidden | 282–306：PCK4 | false-hidden |
|---|---:|---:|---:|---:|
| AllTracker | 0.00% | 37/37 | 0.00% | 25/25 |
| CoTracker3 online | 0.00% | 37/37 | 0.00% | 25/25 |
| BootsTAPIR | 0.00% | 37/37 | 0.00% | 25/25 |
| VGGT + TAPIP3D | 0.00% | 16/37 | 0.00% | 1/25 |
| TAPNext++ | 0.00% | 20/37 | 0.00% | 0/25 |
| Track-On2 DINOv2 | 0.00% | 9/37 | 0.00% | 0/25 |
| Track-On2 DINOv3 | 0.00% | 19/37 | 0.00% | 0/25 |
| Track-On-R | 0.00% | 37/37 | 0.00% | 25/25 |

| 同一晚期283–306（排除GT anchor282） | AllTracker | CoTracker3 online |
|---|---:|---:|
| 原始追蹤 | 0/24；false-hidden 24/24 | 0/24；false-hidden 24/24 |
| 120幀GT重啟後延續 | 0/24；false-hidden 24/24 | 4/24；false-hidden 24/24 |
| 282幀GT＋fresh-state重啟 | 24/24；false-hidden 0/24 | 24/24；false-hidden 0/24 |
| 固定282位置、不追蹤 | 0/24；false-hidden 0/24 | 0/24；false-hidden 0/24 |

282–306段的GT移動約285工作像素，固定anchor0/24；fresh restart兩模型均24/24位置正確且visible。這支持該段局部可追蹤性，不是自動恢復、片尾392全程成功或memory原因的證明。25樣本的baseline窗與24樣本的oracle窗不可直接當同一分母；上表晚期比較全部排除282，分母24一致。

自動no-reset／fixed-search／history／support：兩個密集窗口PCK4皆0。三個搜尋變體top5 recall4為0/37及0/25，整片zero reset、zero new memory admission；history／support未實際啟動。因此不能說「memory或材料關係已被實驗證明無效」。ReTracker兩次公開checkpoint取得失敗，沒有推論／分數。

[強baseline與候選負結果](../docs/experiments/2026-10-13-relocalization/RESULTS.md)；[晚期重啟](../docs/experiments/2026-10-12-identity-pilot/LATE_REQUERY_RESULTS_zh_TW.md)。

## 6. 目前證據支持與不支持的洞見

1. **候選生成是獨立瓶頸。** 校正VR四候選大位移聯集僅10.88%，擦桌自動top5也未包含答案；單純重排序不會補上缺失候選。跨dataset差異仍混合外觀、渲染、GT與動作，不能直接歸因形變。
2. **選對位置與判visible不同。** Verifier的Robo定位95.16%但correct+visible92.47%；VR定位69.18%但correct+visible55.87%。提升PCK不能自動當恢復可用性或材料身分提升。
3. **更強baseline改善部分片段，擦桌問題仍未解。** Track-On-R的Paper towel稀疏PCK為65.82%，但密集擦桌仍0/37、0/25；單片改善沒有跨source因果意義。
4. **benchmark需看任務覆蓋與GT。** DOT近100%而stationary也98.83%；VR參考校正改變分母與分數。數量、整體平均或表面貼合不能單獨證明recovery。
5. **oracle短窗成功不等於持續方法有效。** 新位置／外觀／state共同改變；120幀初始化較早成功卻在後續掉追，必須保留後續移動、失敗與survival評估。

Verifier−AllTracker，RoboTAP：1.12 pp [-0.09, 2.72]（n=29）。探索性配對比較，未作多比較顯著性主張。
Verifier−AllTracker，VR material-ray-v2：4.91 pp [2.84, 7.26]（n=8）。探索性配對比較，未作多比較顯著性主張。

配對DINOv3全批次完成後的新增測量（source paired、探索性95% CI；不隔離單一訓練因素）：

- DOT，trackonr minus trackon2_dinov3：0.14 pp [0.08, 0.19]（n=20）。
- DOT，trackon2_dinov3 minus trackon2：0.13 pp [0.05, 0.21]（n=20）。
- RoboTAP，trackonr minus trackon2_dinov3：5.36 pp [2.98, 8.24]（n=29）。
- RoboTAP，trackon2_dinov3 minus trackon2：-0.92 pp [-2.86, 1.21]（n=29）。
- VR material-ray-v2，trackonr minus trackon2_dinov3：3.88 pp [1.68, 6.03]（n=8）。
- VR material-ray-v2，trackon2_dinov3 minus trackon2：-1.90 pp [-5.28, 1.63]（n=8）。

## 7. 新批次假說驗證與視覺覆核

H200：固定12新garment資產（6T-shirt／6trousers）、GT／query／camera／light，uniform vs canonical material texture ×1／3次相同影格更新；TAPNext++與Track-On-R，最多96次。初始canonical arrays有12個不同byte hash，不因此宣稱已認證所有simulator抽樣獨立性。
H100：公開72來源的配對DINOv3 Track-On2／Track-On-R，144次推論。R-vs-DINOv3-2共用backbone／architecture／config，仍是不同task-trained checkpoint；不是純encoder或某一訓練因素的因果對照。

兩個primary效果是材料紋理與重複更新對two-tracker candidate union大位移PCK的影響；source-paired bootstrap10000、family-adjusted97.5% CI、預設有意義效果5pp。重複影格不增加GT樣本或scene數，也沒有新增真實運動觀察；同時改變compute及memory的physical-time span，不能當純FPS效果。人工材質紋理不建立真實cloth transfer。

完整批次完成後的primary對比（GT candidate union，並非部署selector）：

- texture effect：10.97 pp [5.81, 16.36]（n=12）；family-adjusted97.5% CI [5.15, 17.14] pp。
- repeat effect：-0.94 pp [-4.93, 2.54]（n=12）；family-adjusted97.5% CI [-5.45, 3.04] pp。
[材料對照協定](../docs/experiments/2026-10-13-material-cues/PROTOCOL.md)。完整批次與新分母在可用後才更新本總結；進度快照不作提早停跑或調參依據。

- [主benchmark overlay review](../results/public_gt_20261013/primary_review/review.html)
- [custom4 verifier overlay review](../results/public_gt_20261013/verifier_custom4/review/review.html)
- DINOv3與新材料對照的review由各pipeline完成後生成，見各dated RESULTS文件。

質化review是人工觀察，不直接修改GT。沒有新的材料關係模型訓練、獨立3D材料身分／surface-side驗證或下游manipulation/world-model增益；歷史SpatialTracker僅採[corrected evidence](../docs/experiments/2026-09-17-l40s/SPATIAL_CORRECTION.md)。

重建本文件：`.venv/bin/python scripts/update_research_results.py`。持續模式只更新本機文件，不自動提交／推送Git、不新增GPU工作；allocation結束後停止。
