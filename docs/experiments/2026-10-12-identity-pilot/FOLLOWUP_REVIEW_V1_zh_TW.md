# 擦桌子後續移動：人工密集覆核結果

更新：第二段也已完成，見[兩段覆核結果](FOLLOWUP_REVIEW_V2_zh_TW.md)。以下保留當時第一段結果。

使用使用者新增標註，重新評分 Slurm 6227579 的凍結長程輸出；**没有新增推論或重新初始化**。Oracle 仍只在第120幀給過一次人工位置。

本次只確認第138–198幀。第282–306幀仍全部未標註，沒有納入。材料身分沿用 through_thickness：忽略厚度的同一材料位置。

## 標註與計分

- 138–168：31幀可見。
- 169–171：3幀 ambiguous。
- 172–186：15幀遮擋。
- 187–192：6幀 ambiguous。
- 193–198：6幀可見。

位置分母為37個可見影格；可見性分母為52（37可見+15遮擋）；9個ambiguous均排除。沒有內插位置，也不把不可見預測從位置分母移除。所有條件37/37位置有限，無缺失。

| 模型／條件 | PCK@4 | 平均位置誤差 EPE256 | 可見卻預測不可見 | 遮擋卻預測可見 |
|---|---:|---:|---:|---:|
| AllTracker 原追蹤 | 0/37（0%） | 20.81 | 37/37 | 0/15 |
| AllTracker 第120幀重新初始化 | 22/37（59.5%） | 6.45 | 9/37 | 0/15 |
| CoTracker3 原追蹤 | 0/37（0%） | 25.26 | 37/37 | 0/15 |
| CoTracker3 第120幀重新初始化 | 16/37（43.2%） | 10.71 | 13/37 | 0/15 |
| 永遠停在第120幀位置、永遠可見 | 0/37（0%） | 80.15 | 0/37 | 15/15 |

PCK@4採兩軸各縮放至256後距離嚴格小於4；EPE256是同一尺度的平均歐氏位置誤差。這些不是原影像像素，也不是獨立實驗成功率。

## 時間順序比總分更有意義

Oracle AllTracker在138–159幀追準，共22幀；CoTracker3在138–153幀追準，共16幀。兩者在其餘已覆核可見幀都未通過4像素門檻。因此遮擋之前便出現定位誤差，不能把整個失敗歸因於遮擋後記憶。

在使用者標為遮擋後、193–198重新可見的6幀，兩者皆0/6追準。187–192為ambiguous，不能指定精確物理再現時刻或恢復延遲。

對照完全不動的位置分數0%，現在可以確認oracle確實曾跟上一段移動；但並沒有維持全段，更沒有在這段後面的可見影格找回位置。這仍是人工提供初始位置的診斷，不能當成自動恢復方法。

## 解讀限制與下一步

這份結果與先前「後段15個v0可見樣本的20%」採不同的標註版本、取樣密度和時間範圍，不能把59.5%／43.2%解讀為模型又有改善。模型輸出完全相同；此處只是新覆核後的量測。

一個development影片、一個材料點、一位標註者，不代表跨物體泛化。頁面不顯示模型預測，但標註者先前已看過研究結果摘要，因此不視為獨立完整盲測。模型的原追蹤與oracle仍有歷史與query數量差異。

下一步先完成第282–306幀覆核，以觀察更晚的再現與移動。使用同一[標註頁](../../../results/material_identity_followup_20261012/followup_review.html)，必要時載入原followup_review.json，再選第二段；第一段無須重標。

## 可重現性

- [分數與來源雜湊](followup_review_v1_comparison.json)
- [逐幀數據](followup_review_v1_per_frame.csv)
- [誤差圖（本地）](../../../results/material_identity_followup_scored_v1/comparison.png)
- `scripts/score_followup_review.py` 核對父覆核、prepared RGB、映射、baseline及oracle預測雜湊，僅處理confirmed區間。

```sh
.venv/bin/python scripts/score_followup_review.py \
  --pack results/material_identity_followup_20261012/pack.json \
  --review results/material_identity_followup_20261012/followup_review.json \
  --campaign results/material_identity_oracle_full_v1/campaign.json \
  --output results/material_identity_followup_scored_v1
```

輸出目錄已存在時拒絕覆蓋；新的覆核版本應使用新的輸出目錄。
