# PushT 黑條後的失真：AE 與上一幀基線對照

這是[第一版部分遮擋實驗](PUSHT_PARTIAL_OCCLUSION_zh_TW.md)的後續診斷。仍使用同一個凍結的官方 `pusht_cam1` checkpoint、同兩段官方實拍片段、相同黑條、seed=0，沒有訓練新模型，也沒有挑新的來源。

**主要結果：即使完全不執行 dynamics，只把當前黑條影像 encode 再 decode，六個黑條條件的黑條外 MSE 都已增加，約為匹配 clean AE 的 4.98–7.83 倍。** 所以生成失真不需要先經過 dynamics 就能出現，先前影片不能單獨支持 memory failure。

## 先看一支影片

每支四欄依序是 **當前實際觀測／當前 AE 重建／上一幀 AE persistence／原先保存的 IWS P1 預測**。第二欄用到真實當前 RGB，是 privileged diagnostic；後兩欄的影像資訊只到前一幀。影片沒有事後在模型輸出上貼黑條。

| 來源 | Clean | Narrow | Medium | Wide |
|---|---|---|---|---|
| Episode 4 | [clean](pusht_partial_codec_v1/episode4_p1_clean.mp4) | [narrow](pusht_partial_codec_v1/episode4_p1_narrow.mp4) | [medium](pusht_partial_codec_v1/episode4_p1_medium.mp4) | [wide](pusht_partial_codec_v1/episode4_p1_wide.mp4) |
| Episode 2 | [clean](pusht_partial_codec_v1/episode2_p1_clean.mp4) | [narrow](pusht_partial_codec_v1/episode2_p1_narrow.mp4) | [medium](pusht_partial_codec_v1/episode2_p1_medium.mp4) | [wide](pusht_partial_codec_v1/episode2_p1_wide.mp4) |

[同一時刻的原始參考／輸入／三種輸出關鍵幀](pusht_partial_codec_v1/keyframes.png)・[量化圖 PNG](pusht_partial_codec_v1/matched_controls.png)・[可匯出的 PDF 圖](pusht_partial_codec_v1/matched_controls.pdf)

## 為什麼要補這組？

上一輪看到黑條條件的 T 扭曲、條帶附近長出不合理的工具樣結構，但這可能在 encoder／decoder 就開始，不能都推給 dynamics 或 memory。本輪把以下四件事分開：

| 方法 | 使用的真實影像 | 是否使用 dynamics | 研究角色 |
|---|---|---|---|
| Current AE(t) | 當前 masked RGB(t) | 否 | **Privileged**：檢查當前影像能否被 codec 忠實重建 |
| Previous AE(t−1) | 上一幀 masked RGB(t−1) | 否 | 經過相同 codec 的 zero-motion persistence |
| Raw RGB(t−1) | 上一幀 masked RGB(t−1) | 否 | 不經 codec 的簡單影像 persistence |
| IWS P1(t) | 最多 9 幀過去觀測＋原有 action conditioning | 是 | 重用上一輪已完成、核對的預測，沒有重跑或改寫 |

AE(t−1) 是把上一幀 latent 直接拿來 decode，**沒有把當前 latent 誤當成上一幀**；decode 使用和 P1 相同的 `(sampling seed, target frame t, decoder)` RNG，因此差異不是刻意換了另一組 decoder noise。每張 observation 只 encode 一次；本輪新跑的是 8 個 AE／persistence 條件，dynamics 呼叫數全部為零。Source frames 與原始 timestamps 維持不變，所有預測指標排除第 0 幀。

Current AE(t) 比 P1 多看了當前真實影像，因此它是診斷對照，不能把它和 P1 的誤差差值稱為「dynamics 造成的誤差百分比」。誤差也不能線性相加拆成 encoder、decoder、dynamics、memory 四份。

## Metrics 與公平比較

RGB 都在 `[0,1]`，MSE 是平方差對時間、像素與三通道取平均。主要看黑條以外的區域，並在 **完全相同的區域** 重算對應方法的 clean-input control。跨條寬的 ROI 大小不同，所以主要比較每列／每個圖 panel 內的方法，不能把不同寬度的絕對 MSE 當成同分母的排名。

Raw RGB persistence 在黑條外恰好等於其 clean-input control，因為遮罩只改黑條內像素。這個負對照的 ratio 必須是 1，本輪逐幀完全相同，核對通過。

### 黑條外 MSE（×1,000，低較好）

