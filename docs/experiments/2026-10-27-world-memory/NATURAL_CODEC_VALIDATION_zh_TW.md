# 自然場景 codec 收尾：重建改善，以及藍色 IoU 的校準錯誤

更新：2026-10-28。**已完成原有訓練／驗證的獨立核對，這輪沒有新訓練或模型推論。** 這裡只研究「當前真實RGB → encoder → decoder」；不是未來影像預測，也不是 world memory 測試。

## 1. 先說更正：低藍色 IoU 不代表繩子重建失敗

先前報告看到 adapted object IoU 比 baseline 低，因而把它列為沒有通過 codec gate。現在發現：**完全未經模型的原始 GT RGB 自己，經同一個藍色讀出器，也只有0.0309 IoU。** 原因是灰藍色遮擋板符合「B−R>0.10且B−G>0.08」，也被當成藍色繩子。

原始數字的計算可以正確重現，但作為品質門檻的讀出器沒有有效校準。它甚至可能偏好把板子重建成錯誤顏色的模型。因此撤回「adapted object IoU下降，表示繩子重建變差」的解讀；保留原始數字、原始False gate及程式版本，不刪掉負結果，也不事後把另一個指標當成原門檻通過。

![只用原始影像就能看出的讀出錯誤](natural_codec_validation_v1/source_blue_readout_failure.png)

圖中沒有模型預測：第二欄是MuJoCo真實geometry mask，第三欄是舊藍色讀出，紅色是錯讀成繩子的背景。16個來源平均每幀真正可見繩索約80.3 pixels，而原始RGB讀出有約3,099.3個false-positive pixels。這裡是像素數，並非失敗率。

另外重新檢查先前40000–40002三個開發來源，其原始RGB自我IoU也只有約0.0300／0.0304／0.0301。這項校準問題同樣影響舊自然場景的object gate；[原始碼與數字](natural_codec_v1/report.json)保留，[新增校準](natural_codec_validation_v1/earlier_development_source_calibration.json)另存。

## 2. 做過什麼訓練？哪些模型？

| 項目 | 實際設定 |
|---|---|
| Baseline | 官方rope AE warm-start後，先前在自建模擬資料適配過500updates的shared AE；不是未修改的官方released權重 |
| Adapted | 從同一AE再做decoder-only適配；encoder及其buffers固定 |
| 訓練 | 64個physical sources，seeds42000–42063，每來源160frames；只讀實際board-on RGB |
| 驗證 | 16個不參與optimizer的sources，seeds43000–43015，每來源160frames，共2560張RGB |
| 訓練設定 | Stage1 loss＋凍結encoder；3000updates、batch8、seed0、LR1e−4、warmup100、BF16mixed、mathSDPA |
| 驗證設定 | FP32、TF32off、samplingseed0、每張影像3次decoder呼叫；沒有dynamics呼叫 |
| 物理場景 | 自建MuJoCo rope＋固定被動遮擋板＋低pusher；單一窄場景family，128×128，約10Hz |

輸入沒有未來GT、board-off oracle、segmentation、depth或材料點答案。64train／16val在模型結果前固定，RGB fingerprints已檢查不重複；但是場景family很窄，不能當作跨物體／跨環境泛化。

這不是官方完整三階段訓練重現：官方Stage3另有latent noise0.02與LR倍率0.1，本次使用既有Stage1 loss、robust_latent=False、LR1e−4並凍結encoder。[原先登記的設計](NATURAL_CODEC_ADAPTATION_zh_TW.md)不變。[設定](../../../configs/world_memory/natural_codec_adaptation_v1.json)與[訓練碼](../../../scripts/world_memory/training.py)可對照。

Stage1 checkpoint內的dynamics沒有接受本次訓練，不能拿它當作新的WM baseline。這些圖像是簡單模擬場景的重建，不能宣稱已重現官方實拍的photorealistic生成品質。

## 3. 假說與對照

假說：若現有encoder對當前可見影像保留足夠資訊，固定encoder而只更新decoder，應能改善不同物理來源的RGB重建。對照固定source RGB、sampling noise、encoder輸出、normalization與decoder推論設定。

獨立核對確認10個encoder state tensors相同、全部2560張圖的encoder latents逐值相同，488個decoder tensors改變。兩模型有效algorithm config僅有training_stage記帳欄位不同；codec的render helper與_forward不依該欄位分支。圖像normalization另有[獨立state比較](natural_codec_validation_v1/observation_normalizer_proof.json)。這能支持本設定下decoder適配對重建的改善；不說明未見物體的hidden state或material identity。

