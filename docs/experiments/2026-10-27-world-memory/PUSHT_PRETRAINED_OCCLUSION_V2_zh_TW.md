# 官方 pretrained PushT：clean／partial／full 收尾驗證

2026-10-28。**目前已凍結設定與通過程式測試；GPU結果與獨立稽核尚待完成。** 本文件將在實際完成後補入數值與影片，不把 submitted job 當作結果。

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

## 計畫中的驗收與指標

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
- 全專案測試：146 passed、2 skipped；GPU新結果與獨立稽核待完成。
- 從零訓練仍是[survey／待你確認的計畫](IWS_FROM_SCRATCH_SURVEY_zh_TW.md)，本輪不訓練。
