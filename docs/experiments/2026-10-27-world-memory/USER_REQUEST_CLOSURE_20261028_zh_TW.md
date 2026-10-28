# 舊實驗收尾：環境、官方權重、partial／full

2026-10-28。這份文件對應「先完成 survey，確認後再從零訓練；先收尾舊實驗」的要求。**官方實拍 PushT 六組遮擋診斷已完成驗證；整體 E0–E6 與自然遮擋 memory 研究尚未全部完成。**

**後續執行：**[E6 既有評估續跑](E6_RECOVERY_20261028_zh_TW.md)的三組producer與獨立numeric readback已完成，各核對1,100 cases。前兩組只增加1,798個缺漏cases；rope seed2 slots再增加1,100，累積dated＋incremental驗證 **17,600／19,800**。最後rigid seed2 GRU／slots共2,200已核對輸入，但fresh容量檢查缺約7.38GiB，尚未提交GPU。這些沿用既有fit，沒有啟動待確認的新訓練線。

**本次新增收尾：**[完整200來源validation reference QA](LEGACY_VALIDATION_REFERENCE_QA_zh_TW.md)通過40,000幀幾何與320,000-ray交點比對，獨立重算全部1,800個eligibility條件。L18有可評分點的rigid來源45→100／100、rope35→42／100；rope contact仍0／33。這是舊評分分母的診斷，沒有改GT／分數或宣稱memory改善。

**相同規則的held-out核對：**[200test來源reference QA](LEGACY_HELDOUT_REFERENCE_QA_zh_TW.md)亦完成，沒有讀取模型預測或重選門檻；L18有eligible點的rigid來源49→100／100、rope30→41／100。這補上舊test資料域的技術適用性，仍未採用新GT或重評分；不等於模型test能力通過。

| 要求 | 已查核的內容 | 範圍與尚缺項目 |
|---|---|---|
| 1. 環境正確 | 官方固定 commit、實拍 camera1 資料及其 crop／resize、原始時間、官方 FK 轉換的 4D robot 條件、官方 Hydra/checkpoint；完整 attention 執行 | 驗證的是該官方**實拍資料域的推論介面**。沒有將自建 MuJoCo 場景稱為官方環境；官方 gym-aloha submodule 尚未完整建立，不能說官方模擬環境已 ready |
| 2. 官方 pretrained weight | `pusht_cam1/checkpoints/best.ckpt` 載入 E／D／dynamics／normalizer；所有參數與 buffers 在推論前後 digest 一致，沒有 fine-tuning | 舊自建 rope／rigid 有 scratch 與 pretrained-init + FT；後者不是凍結官方模型。Decoder-only adaptation 也另列，不與本次混稱 |
| 3. Partial 與 full 分開 | 兩個 development sources，各跑 clean／partial／full，共六組；相同來源、actions、seed、checkpoint，只有觀測 RGB 的 ROI 不同 | f40–63 合成定時黑塊。Partial 保留 T 的一部分；full 在兩來源各 24 幀均涵蓋全部可見 T-color proxy，另逐幀檢視。這不是物理橋，也不是精確人工 segmentation GT |

完整設定、checkpoint／code hashes、因果順序、ROI、指標、結果與八支影片都在 [官方 pretrained PushT 收尾報告](PUSHT_PRETRAINED_OCCLUSION_V2_zh_TW.md)。[影片播放頁](pusht_pretrained_occlusion_v2/index.html)可同時看兩來源與三種條件。

## 目前能支持什麼？

四個 partial／full 條件在匹配的 ROI 外 forecast MSE 均高於 clean control，比率為 1.63–6.46×；不經 dynamics、直接重建當下影像的 AE 也有 2.63–8.72× 的增幅。證據支持「合成遮擋會影響官方模型的影像處理／預測，且失真不只位於黑塊內」。**不能把這些失真單獨歸因於 memory。**

每步先保存 prediction(t)，再 encode observation(t)。f64 移除黑塊未預先通知模型；f65 才是讀過清楚 RGB64 後的第一個預測。f73 起九張觀測 history 全乾淨，paired predictions 與 clean 逐 bit 相同，這是介面 washout，不是模型自主恢復長期記憶的證據。

自然遮擋的舊資料也已補做 [visibility／MSAA 校準](NATURAL_VISIBILITY_CALIBRATION_zh_TW.md)、[legacy geometry phase 查核](LEGACY_REFERENCE_ALIGNMENT_zh_TW.md)、[codec 指標校準](NATURAL_CODEC_VALIDATION_zh_TW.md)與 [cloth 可識別性分析](CLOTH_IDENTIFIABILITY_zh_TW.md)。原始 GT、失敗 gate、模型分數與影片保留；校準診斷沒有被用來把原來失敗改成通過。

## 哪些還不能說完成？

- E6已有18個fit artifacts；三組新增full readbacks共重算3,300 cases，其中402個舊cases不重複計數，新增2,898。累積dated＋incremental驗證為 **17,600／19,800**，尚有2,200未提交（capacity gate未通過）；原14,702-case census保留為歷史快照，也沒有重新驗證全體舊arrays。這不是完整E6／H3或clean-quality驗收。
- 自然遮擋下具有合格 clean dynamics 的 baseline、完整 history ablation，以及 learned cloth history／memory swap 尚未完成。
- 現有 slots 候選不等於已實作完整 material-point position／velocity／feature／confidence memory。
- 兩個 PushT 來源是 development sources，不代表新 held-out test 或對所有任務的泛化。

逐項狀態見 [驗收 ledger](ACCEPTANCE_LEDGER_20261028_zh_TW.md)。上述缺口保留在原研究範圍，沒有改寫為已完成。

## 下一步的確認材料

[從零訓練完整 survey](IWS_FROM_SCRATCH_SURVEY_zh_TW.md)涵蓋官方架構／訓練 stages、替代方法、公開資料來源、環境缺口、資料切分、品質驗收、W&B 紀錄與儲存預算。目前維持**待你確認**；沒有啟動該新線的下載、安裝、資料收集、訓練或 W&B 上傳。

[儲存空間收尾](STORAGE_CLOSURE_20261028_zh_TW.md)記錄安全清理後約 18.96 GiB scratch 可用的當時 quota；仍不足 survey 所列 60–80 GiB 的工作預算，不能直接啟動完整訓練。

已核對的內容整合於[V10英文簡報與51頁中文講稿](../../presentations/weekly_20261027/v10/README.md)，涵蓋17,600-case進度及完整validation／held-out reference QA。最新程式測試為 **177 passed、2 skipped**；原生Office播放未在本機驗證。歷史版本與其當時的驗證範圍保留。
