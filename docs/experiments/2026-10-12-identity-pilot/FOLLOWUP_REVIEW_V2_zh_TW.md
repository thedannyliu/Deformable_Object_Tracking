# 擦桌子兩段密集覆核完成

使用者提供 `followup_review (2).json`，兩段皆confirmed。第一段138–198的標註與v1逐列相同、分數完全一致；第二段282–306新增25個visible標註。仍使用Slurm6227579的凍結長程輸出，只有第120幀一次privileged requery，沒有新的GPU推論或再次提供位置。

## 第二段282–306

所有條件都在相同25個可見GT影格計分，25/25位置有限、無缺失。PCK@4採每軸縮放至256後距離嚴格小於4，包含模型標為不可見的座標。

| 模型／條件 | 位置追準 PCK@4 | EPE256 | 可見卻判不可見 | 位置追準且預測可見 |
|---|---:|---:|---:|---:|
| AllTracker 原追蹤 | 0/25（0%） | 10.19 | 25/25 | 0/25 |
| AllTracker 第120幀重新初始化 | 0/25（0%） | 20.05 | 25/25 | 0/25 |
| CoTracker3 原追蹤 | 0/25（0%） | 23.55 | 25/25 | 0/25 |
| CoTracker3 第120幀重新初始化 | 4/25（16%） | 20.98 | 25/25 | 0/25 |
| 固定第120幀座標、永遠預測可見 | 0/25（0%） | 75.54 | 0/25 | 0/25 |

CoTracker3 oracle在283、284、287、288幀的座標低於4像素門檻，但仍預測不可見。這不能視為穩定的材料身分恢復。AllTracker oracle的後段平均誤差甚至高於原追蹤，不能宣稱重新初始化對所有後續時間都有利。

## 兩段放在一起看

| 人工覆核區間 | AllTracker oracle位置追準 | CoTracker3 oracle位置追準 |
|---|---:|---:|
| 138–198：37可見、15遮擋、9ambiguous | 22/37（59.5%） | 16/37（43.2%） |
| 其中193–198再可見的6幀 | 0/6 | 0/6 |
| 282–306：25可見 | 0/25 | 4/25（皆預測不可見） |

證據支持：給定正確位置後能跟上一段運動，但後續定位與可見性恢復仍失敗。不能只改善visibility閾值就聲稱已解決：後段大多數原始座標本身也不準。

未標註的199–281區间不能插值補成軌跡；第一段187–192也為ambiguous，不能据此宣稱確切的再現時間、恢復延遲或整段連續失追。這是同一影片／同一點／同一標註者的development證據，歷史與query數量仍是混淆因素；標註頁無預測覆蓋，但標註者已看過前輪結果摘要。

## 下一個研究問題

下一步應區分「後段可見時，重新取得正確位置後仍能不能跟上」和「模型能否自行找回該位置」。可以在已覆核的282幀做另一個明確標示的oracle診斷，與第120幀開始持續追蹤的版本比較，同樣排除給答案的當幀、使用283–306的既有標註。此處僅記錄建議，尚未提交新推論；不能將額外人工reset混入原條件。

## 證據與驗證

- [分數與來源雜湊](followup_review_v2_comparison.json)
- [逐幀數據](followup_review_v2_per_frame.csv)
- [兩段誤差圖（本地）](../../../results/material_identity_followup_scored_v2/comparison.png)
- 驗證兩段完整性、source mapping、身分定義、prepared RGB雜湊及凍結預測來源；另從逐幀CSV獨立重算正確數、分母及平均誤差，確認第一段與v1完全一致。

```sh
.venv/bin/python scripts/score_followup_review.py \
  --pack results/material_identity_followup_20261012/pack.json \
  --review 'results/material_identity_followup_20261012/followup_review (2).json' \
  --campaign results/material_identity_oracle_full_v1/campaign.json \
  --output results/material_identity_followup_scored_v2
```
