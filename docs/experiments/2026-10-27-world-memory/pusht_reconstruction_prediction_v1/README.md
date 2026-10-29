# PushT：乾淨 → 遮擋 → 乾淨，Forecast 與 AE 同步對照

[完整播放頁](index.html)。使用定時遮擋v2的既有官方pretrained推論／AE arrays；沒有重新跑模型、訓練、改權重或新增實驗指標。固定黑條過橋v1是另一組設定。

| 來源 | Partial | Full | Clean control |
|---|---|---|---|
| Episode4 | [影片](episode4_partial.mp4) | [影片](episode4_full.mp4) | [影片](episode4_clean.mp4) |
| Episode2 | [影片](episode2_partial.mp4) | [影片](episode2_full.mp4) | [影片](episode2_clean.mp4) |

由左至右保留原四欄，再新增第五欄：**過去最多9張RGB → Forecast(t) → Clean GT(t) → Observation(t)，預測後才讀入 → Current AE(t)，直接重建當下Observation**。

Forecast的機器人條件包含當步記錄的4D工具位置；沒有當下RGB或T的GT pose。AE看得到當下Observation，是privileged診斷，與Forecast不是相同資訊的公平預測排名。

Partial／full都只在source f40–63有黑塊；clean對照整段不加黑塊。f40 forecast仍使用乾淨歷史；f64觀測恢復乾淨，但forecast只看過f55–63；f65才是讀過清楚RGB64後的第一個預測；f73使用的RGB64–72九張歷史都乾淨。遮擋前資訊從f49起已不在此H9觀測bank內；f73等於clean是介面washout，並非長期物體記憶的證據。

影片source f1–199（Episode4）／f1–95（Episode2），10FPS；f0為AE初始化而省略。每個原始128×128主畫面以nearest-neighbor放大3倍；history縮圖頂部frame labels是顯示註記。沒有生成畫質提升。MP4採H264播放壓縮，定量結果仍以原始arrays為準；PNG關鍵畫面為無損canvas。

[Full f40：遮擋開始](episode4_full_f40.png) · [Full f64：AE已看到清楚RGB，Forecast尚未看到](episode4_full_f64.png) · [Full f65：第一張清楚觀測已進history](episode4_full_f65.png) · [Full f73：history全乾淨](episode4_full_f73.png)

[原實驗與指標](../PUSHT_PRETRAINED_OCCLUSION_V2_zh_TW.md) · [新影片來源／render報告](report.json) · [獨立核對](VERIFICATION.json) · [原樣renderer](render_operator.txt) · [核對與播放頁產生程式](verify_publish_operator.txt)。這次只新增顯示素材，原實驗、影片、GT與分數均保留。
