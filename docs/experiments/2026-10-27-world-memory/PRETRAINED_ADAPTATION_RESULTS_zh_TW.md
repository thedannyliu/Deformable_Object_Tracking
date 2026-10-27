# 保留 pretrained dynamics 後，clean generation 有改善嗎？

這次比較已完成：**三個 rigid 開發場景的物體 IoU 都提高，三個 rope 場景都下降；兩者都還不能宣稱通過生成品質驗收。** 這是對原本 scratch dynamics 的補充診斷，不能當成遮擋記憶已改善的證據。

## 為什麼做這次比較

先前影片連沒有灰色遮擋的 L0 都會丟失工具、模糊或改變物體形狀。當 clean baseline 已失敗，額外遮擋後的錯誤無法直接歸因於 memory。使用者也指出，原本 dynamics 從隨機權重訓練，無法代表官方 pretrained IWS 的能力。因此這次先問一個較基礎的問題：**在相同 simulation encoder／decoder、資料與訓練預算下，保留 released dynamics 初始化是否改善 clean prediction？**

這裡的「pretrained init + FT」仍經過 simulation fine-tuning，並不是原封不動的 released model，也不是 zero-shot transfer。官方原始資料上的 released-model 影片另見 [PRETRAINED_BASELINES_zh_TW.md](PRETRAINED_BASELINES_zh_TW.md)。

### 論文資料量與這次短程適配的關係

