# 官方 pretrained PushT：clean／partial／full 收尾驗證

2026-10-28。**六組推論、獨立readback與八支影片完整解碼均已完成。** GPU job `6638957` 在A100執行6分30秒，Slurm `COMPLETED 0:0`；沒有新訓練。

這次的「環境正確」指：沿用官方**實拍 PushT**資料、camera1、原始時序與四維robot條件，搭配該任務的官方 released checkpoint；不是宣稱已建立或重播官方 MuJoCo 環境。既有自建 MuJoCo／decoder-adapted 模型是另一條實驗，不能混入本次官方 pretrained 的結論。

## 模型與輸入

- 模型：`checkpoints/iws/pusht_cam1/checkpoints/best.ckpt` 及同目錄官方 Hydra config；encoder／dynamics／decoder／normalizer全部由此checkpoint載入，沒有新訓練或fine-tuning。
- 官方程式commit：`3ba69b41d070d7a56e79c287da5b24a7d90742aa`；adapter拒絕該checkout的tracked修改。
- 真實來源：官方mini-val episode4（200幀）及episode2（前96幀），皆為已看過的development sources，不是新held-out test。
- RGB：camera_1_color，中心crop至正方形後INTER_AREA縮為128×128，沿用已驗證的half-pixel座標轉換；來源frame IDs／timestamps與hash保留。
- Action：原始錄影時間點量測joint positions，使用官方FK／conversion計算4D機器人平面座標；不是直接使用raw command，也不包含T的GT pose。
- 時間：最多9幀past latents，stride1；先預測t、保存原始prediction，再讀取實際observation(t)。P1是新增的觀測更新介面；官方native方式只讀真實frame0，既有[native影片](pusht_partial_v1/episode4_native_clean.mp4)另作參考。
- 推論：float32，TF32關閉，完整MATH SDPA；seed0，每frame/channel固定random stream；紀錄真實encoder/dynamics/decoder/attention操作次數。

## 遮擋是怎麼做的？

三條件使用完全相同source frames、actions、seed與checkpoint。只在**source frames40–63**將預先固定的矩形RGB改成黑色，frame64起移除。它是**合成定時影像遮擋**，不是物理橋；沒有改變T或機器人的運動。

| 來源 | partial ROI `[x0,y0,x1,y1)` | full ROI | partial proxy覆蓋／遮擋期間 | full proxy覆蓋 |
|---|---|---|---|---|
| episode4 | `[42,50,89,56)` | `[42,27,89,87)` | 11.8–25.4% | 24/24幀均100% |
| episode2 | `[41,28,96,34)` | `[41,9,96,57)` | 13.1–21.7% | 24/24幀均100% |

覆蓋由source-only HSV／連通元件／保守dilation的T-color proxy檢查，再逐幀檢視全部48個source/partial/full組合。**這不是人工逐像素GT mask**。Full ROI明確罩住整個可見T；也會遮住部分機器手臂／背景，不能聲稱只改了T。partial仍留下T的一部分。ROI固定後才跑模型，並非每幀追蹤模型輸出去調遮擋。

先前固定橫條v1的最大覆蓋不足99%，不能稱full。原片T的移動幅度也不足以讓固定橋同時具有長段乾淨前史、完整遮擋與乾淨後史；v2用定時出現／移除來明確建立這三個區段，不能冒稱T完整穿過了固定橋。

## 時間線與必要對照

```text
f0…………f39       f40…………f63             f64…………f72       f73 onward
clean history    partial/full觀測         重新看見T            9張history已全乾淨
                 predict40仍是clean        predict64尚未讀RGB64  paired prediction須=clean
                 predict41開始受影響       先保存再注入RGB64
```

prediction49的9張RGBhistory已全來自遮擋區間，pre-occlusion RGB由介面移除。若該段失敗，不能說模型「忘記」了它仍可存取的前史。若要回答memory問題，需要另做history／persistent-memory介入。

每條件另算**current-image AE**：在prediction(t)保存後，以當下observation(t)做重建，不經dynamics。它有當下RGB，屬privileged診斷，不能與next-frame forecast並列稱公平預測模型；但能檢查遮擋失真是否在codec本身就已存在。

## 已通過的驗收與指標