## 4. 指標如何定義？

**原始color IoU**：先對RGB做固定藍色／橘色規則讀出，再與真實geometry segmentation比較，intersection／union；只在對應GT面積≥20pixels的影格平均，每source先平均再做source macro。GT不存在的影格另外報false-positive pixels。舊藍色讀出未校準，所以保留作錯誤診斷；橘色讀出的source self-IoU約0.837，不能把兩者一概當成同樣失效。

**全圖RGB MSE**：`mean(((float(prediction)-float(reference))/255)^2)`，先轉浮點數再相減，對全部像素、RGB channels與影格平均。原始lossless uint8 arrays評分，非壓縮影片像素。

**可見物體／工具區域RGB MSE**：使用僅供evaluator的真實geometry mask，在GT面積≥20pixels的每一幀，先平均該mask內所有pixels與channels，再對eligible frames等權平均，最後對16個sources等權平均。這是新增的**事後photometric診斷**，不是新的已登記品質pass gate。遮擋到沒有足夠可見像素時不具備這個量測分母；不能拿它測hidden-state或3D位置。

全圖背景占比很大，所以必須同時看物體區域；這仍是像素誤差，不能單獨證明形狀、材料點或動作因果正確。原始模型輸出完整保存，沒有只挑看起來好的幀計分。

## 5. 全部16來源的結果

下表是source macro；RGB MSE乘1000方便閱讀，越低越好。原始IoU則只是展示校準失效，不能按它排序影像品質。

| 指標 | Baseline AE | Decoder-adapted AE | Baseline／adapted |
| 全圖RGB MSE ×1000 | 4.547246 | 0.180115 | 25.25× |
| 可見繩索區域RGB MSE ×1000 | 60.011233 | 2.448006 | 24.51× |
| 可見工具區域RGB MSE ×1000 | 95.995760 | 0.504956 | 190.11× |

原始藍色IoU：GT自我校準0.030864、baseline0.118340、adapted0.043632。**畫面最正確的原始RGB反而得最低分**，說明這個讀出器不能作此場景的品質gate。可見繩索區域RGB MSE在16/16sources都改善；沒有把某些來源排除後才報平均。

![校準問題與重建誤差](natural_codec_validation_v1/source_calibration_and_rgb_errors.png)

| Seed | 原始GT藍色IoU | Baseline物體RGB MSE×1000 | Adapted物體RGB MSE×1000 | Eligible object frames |
|---|---:|---:|---:|---:|
| 43000 | 0.02968 | 60.1162 | 2.4468 | 126 |
| 43001 | 0.03013 | 61.8294 | 2.0573 | 124 |
| 43002 | 0.03035 | 57.9244 | 2.4148 | 126 |
| 43003 | 0.02987 | 62.0082 | 2.5583 | 126 |
| 43004 | 0.02945 | 62.0109 | 2.5898 | 127 |
| 43005 | 0.03652 | 58.3456 | 2.4695 | 126 |
| 43006 | 0.03554 | 58.6255 | 2.2254 | 126 |
| 43007 | 0.03025 | 61.4100 | 2.5843 | 124 |
| 43008 | 0.03053 | 58.5852 | 2.5926 | 123 |
| 43009 | 0.03028 | 59.3374 | 2.7831 | 124 |
| 43010 | 0.03041 | 59.2030 | 2.3195 | 126 |
| 43011 | 0.03033 | 58.5311 | 2.5199 | 125 |
| 43012 | 0.03017 | 62.0341 | 2.1513 | 124 |
| 43013 | 0.03035 | 61.0701 | 2.5185 | 123 |
| 43014 | 0.03006 | 58.2438 | 2.4718 | 126 |
| 43015 | 0.02990 | 60.9050 | 2.4650 | 125 |

完整[48列source／method CSV](natural_codec_validation_v1/summary.csv)包含source、baseline、adapted三者與所有新診斷，不把48列當作48個獨立來源。

## 6. 看影片與圖

展示採固定的第一／中間／最後來源；全部16來源均納入數值。這是事後診斷的展示選擇，不把它冒稱預先登記的主要endpoint。每個影片左邊是當前GT，右邊是當前AE reconstruction，**不是未來預測**。同一seed的baseline與adapted使用相同source sequence。

