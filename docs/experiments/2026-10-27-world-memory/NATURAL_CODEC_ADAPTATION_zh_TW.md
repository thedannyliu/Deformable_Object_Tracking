# 自然遮擋場景：凍結 encoder、只適配 decoder

**2026-10-28狀態：原定3000updates已實際完成，16-source驗證及32支影片已獨立核對。** Encoder及2560張圖的latents完全相同；RGB重建改善，但原藍色IoU gate被發現未經有效source校準，不能用它判定適配失敗。完整[結果、指標更正與影片](NATURAL_CODEC_VALIDATION_zh_TW.md)。下列訓練設計保留原先登記設定，沒有事後調參。

這是 E0–E6／自然遮擋研究的前置品質修復。先前自然 rope 的[當前 RGB codec 診斷](NATURAL_CODEC_RESULTS_zh_TW.md)未過關：物體與工具顏色／輪廓重建不足，不能直接在這個基礎上把後續失敗歸因於 memory。本實驗先處理 codec，不執行新的 dynamics 預測。

## 固定設計（訓練前登記）

| 項目 | 設定與目的 |
|---|---|
| 初始化 | 沿用已核對的 shared simulation AE：官方 rope AE warm-start 後做過 500 updates 適配；不是聲稱未改動的官方 checkpoint |
| 可訓練部分 | 只訓練 decoder；encoder 的權重及 buffers 必須逐值保持相同，避免改變 latent 座標 |
| 訓練來源 | 64 個固定 physical seeds：42000–42063，每來源 160 幀；共 10,240 張 RGB |
| 驗證來源 | 16 個固定 physical seeds：43000–43015，每來源 160 幀；共 2,560 張 RGB，不參與 optimizer updates |
| 與既有來源分隔 | 不使用開發 seeds 40000–40002 或 cloth 配對 seeds 41000–41002；之後的正式 memory test 仍須另建來源 |
| Scene | 既有 V5 rope＋固定被動遮擋板＋兩個低 pusher，單一預定 stiffness／動作 family；不是跨物體或跨任務泛化測試 |
| 訓練 budget | seed=0，3,000 optimizer updates，batch=8，learning rate=1e−4，warmup=100，BF16 mixed，math SDPA |
| 評估 | FP32、TF32 off、math SDPA；current RGB → encoder → decoder，sampling seed=0；dynamics 呼叫必須為 0 |

64／16 個來源在模型輸出前固定。每個來源有不同的初始位置／物理 seed，但仍屬同一個窄的合成場景 family；不能把 12,800 幀當成 12,800 個獨立場景。AE 以有放回方式抽影像訓練，3,000×8=24,000 個訓練樣本抽取，不代表看過 24,000 張獨立影像。

這裡訓練 CLI 的 `condition=clean` 是「不額外加人工灰幕」，**固定物理遮擋板仍然存在**，輸入是實際 board-on RGB，不是把遮擋移除的 oracle。第七個 action channel 沿用舊介面的常數零 padding，不提供遮擋開關；AE 訓練也不依賴這個 action。

## 要驗證的假說

如果現有 encoder 已保留足以重建此場景的資訊，只適配 decoder 應能改善新的驗證來源上的物體／工具重建，同時不改變 encoder latent。若未改善或未過預定門檻，保留失敗，不放寬門檻，也不能因此說 encoder 完全沒有資訊；訓練 budget、decoder capacity 等仍可能是原因。

此設計刻意先固定 latent 座標，讓後續 dynamics／probe 的對照比較容易追溯。但 codec 過關只是必要的前置檢查，**不代表 clean dynamics、hidden-state tracking 或 memory 改善過關**。Stage 1 checkpoint 中未訓練的 dynamics 不能拿來當新 world-model baseline。

## 模型實際讀取什麼？

匯出給訓練的每個 `episode.npz` 只允許四個欄位：

```text
rgb_observed       [160,128,128,3] uint8，實際有遮擋板的影像
robot_actions      [160,6]，原始 pusher 控制
source_frame_ids   [160]
timestamps         [160]，相鄰約 0.1 秒
```

沒有 board-off RGB、material positions、visibility、depth、segmentation masks 或未來狀態。物理 qpos／qvel 與材料點 GT 留在另一份 reference，用於核對及評估，訓練 reader 不回傳它們。

資料驗收會重新讀取全部來源的實際 NPZ，而不是只相信 manifest：核對欄位、dtype／shape、幀號／時間戳、episode hash，以及 RGB-only 和 RGB＋float32 actions 的完整序列 fingerprints。兩種 fingerprints 都不得在來源間重複，physical seed 也不能跨 split 重用。AE 不看 actions，因此「RGB 相同、actions 不同」仍須判為重複 AE 輸入。

物理來源全部保留，不依模型預測、完整遮擋時間或視覺美觀篩選。匯出要求有限／不越界、無 solver warnings、board-on／off 物理軌跡不變，以及 replay 後材料點和保存 GT 相符。這是 codec 資料建構；正式 memory 場景的全遮擋／重現門檻仍是另外的驗收。

## 指標與預定門檻

全部 16 個驗證來源同時評估原 codec 與適配後 codec，使用完全相同的當前 RGB、目標幀 decoder noise 與 segmentation GT。

- **Object／tool IoU**：GT 使用 MuJoCo 幾何 segmentation；預測使用既有固定藍色／橘色門檻讀出。IoU＝intersection／union。它是粗略的重建診斷，不能替代材料點或物理狀態準確度。
- **Eligible frames**：該類 GT 至少有 20 個像素才進入該來源的平均 IoU。GT 存在、預測消失的影格計 0；不能排除失敗預測。
- **GT absent false positives**：GT 為零像素時，另報預測出的同類像素數。兩邊都空不當成重建完美的證據。
- **RGB MSE**：在 `[0,1]` RGB 上計算整張影像平方誤差平均；背景可能稀釋物體錯誤，因此不單靠 MSE 放行。
- **Encoder 保持**：比較 baseline／final 的全部 encoder state tensors，並要求 2,560 張驗證影像的 FP32 encoder latents 逐值完全相同。

**驗收門檻在適配前固定：每個來源的 object 和 tool eligible-frame IoU 均須 ≥0.6，兩類各自的 source-equal macro mean 均須 ≥0.7；沒有 eligible frames 視為未過，不作完美分數。** 適配前後都使用新的幾何 tool GT，不能把先前以橘色 proxy 當 tool GT 的開發數字混在同一張表直接比較。

當前 AE 讀到真實當前影像，因此這是 privileged reconstruction。它不是 forecast；即使重建很好，也還要另做 native clean-generation／last-seen controls，才有資格進入自然遮擋的 history／memory 干預。

## 執行狀態

2026-10-27：物理資料工作 `6626707.2` 已完成 64 個 train 來源，16 個 val 來源仍在生成。H100 已開始 train RGB 匯出，H200 會在 val 物理來源完整後匯出。尚未啟動適配訓練，尚無新的驗證結果；提交工作不算完成。

實際 job IDs、指令、時間、輸入與 code hashes、exit status 記在 `results/world_memory/natural_codec_data_v1/`；後續只在實際完成與獨立核對後更新本節及 slide。

[訓練／驗收固定設定](../../../configs/world_memory/natural_codec_adaptation_v1.json)・[資料 cohort 設定](../../../configs/world_memory/natural_codec_dataset_v1.json)・[資料匯出與防洩漏驗收](../../../scripts/world_memory/natural_training_data.py)・[訓練程式與 encoder freeze 檢查](../../../scripts/world_memory/training.py)・[全來源驗證程式](../../../scripts/world_memory/natural_codec_validation.py)