1. 實際Slurm COMPLETED0:0；每個case都有完整輸出、source/config/checkpoint/code hashes，且所有attention均執行。
2. 推論前後E/D/dynamics/normalizer**全部參數與buffers**digest相同。
3. 確認observation(t)在prediction(t)保存後才encode；case間prediction0–40、73至片尾均須與clean**逐bit相同**，predicted float32 latents也檢查。
4. 對所有frame、actions、timestamps及當下mask做獨立readback，影片完整解碼；所有case／失敗保留。
5. RGB採`clip(float32*255,0,255).astype(uint8)`保存及評分；MSE為`mean((pred_uint8/255-reference_uint8/255)^2)`。這個明確量化協定與舊v1 float輸出不同，不合併舊數字。
6. 分別報告遮擋前、受影響的遮擋期、第一張reappearance（f64）、洗出前f64–72、洗出後f73起；f0是AE初始化，不計入forecast。
7. 在同一ROI及frame集合比較clean／masked prediction及current-image AE；全畫面、ROI外與source T proxy區分開，沒有材料點／3D精度宣稱。

為節省scratch，clean保存完整uint8RGB／float32latents；partial/full採逐幀**無損差分**，存所有不同幀及baselinehash。若預期因果區間外出現不同，直接失敗，不能丟掉差異。重建後每個array須完全相等；沒有量化latent、刪除失敗或改寫舊結果。

## 目前可核對的程式與狀態

- [固定設定](../../../configs/world_memory/pusht_pretrained_occlusion_v2.json)
- [獨立推論與無損儲存入口](../../../scripts/world_memory/pretrained_occlusion.py)
- [原有官方權重adapter](../../../scripts/world_memory/iws.py)
- [真實來源與FK轉換](../../../scripts/world_memory/data.py)
- [因果邊界／無損重建測試](../../../tests/world_memory/test_pretrained_occlusion.py)
- 全專案測試：146 passed、2 skipped；獨立報告另核對1,810個temporal-frame／causal-equality項目，八支影片全部完整解碼。
- 從零訓練仍是[survey／待你確認的計畫](IWS_FROM_SCRATCH_SURVEY_zh_TW.md)，本輪不訓練。


## 實際結果：先看影片

影片四欄依序為：**真正使用的過去RGB → 原始預測(t) → 乾淨GT(t) → 預測後才注入的觀測(t)**。沒有在模型輸出貼黑塊，也沒有把GT混進生成畫面。f0的AE初始化未放進六支因果影片；overview另包含f0並標示。

| 來源 | clean | partial | full | 同頁直接看三種預測 |
|---|---|---|---|---|
| Episode4 | [影片](pusht_pretrained_occlusion_v2/episode4_clean_causal.mp4) | [影片](pusht_pretrained_occlusion_v2/episode4_partial_causal.mp4) | [影片](pusht_pretrained_occlusion_v2/episode4_full_causal.mp4) | [overview](pusht_pretrained_occlusion_v2/episode4_all_predictions.mp4) |
| Episode2 | [影片](pusht_pretrained_occlusion_v2/episode2_clean_causal.mp4) | [影片](pusht_pretrained_occlusion_v2/episode2_partial_causal.mp4) | [影片](pusht_pretrained_occlusion_v2/episode2_full_causal.mp4) | [overview](pusht_pretrained_occlusion_v2/episode2_all_predictions.mp4) |

[影片播放頁](pusht_pretrained_occlusion_v2/index.html)・[Episode4全部24幀輸入檢視](pusht_pretrained_occlusion_v2/episode4_source_review.png)・[Episode2全部24幀輸入檢視](pusht_pretrained_occlusion_v2/episode2_source_review.png)

### 遮擋期間，ROI以外也受到影響

下表評估f41–63，排除f40仍未使用遮擋history的forecast。每個比率的分子／分母使用**完全相同的source、frames與ROI外像素**。partial與full的ROI不同，因此不能直接把兩列的ROI外MSE當成相同區域的絕對誤差比較。比率1表示等於該條件對應ROI的clean control。

| 來源／條件 | Forecast ROI外MSE／clean forecast | Current-image AE ROI外MSE／clean AE |
|---|---:|---:|
| Episode4 partial | 1.63× | 3.07× |
| Episode4 full | 6.46× | 8.72× |
| Episode2 partial | 2.07× | 2.63× |
| Episode2 full | 3.39× | 5.99× |

**計算結果：**四個遮擋條件在匹配ROI外的forecast誤差都增加；不經dynamics的AE也增加。這表示codec／輸入分布本身就存在問題，不能把全部失真歸給temporal dynamics或memory。AE與forecast的比率不是可加的誤差分解，也不能由AE比率較大推論dynamics一定更好。

### 移除遮擋後，何時才是真的「看過重現影像」？