| 來源／條件 | Current AE(t)* | Previous AE(t−1) | Raw RGB(t−1) | IWS P1(t) | AE(t)／clean AE(t) |
|---|---:|---:|---:|---:|---:|
| Ep4 / clean | 0.128 | 2.122 | 2.056 | 0.301 | 1.00× |
| Ep4 / narrow | 0.866 | 2.503 | 1.938 | 1.485 | 6.97× |
| Ep4 / medium | 0.830 | 2.294 | 1.747 | 1.782 | 6.94× |
| Ep4 / wide | 0.819 | 1.934 | 1.395 | 2.105 | 7.33× |
| Ep2 / clean | 0.129 | 1.669 | 1.603 | 0.281 | 1.00× |
| Ep2 / narrow | 0.640 | 1.922 | 1.540 | 0.930 | 4.98× |
| Ep2 / medium | 1.003 | 2.190 | 1.464 | 3.115 | 7.83× |
| Ep2 / wide | 0.760 | 1.801 | 1.307 | 1.777 | 6.03× |

\* Current AE(t) 是看得到真實當前影像的 privileged control。

## 從證據可以讀到什麼？

1. **Codec 的輸入魯棒性問題確實存在。** 在六個遮擋條件裡，即使不用 dynamics，當前 AE 的黑條外誤差也增加。人工查看同一 source frame 的圖，可以看到部分條帶重建成不合理的結構，wide 條件的 T 輪廓也可能已扭曲。這能定位到 encoder＋decoder 這個整體流程，還不能判定是哪一半負責，也不能證明 OOD 是唯一原因。
2. **Clean P1 不是完全沒學到運動。** 在兩個 clean 開發來源，P1 的 RGB MSE 都低於 raw previous-frame 和 AE previous-frame persistence。這只描述短期、觀測更新流程的 RGB agreement，不能替代 native 長期物理預測驗收。
3. **黑條下的 predictive gain 不穩定。** 和 raw RGB persistence 比，P1 在六個黑條條件中只贏兩個；和 AE persistence 比則贏四個。這兩個結果都保留，不能只選有利的基線。
4. **不能因 AE 有失真就說 dynamics 沒問題。** 有些條件 P1 比 persistence 差；AE(t) 和 P1 用到的影像時間也不同。本輪沒有完成 encoder／decoder／dynamics 各自的因果分離，更沒有隔離 memory。

原 checkpoint 可能看過真實手臂造成的遮擋，但我們未確認它是否看過這種固定黑色橫條。這份報告保留 synthetic-mask／OOD 的可能解釋，沒有宣稱所有 occlusion 都是 OOD，也沒有宣稱已經排除 OOD。

## 驗證與範圍

實際 H100 `6626698.20` 與 H200 `6626706.30` 均完成，exit code 0，各 3 分 37 秒，含載入時間。8 個條件總共 encode 1,184 張影像、decoder forward 7,080 次、dynamics 0 次。每個條件沿用父實驗的 GPU 類型；第 0 幀 AE RGB 和 latent 均與父實驗逐值完全相同，支持 checkpoint、normalizer、precision、RNG 和資料介面一致。

獨立 readback 核對 15,448 個數值／陣列項目，最大差異零；核對所有 artifact／parent prediction hashes、方法時間對齊與 decoder RNG 設定、原始幀號／timestamps，8 支影片完整解碼。功能測試另確認 persistence 只拿上一幀 latent，使用目標幀的 RNG。全測試 139 通過、2 略過。兩個來源是開發資料、只有一個 sampling seed，沒有材料點或 hidden 3D state GT，不做跨來源顯著性推論。

## 對後續 memory 實驗的影響

固定黑條可以當輸入 robustness stress test，但目前不宜用它的 failure 直接支持 memory limitation。正式自然遮擋實驗還需要通過匹配 domain 的 codec 和 clean-dynamics gate，再改變 history／memory；同時保留 matched clean、last-seen 與 capacity/supervision controls。本輪沒有為了讓影片更漂亮去訓練或替換權重。

[CSV](pusht_partial_codec_v1/summary.csv)・[主要報告](pusht_partial_codec_v1/report.json)・[獨立核對](pusht_partial_codec_v1/audit.json)・[設定／來源 hash](pusht_partial_codec_v1/manifest.json)・[Slurm 指令](pusht_partial_codec_v1/slurm_steps.json)・[核對程式](pusht_partial_codec_v1/audit_operator.py)・[實驗程式](../../../scripts/world_memory/partial_codec.py)
