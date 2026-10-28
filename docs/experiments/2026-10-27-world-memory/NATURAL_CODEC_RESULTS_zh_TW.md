# 自然場景的 codec 前置診斷：舊 AE 未通過

**2026-10-28更正：原object color gate未通過source self-calibration。** 原始RGB本身的藍色IoU也只有約0.03，灰藍板子被當成繩索，因此以下object IoU與false-positive數字不能直接證明物體重建失敗；原數字仍保留。新版[完整獨立核對與適配結果](NATURAL_CODEC_VALIDATION_zh_TW.md)顯示，固定encoder的decoder適配改善16/16來源的可見繩索RGB誤差。此更正沒有宣稱clean native dynamics或memory通過。

2026-10-27。這裡只做 **current actual RGB → encoder → decoder reconstruction**，每一幀都看當前真實影像，是 privileged diagnostic。沒有執行 dynamics，不能解讀為 world-memory 預測或 encoder 沒有物理資訊。

先前 [V5 rope GT](NATURAL_DEVELOPMENT_zh_TW.md) 已通過可見歷史、隱藏運動／形變與有效重現門檻。接下來先驗證原 simulation AE 能否在新的板子與低推板場景重建影像，避免在 decoder 已有明顯 domain shift 時就比較 memory。

## 設定與事前門檻

- 固定第一個已通過 GT gate 的候選，development seeds 40000／40001／40002，各 160 frames、sampling seed 0；全部保留。
- 使用先前 matched pretrained-adaptation fit 的 checkpoint，但只執行相同的 shared simulation encoder／decoder。這 566 個非 dynamics tensors 已核對與 scratch control 完全相同。
- 每類目標只在 GT area ≥20 pixels 的 frames 平均 color IoU。每個 source 的 object 與 tool IoU 都須 ≥0.6，三個 source 的各類等權 macro 須 ≥0.7。這是 development visual-codec gate，不是物理狀態能力界線。
- GT 完全沒有對應目標的 frames 另列 false-positive pixels；不把雙方皆空的 IoU=1 當追蹤滿分。

程式：[natural_codec.py](../../../scripts/world_memory/natural_codec.py)；[固定設定](../../../configs/world_memory/natural_codec_development_v1.json)。實際 H200 step `6626706.24` COMPLETED，3:08。每個 source 實際執行 encoder 160 次、decoder 480 次、dynamics 0 次；沒有新訓練。

## 結果

| Seed | Object eligible frames | Object color IoU | Tool eligible frames | Tool color IoU |
|---|---:|---:|---:|---:|
| 40000 | 125 | 0.104885 | 138 | 0.034525 |
| 40001 | 124 | 0.137230 | 138 | 0.034821 |
| 40002 | 126 | 0.118331 | 138 | 0.029290 |

三個 sources 都未通過 gate。GT object 不可見的 frames 上，prediction 的藍色閾值 false positives 平均約 316–319 pixels；因此不能只以整張畫面大部分背景重建合理，就認定物體／工具重建足夠。

人工檢視：繩子與推板的部分幾何仍可辨識，但工具橘色與板子邊緣有明顯色偏，rope 的重現區域也會變成紫色。Color IoU 對這些色偏敏感，**低分不等於 encoder 已完全丟失位置資訊**；目前只支持「這套舊 codec 沒有通過預先定義的新場景視覺重建門檻」。它不是 memory capacity 的負結果。

## 全部影片與稽核

左邊是當前實際 board-on RGB，右邊是 AE reconstruction，兩邊都不是 native future forecast。

- [Seed40000](natural_codec_v1/media/seed40000.mp4)
- [Seed40001](natural_codec_v1/media/seed40001.mp4)
- [Seed40002](natural_codec_v1/media/seed40002.mp4)
- [Summary CSV](natural_codec_v1/summary.csv)・[獨立 readback](natural_codec_v1/report.json)・[保存的 primary report](natural_codec_v1/primary_report.json)・[可重現的 audit operator](natural_codec_v1/audit_operator.py)

獨立核對 3,840 個逐幀欄位，包括 GT／predicted area、IoU、eligible flags，另核對 summary、RGB MSE、source／checkpoint／output hashes、操作計數與三支影片各 160 frames 解碼。它驗證數值，不把 visual gate 轉成 latent-state 證明。

下一步需要來源分離的 natural-scene training data，先做 codec 適配並保留獨立來源驗收。可優先考慮只適配 decoder、保持 encoder latent coordinates 不變，避免把新的 latent-coordinate shift 混入 dynamics 比較；若使用 joint encoder／decoder 適配，必須另列為不同設定。尚未宣稱完成該適配或 clean-native dynamics 驗收。
