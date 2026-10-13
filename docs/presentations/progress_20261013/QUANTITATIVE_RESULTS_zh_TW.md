# 進度報告：完整量化結果


更新：2026-10-13T22:22:02+00:00。從已完成、hash驗證的原始報表匯出；沒有新增推論，也沒有重選threshold／GT。


百分比均為PCK4或相應指標；差值pp為百分點。原六片是每片內可見樣本micro，公開benchmark為source macro，兩者不混池。


## 原六片：八模型同一稀疏GT


單人標註、全部development；visible denominators固定，沒有逐影格插值。人眼「95%／90分」不是此表的計算分數。

| Model | Paper | Shirt | Wipe | Block | Tray | Cube |
| --- | --- | --- | --- | --- | --- | --- |
| VGGT + TAPIP3D | 5.06 | 54.21 | 2.04 | 61.47 | 50.38 | 67.03 |
| CoTracker3 online | 13.92 | 66.67 | 4.08 | 62.39 | 50.38 | 85.71 |
| BootsTAPIR | 55.70 | 54.98 | 2.04 | 60.55 | 64.12 | 93.41 |
| AllTracker | 32.91 | 65.42 | 4.08 | 62.39 | 45.80 | 79.12 |
| TAPNext++ | 32.91 | 64.33 | 2.04 | 91.74 | 55.73 | 81.32 |
| Track-On2 DINOv2 | 34.18 | 65.11 | 2.04 | 58.72 | 48.85 | 94.51 |
| Track-On2 DINOv3 | 2.53 | 70.87 | 2.04 | 67.89 | 51.91 | 98.90 |
| Track-On-R | 65.82 | 69.16 | 2.04 | 77.98 | 66.41 | 98.90 |


可見位置樣本數：Paper=79, Shirt=642, Wipe=49, Block=109, Tray=131, Cube=91。完整correct／denominator見six_clip_pck4.csv。


## 公開benchmark：位置、可用性、移動與re-detection


PCK4：每軸normalize到256，距離嚴格<4；hidden預測仍評位置，missing算失敗。Moving：離初始GT至少16 normalized pixels；不是速度或純形變。AJ_RD沿用官方函式，僅完整已知reference；N/A不填0。每個metric的n與95% descriptive bootstrap CI分列。


### DOT

| Model | PCK4 [95%CI]; n | Correct+visible4 [95%CI]; n | Moving PCK4 [95%CI]; n | AJ_RD [95%CI]; n |
| --- | --- | --- | --- | --- |
| AllTracker | 100.00% [100.00, 100.00]（n=20） | 100.00% [100.00, 100.00]（n=20） | 100.00%（n=1；CI不可估） | 不適用 |
| CoTracker3 online | 100.00% [100.00, 100.00]（n=20） | 99.99% [99.98, 100.00]（n=20） | 100.00%（n=1；CI不可估） | 不適用 |
| TAPNext++ | 99.98% [99.96, 100.00]（n=20） | 99.97% [99.95, 99.99]（n=20） | 100.00%（n=1；CI不可估） | 不適用 |
| Track-On2 DINOv2 | 99.69% [99.61, 99.76]（n=20） | 99.52% [99.37, 99.64]（n=20） | 100.00%（n=1；CI不可估） | 不適用 |
| Track-On2 DINOv3 | 99.82% [99.77, 99.87]（n=20） | 99.76% [99.70, 99.82]（n=20） | 100.00%（n=1；CI不可估） | 不適用 |
| Track-On-R | 99.96% [99.93, 99.98]（n=20） | 99.88% [99.85, 99.92]（n=20） | 100.00%（n=1；CI不可估） | 不適用 |
| Verifier custom4 | 100.00% [100.00, 100.00]（n=20） | 100.00% [99.99, 100.00]（n=20） | 100.00%（n=1；CI不可估） | 不適用 |


### RoboTAP