查核 [IWS 原論文 §IV-A、§IV-C](https://www.yixuanwang.me/interactive_world_sim/texts/main.pdf)：作者報告每個真實 task 收集約 600 episodes 的 play data、每條 200 steps；MuJoCo T-pushing 則用 scripted policy 產生 10,000 條隨機互動。後續 imitation-policy 的主要資料來源比較固定每個 task 100 條 expert demonstrations。**100 是 policy training 的比較規模，不是 world model 只用 100 條訓練。** 600 是論文報告的收集量，此處不把它當成已稽核的公開 checkpoint train/val 明細。

同節報告單張 H200 的 Stage1 AE 通常約 6 小時、Stage2 dynamics 約 12 小時。本研究這次只有 3,000 updates、每個 fit 約十幾分鐘；它是有界的初始化診斷，並未匹配原論文完整訓練預算。即使都寫 600 sources，也不能視為資料覆蓋、互動豐富度與已學到的動力學能力相同。尤其舊 rope GT 的互動與形變偏弱，不能用相同 episode 數量來替代 clean competence 驗收。這也意味著當前失敗不能排除訓練不足，不能直接歸因於 memory。

## 哪些設定相同，實際改了什麼

| 設定 | Scratch dynamics | Pretrained init + fine-tune |
|---|---|---|
| Encoder／decoder | 同一個 simulation AE | 完全相同，凍結 |
| Dynamics 起點 | 隨機初始化 | Released rope dynamics |
| 訓練來源 | 每類 600 個 train sources | 相同來源、相同順序與 hashes |
| Training seed | 0 | 0 |
| Updates／batch | 3,000／4 | 3,000／4 |
| 每個 training clip | 10 frames | 10 frames |
| Training precision／GPU | BF16 mixed／H200 | 相同 |
| Action normalizer | Train-only statistics | 相同 |
| 診斷輸入 | Clean L0 | 相同 |

CPU checkpoint audit 逐一確認：每類 **566 個非 dynamics state tensors 完全相等**，包含 encoder、decoder、normalizer；訓練後有 207 個 dynamics tensors 與 scratch 不同。兩個新 fits 的實際 encoder／dynamics／attention 執行計數為 3,000／3,000／33,000。

Released dynamics 的 214 個 state keys 中，213 個在初始化時直接保留；唯一改動的 action projection 從 64×8 轉成 64×7。前六個輸入依左右工具 XYZ 的角色重新排列，新增的遮擋 bit column 初始化為零。這只對齊**正規化後的輸入角色**，沒有完成官方機器人座標與 simulation world coordinates 的物理校準。共享 AE 也經過 simulation 適配，可能改變 latent 座標；因此「能載入 weights」並不保證 transfer 有效。

程式入口：[initialization.py](../../../scripts/world_memory/initialization.py)、[training.py](../../../scripts/world_memory/training.py)、[pretrained_adaptation.json](../../../configs/world_memory/pretrained_adaptation.json)。第一次 transfer 嘗試曾因 whole-model partial load 清空 normalizer 而失敗；已保留失敗紀錄，修正為只載入 dynamics child module 後，這裡兩個 fits 才完成。

## 怎麼比較預測

每類固定使用既有 validation sources 10000／10001／10002，分別對應 static／moving／contact。**每種 regime 只有一個 source，不能把 64 frames 當成 64 個獨立實驗。** 這些來源已用於 development 診斷，不能宣稱是 untouched test。

兩個 native forecasts 都只讀取實際 RGB frames 23–31，接著在相同 actions、相同 per-frame random streams 下生成 frames 32–95。沒有灰色遮擋，也沒有 future RGB feedback。Inference 使用 FP32、關閉 TF32、math SDPA、H200。Future GT 只用來在預測陣列寫出後計分。

同時保存 AE current-RGB reconstruction 與 teacher-forced past-nine controls；這兩者可看見 native 不能看的實際影像，是 privileged diagnostics，不是可部署的 memory 方法。兩個 checkpoint 的 AE RGB 與 AE latents 也逐元素完全相同。

診斷程式：[foundation.py](../../../scripts/world_memory/foundation.py)。所有六個新 cases 與六個對照 cases 都保留，沒有只挑改善的影片。

## Metrics 的意思與結果

Object IoU 比較 prediction 的物體顏色遮罩與 GT renderer object mask：

\[
\operatorname{IoU}=\frac{|P\cap G|}{|P\cup G|}.
\]

Rope 用藍色閾值，rigid 用紫色閾值；數值越高代表該顏色區域的位置與範圍越吻合。它**不是 photorealism 分數、不是材料點 identity，也不是物理正確性的完整測量**。下表是 frames 32–95 共 64 frames 的平均，沒有依照模型可見性濾掉失敗。

| 類別／固定開發場景 | Scratch object IoU | Pretrained init + FT | 差值 |
|---|---:|---:|---:|
| Rope／static | 0.657533 | 0.209569 | −0.447964 |
| Rope／moving | 0.120808 | 0.077080 | −0.043728 |
| Rope／contact | 0.675064 | 0.586370 | −0.088694 |
| Rigid／static | 0.272056 | 0.892849 | +0.620793 |
| Rigid／moving | 0.077537 | 0.293009 | +0.215472 |
| Rigid／contact | 0.184777 | 0.446394 | +0.261617 |

Tool-color IoU 另外追蹤橘色工具的像素吻合度。**Static／moving 的目標區間沒有任何橘色 GT pixels，不能把雙方皆空時的 IoU=1 解讀成完美工具追蹤。** CSV 因此另列 `tool_GT_nonempty_frames`、`tool_color_iou_GT_present`、`tool_GT_empty_frames`、`tool_false_positive_frames_GT_empty`。Contact 兩類都是 64 個 GT-present frames，missing prediction 一律包含在分母並得 0：

| Contact 工具顏色 IoU，僅 GT-present frames | Scratch | Pretrained init + FT |
|---|---:|---:|
| Rope | 0.000000 | 0.088460 |
| Rigid | 0.140799 | 0.199329 |

RGB MSE 是 0–1 RGB 的逐像素平均平方誤差；object／tool-color MSE 只在對應 GT pixels 上計算。沒有 GT pixels 時 MSE 未定義，CSV 留空，不填 0。`observed_latent_mse` 比較生成 latent 與相同實際 RGB 的 encoder latent；latent 空間誤差仍不是物理誤差。

![Matched clean generation diagnosis](PRETRAINED_ADAPTATION_DIAGNOSTICS.png)

## 直接看全部影片

每支影片依序是 **GT clean／scratch dynamics／pretrained init + FT**。顯示 f32–f95，10 FPS 是方便檢查的 preview 播放速率。GT 是參考欄，不是推論輸入。

| 類別 | Static | Moving | Contact |
|---|---|---|---|
| Rope | [影片](media/pretrained_adaptation_v1/rope_static_clean_L0.mp4) | [影片](media/pretrained_adaptation_v1/rope_moving_clean_L0.mp4) | [影片](media/pretrained_adaptation_v1/rope_contact_clean_L0.mp4) |
| Rigid | [影片](media/pretrained_adaptation_v1/rigid_static_clean_L0.mp4) | [影片](media/pretrained_adaptation_v1/rigid_moving_clean_L0.mp4) | [影片](media/pretrained_adaptation_v1/rigid_contact_clean_L0.mp4) |

人工檢視 contact keyframes：rope 的新模型起初較能顯示工具，但後段工具仍消失；rigid 的新模型較能維持紫色區域，後段仍會把 T 形分裂成不連續的片段。這些觀察支持「rigid 顏色 overlap 改善但物理形狀仍有問題」，不支持「pretrained 已經修好」。

## 可以與不可以主張什麼

- 可以：在這個相同 codec、相同 simulation 訓練預算、固定六個開發來源的比較下，pretrained 初始化改善三個 rigid 場景的 object IoU，但沒有改善三個 rope 場景。
- 可以：丟棄 pretrained dynamics 並非必要的工程選擇；保留權重可實際訓練與執行，但有效性依資料域與任務而異。
- 仍不能：證明 released IWS 不具備 memory、將遮擋失敗唯一歸因於 memory capacity、宣稱 photorealism／材料點追蹤已改善，或據此啟動完整 memory 優劣主張。
- 下一步：完成自然遮擋場景的實際 pixel／depth visibility 驗收，再建立有足夠 clean generation 能力的模型；之後才做同 initial scene／actions／seed 的 history 與 memory 介入。原先要求的 persistent pre-occlusion memory、cloth 左右疊層反事實、完整 p/v/f/c memory 仍保留在研究範圍內。

稽核：[RESULTS.json](PRETRAINED_ADAPTATION_RESULTS.json)、[逐來源／所有 arms CSV](PRETRAINED_ADAPTATION_SUMMARY.csv)。獨立重算 16,896 個 scalar，最大差 1.67×10⁻¹⁶；來源、query IDs、checkpoint hashes、執行 counts、全部影片解碼與固定 AE 一致性均檢查。這些稽核支持實作與數值可信，不會把 development evidence 變成泛化結論。