| Seed | Baseline影片 | Decoder-adapted影片 | 同幀三者對照 |
|---|---|---|---|
| 43000 | [影片](natural_codec_validation_v1/media/seed43000_baseline.mp4) | [影片](natural_codec_validation_v1/media/seed43000_decoder_only.mp4) | [圖](natural_codec_validation_v1/seed43000_codec.png) |
| 43007 | [影片](natural_codec_validation_v1/media/seed43007_baseline.mp4) | [影片](natural_codec_validation_v1/media/seed43007_decoder_only.mp4) | [圖](natural_codec_validation_v1/seed43007_codec.png) |
| 43015 | [影片](natural_codec_validation_v1/media/seed43015_baseline.mp4) | [影片](natural_codec_validation_v1/media/seed43015_decoder_only.mp4) | [圖](natural_codec_validation_v1/seed43015_codec.png) |

人工觀察：baseline將橘色工具與板子邊緣重建成紫／灰色；適配後更接近原始RGB，藍色繩索的可見彎曲也更容易辨識。這是定性觀察，不是主觀成功率。圖以nearest-neighbor等比例放大，沒有enhancement、插值未來GT或更換輸出。影片是原先已完成的同一批160frames，public路徑與原路徑採完全相同bytes。

## 7. 到底能主張什麼？

**可以主張**：這次固定encoder的decoder適配，在這16個未參與fit、但與train同窄場景family的來源上，降低當前影像的全圖／可見繩索／可見工具RGB誤差。Encoder座標未改，改善不是由換encoder造成。原始藍色readout沒有通過最基本的source self-calibration，不足以判斷codec品質。

**不能主張**：不能說已通過原始整體codec gate、修好clean native dynamics、恢復hidden state、保留材料身分，或任何memory方法有效。新增ROI診斷是在看過這批資料後做的，不是預先登記的confirmatory endpoint。若要重新訂正式gate，須先在development校準、凍結指標與閾值，再使用新預留來源驗證；本輪不為了過關調藍色閾值。

先前官方pretrained PushT的RGB MSE／partial-full核對不受這個藍色板子問題影響；舊E4／E5物理座標probe也不能因這個image-readout錯誤就全部推翻。反過來，影像重建改善也不能替代world-model記憶研究的驗收。

## 8. 實際完成、失敗與可重現性

- 原fit：H100 `6626698.24`，實際checkpoint global_step=3000，training_curve最後一點=3000；encoder固定，沒有dynamics訓練。
- 原validation：`6637070`／`.batch`，Slurm COMPLETED0:0。Baseline與adapted各16來源，encoder各160次／decoder各480次，dynamics0。
- 新CPU獨立readback：`6636604.5`，重算全部32case原始IoU與MSE，2560 latent frames完全相同，32影片共5120frames完整解碼；這輪model forwards=0。
- 原producer的`decoder_fit_job.json`仍寫running是舊supervisor紀錄；[另存的reconciliation](natural_codec_validation_v1/fit_registry_reconciliation.json)依實際Slurm、checkpoint與curve證明fit完成，未覆寫舊紀錄。
- 新auditor第一次錯誤要求positive attention counter，已保留該失敗；IWSAdapter這組named attention hooks全在dynamics，codec-only實際不應觸發。修正為驗證encoder／decoder forwards與零dynamics；decoder內部attention不由這個counter單獨量測，沒有把counter=0誤稱為decoder未運作。
- [獨立報告](natural_codec_validation_v1/report.json)・[保留的原始producer報告](natural_codec_validation_v1/primary_report.json)・[fit status](natural_codec_validation_v1/fit_status.json)・[設定等價檢查](natural_codec_validation_v1/configuration_equivalence.json)・[影片hash](natural_codec_validation_v1/media_manifest.json)・[可重現readback程式](../../../scripts/world_memory/natural_codec_audit.py)

原始report／scores／arrays／checkpoint／失敗attempts均保留。從零訓練的新survey線仍等待你的確認，沒有因此啟動新資料收集或訓練。


[兩頁英文補充投影片](../../../results/weekly_progress_20261028_codec_addendum/Codec_Calibration_Update_EN.pptx) · [逐頁繁體中文講稿](../../presentations/weekly_20261027/addenda/20261028-codec/SPEAKER_NOTES_zh_TW.md)。V6主簡報與最後兩頁個人demo頁保持原樣；本次以小型addendum避免複製整份PPTX。