| Model | PCK4 [95%CI]; n | Correct+visible4 [95%CI]; n | Moving PCK4 [95%CI]; n | AJ_RD [95%CI]; n |
| --- | --- | --- | --- | --- |
| AllTracker | 94.04% [89.97, 97.40]（n=29） | 92.98% [88.06, 97.05]（n=29） | 86.22% [80.47, 91.32]（n=20） | 59.89% [49.97, 68.90]（n=23） |
| CoTracker3 online | 92.93% [88.47, 96.66]（n=29） | 91.25% [85.71, 95.94]（n=29） | 81.64% [73.56, 89.17]（n=20） | 52.33% [41.13, 62.30]（n=23） |
| TAPNext++ | 86.86% [79.13, 93.11]（n=29） | 86.14% [78.49, 92.58]（n=29） | 55.76% [42.14, 68.86]（n=20） | 41.93% [32.42, 51.83]（n=23） |
| Track-On2 DINOv2 | 88.23% [82.94, 92.74]（n=29） | 86.25% [79.65, 91.79]（n=29） | 75.57% [66.65, 84.46]（n=20） | 40.84% [30.64, 51.95]（n=23） |
| Track-On2 DINOv3 | 87.31% [82.15, 91.68]（n=29） | 85.54% [79.49, 90.61]（n=29） | 65.60% [53.45, 76.40]（n=20） | 32.95% [22.72, 43.39]（n=23） |
| Track-On-R | 92.67% [88.66, 95.99]（n=29） | 91.93% [87.55, 95.47]（n=29） | 78.15% [67.74, 87.73]（n=20） | 48.03% [38.18, 57.52]（n=23） |
| Verifier custom4 | 95.16% [92.05, 97.80]（n=29） | 92.47% [87.46, 96.80]（n=29） | 88.84% [83.20, 93.94]（n=20） | 55.19% [44.45, 64.71]（n=23） |


### VR material-ray-v2

| Model | PCK4 [95%CI]; n | Correct+visible4 [95%CI]; n | Moving PCK4 [95%CI]; n | AJ_RD [95%CI]; n |
| --- | --- | --- | --- | --- |
| AllTracker | 64.28% [59.44, 68.44]（n=8） | 56.29% [51.72, 60.57]（n=8） | 1.71% [0.66, 2.99]（n=8） | 2.81% [0.63, 5.81]（n=8） |
| CoTracker3 online | 65.51% [60.02, 70.53]（n=8） | 63.78% [57.71, 69.38]（n=8） | 0.49% [0.00, 1.16]（n=8） | 11.66% [4.62, 19.11]（n=8） |
| TAPNext++ | 65.52% [60.84, 69.71]（n=8） | 55.19% [51.33, 58.98]（n=8） | 4.47% [1.52, 7.32]（n=8） | 4.75% [0.45, 12.27]（n=8） |
| Track-On2 DINOv2 | 64.21% [61.47, 66.89]（n=8） | 51.85% [46.43, 57.20]（n=8） | 5.31% [1.43, 10.63]（n=8） | 4.13% [0.74, 9.66]（n=8） |
| Track-On2 DINOv3 | 62.30% [58.52, 65.68]（n=8） | 52.04% [49.21, 54.90]（n=8） | 4.13% [1.08, 8.02]（n=8） | 2.11% [0.43, 4.33]（n=8） |
| Track-On-R | 66.19% [61.06, 70.78]（n=8） | 60.77% [56.50, 64.82]（n=8） | 1.43% [0.39, 2.52]（n=8） | 8.51% [1.04, 17.76]（n=8） |
| Verifier custom4 | 69.18% [65.74, 72.11]（n=8） | 55.87% [51.98, 59.67]（n=8） | 3.72% [1.67, 5.93]（n=8） | 1.42% [0.39, 2.65]（n=8） |


DOT有20個held-out motions但moving只有1，CI不可估；Robo整體n29、moving n20、AJ_RD n23；VR三層皆n8，屬探索性。Custom4是offline四教師pool，不是Track-On-R單模型或完整官方ensemble。


## 配對比較：訓練系統與verifier

| Dataset | Paired contrast | PCK4 difference [95%CI]; n |
| --- | --- | --- |
| RoboTAP | trackonr minus trackon2_dinov3 | 5.36 pp [2.98, 8.24]（n=29） |
| RoboTAP | trackon2_dinov3 minus trackon2 | -0.92 pp [-2.86, 1.21]（n=29） |
| VR material-ray-v2 | trackonr minus trackon2_dinov3 | 3.88 pp [1.68, 6.03]（n=8） |
| VR material-ray-v2 | trackon2_dinov3 minus trackon2 | -1.90 pp [-5.28, 1.63]（n=8） |
| RoboTAP | Custom4 verifier − AllTracker | 1.12 pp [-0.09, 2.72]（n=29） |
| VR material-ray-v2 | Custom4 verifier − AllTracker | 4.91 pp [2.84, 7.26]（n=8） |