**f64的黑塊移除是外部定時事件，沒有把移除訊號或occluder action告訴模型。**prediction64仍只看f55–63的遮擋影像；不能要求它預知黑塊會消失，再用f64大誤差宣稱memory不足。完整報告保留f64，但對觀測後的調整另報**f65**：這時模型已在上一個迴圈讀過清楚的RGB64。

下表為f65全圖RGB MSE×1,000，越低越好；這一幀所有條件的真實觀測都已沒有黑塊，因此分母與評估區域完全相同。

| 來源 | Clean | Partial history | Full history |
|---|---:|---:|---:|
| Episode4 | 0.3054 | 0.3216 | 1.9437 |
| Episode2 | 0.2206 | 0.2484 | 0.5883 |

f65–72的平均MSE，full相對clean為Episode4的1.75×、Episode2的1.59×；partial則約1.002×、0.989×。這是**P1接受新真實觀測後的短期影像預測差異**，不是材料點恢復精度，也不能解讀成模型在未見到物體時正確保留了hidden state。兩個development sources與單一seed不足以作一般化結論。

同一時間，current-image AE從f64起與clean AE完全相同，因為它直接看當下乾淨RGB且不使用歷史。Forecast則還有舊遮擋latents。到f73，九幀history都已替換成乾淨觀測，所有條件的**float32 predicted latents與uint8RGB逐bit等於clean**。這是介面與因果邊界檢查通過；不是模型自己找回被遮擋物體的memory證據。

![RGB誤差時間線](pusht_pretrained_occlusion_v2/rgb_error_timeline.png)

圖中灰底是遮擋觀測區間，虛線f64為外部移除，點線f73為H9完全洗出。圖的全圖clean-reference MSE在遮擋期間也把預期黑塊與原始乾淨影像的差異算入，**因此不能只用紫線高度當成物理預測錯誤**；主要干預敏感度請看上面的匹配ROI外比較，以及看過乾淨RGB後的f65–72。

### 視覺觀察與我們能主張的範圍

人工查看Episode4 full的f52、f64：原始預測出現帶粉紅邊緣的方塊與不合理機械結構；partial的f64仍有可辨識T。這些是定性觀察，沒有轉成主觀成功率。影片沿用128px原始輸出，nearest-neighbor放大，沒有畫質提升或替換生成內容。

這輪可以確認：**官方同任務的released模型、正確實拍camera/action介面、未改動權重的實際推論，已分開測過partial與full合成遮擋**。在這兩來源下，遮擋會影響codec與forecast；full history在看到第一張乾淨觀測後仍有短暫額外誤差。不能據此主張natural occlusion已完成、world-memory容量不足、材料身分丟失、3D物理失敗，或memory架構改善有效。新橋／memory A/B/C依然需要另外的場景、訓練分布與controlled-history實驗。

## 證據與重現

- [完整分階段CSV](pusht_pretrained_occlusion_v2/summary.csv)、[獨立報告與八支影片hash](pusht_pretrained_occlusion_v2/report.json)
- [f65與f65–72補充指標](pusht_pretrained_occlusion_v2/post_observation_metrics.json)
- [固定設定／模型與資料hash](pusht_pretrained_occlusion_v2/manifest.json)、[全部模型state digest前後相同](pusht_pretrained_occlusion_v2/worker.json)
- [實際Slurm提交](pusht_pretrained_occlusion_v2/submission.json)、[quota守護與退出狀態](pusht_pretrained_occlusion_v2/inference_execution.json)
- [獨立readback／影片產生程式](../../../scripts/world_memory/pretrained_occlusion_report.py)

Inference snapshot commit `c8e0fd8`；CPU report operator commit `3805ab9`。CPU-IDE最初兩次報告啟動因`env`／Slurm `PATH`缺失而失敗，未產生輸出；修正為absolute `/usr/bin/env`並顯式傳入Slurm PATH後，第三次成功。失敗log／exit records均留在`results/world_memory/pusht_pretrained_occlusion_v2/`，沒有重跑GPU或降低科學驗收標準。


[最終三項收尾驗收與完整檔案hash](pusht_pretrained_occlusion_v2/audit.json)。結果已加入[V6簡報](../../../results/weekly_progress_20261027_v6/Weekly_Progress_EN.pptx)第41–43頁，附[45頁繁體中文講稿](../../presentations/weekly_20261027/v6/SPEAKER_NOTES_zh_TW.md)；原有40頁內容與媒體未改動。