這是source-paired探索性比較，不隔離單一encoder或訓練因素；未作全比較familywise顯著性主張。


## 擦桌密集GT：位置與false-hidden分開

| Model | 138–198 correct/n | false-hidden/n | 282–306 correct/n | false-hidden/n |
| --- | --- | --- | --- | --- |
| VGGT + TAPIP3D | 0/37 | 16/37 | 0/25 | 1/25 |
| CoTracker3 online | 0/37 | 37/37 | 0/25 | 25/25 |
| BootsTAPIR | 0/37 | 37/37 | 0/25 | 25/25 |
| AllTracker | 0/37 | 37/37 | 0/25 | 25/25 |
| TAPNext++ | 0/37 | 20/37 | 0/25 | 0/25 |
| Track-On2 DINOv2 | 0/37 | 9/37 | 0/25 | 0/25 |
| Track-On2 DINOv3 | 0/37 | 19/37 | 0/25 | 0/25 |
| Track-On-R | 0/37 | 37/37 | 0/25 | 25/25 |


同一283–306、排除oracle anchor282，原AllTracker／CoTracker3均0/24；GT282＋fresh state均24/24且visible；hold282為0/24。GT明顯移動，支持局部traceability，不能當automatic recovery／pure memory因果或306之後成功。


## 四候選pool的GT診斷上限

| Dataset | Overall union PCK4 | Moving union PCK4 |
| --- | --- | --- |
| DOT | 100.00% [100.00, 100.00]（n=20） | 100.00%（n=1；CI不可估） |
| RoboTAP | 98.20% [97.00, 99.22]（n=29） | 95.14% [92.41, 97.50]（n=20） |
| VR material-ray-v2 | 73.49% [71.97, 74.84]（n=8） | 10.88% [5.41, 16.46]（n=8） |


僅AllTracker、CoTracker3、TAPNext++、DINOv2 Track-On2；不含DINOv3／R。逐幀GT選擇是privileged，不是連續部署軌跡；不能把它與不同六模型pool的差距歸因於selector。


## 材料紋理 × 重複更新：四條件實際分數

| Condition | TAPNext++ moving PCK4 | Track-On-R moving PCK4 | Two-candidate GT union moving PCK4 |
| --- | --- | --- | --- |
| uniform | 5.60 | 9.53 | 13.50 |
| texture | 13.18 | 16.68 | 24.47 |
| uniform_hold3 | 0.74 | 12.10 | 12.56 |
| texture_hold3 | 1.68 | 12.95 | 13.65 |


全部12新assets；source macro，重複影格用last copy投回原timestamps，整個query影格排除；每source sample count在CSV內。這些condition mean是secondary描述，不把每個條件的差異都當確認性主張。

| Prespecified primary contrast | Moving union effect (pp) | Family-adjusted 97.5% CI (pp) | Sources |
| --- | --- | --- | --- |
| texture effect | +10.97 | [+5.15, +17.14] | 12 |
| repeat effect | -0.94 | [-5.45, +3.04] | 12 |


人工紋理支持此合成條件的候選覆蓋增加，不保證真實材料身分或transfer；重複影格沒有新增物理觀察，也同时改compute和memory時間跨度，不是純FPS。


次要描述：uniform1→uniform3，TAPNext++ moving PCK4為5.60→0.74%，Track-On-R為9.53→12.10%；不同模型方向不一致。兩候選聯集13.50→12.56%的primary區間跨0，不能推成所有模型都無效。Texture1聯集24.47%，texture3為13.65%；紋理收益呈更新條件依賴，尚未隔離state／memory原因。


## 完成狀態與可重現性

| Batch | Complete / planned |
| --- | --- |
| 原四基線 | 288/288 |
| 原初始化／oracle | 188/188 |
| 校正VR基線 | 40/40 |
| 校正VR對照 | 36/36 |
| CNN verifier | 72/72 |
| DINOv3公開smoke | 6/6 |
| DINOv3公開擴展 | 138/138 |
| DINOv3原六片 | 12/12 |
| 材料對照開發 | 12/12 |
| 新材料對照 | 96/96 |


來源hash、unrounded數值與分母：[quantitative_results.json](quantitative_results.json)；[六片CSV](six_clip_pck4.csv)、[benchmark CSV](public_benchmark_metrics.csv)、[材料條件CSV](cue_condition_means.csv)。
