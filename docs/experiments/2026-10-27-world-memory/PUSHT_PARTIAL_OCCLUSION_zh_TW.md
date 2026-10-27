# PushT：由下往上穿過黑色橫條的第一版實驗

這一輪使用 **IWS 官方發布的 `pusht_cam1` pretrained checkpoint**、官方實拍 PushT 驗證片段與原有 robot actions。權重凍結，沒有訓練新模型。先檢查「實際給 encoder 的影像被部分遮住後，下一幀影像預測如何變化」。這是開發用的視覺診斷；尚不能用來判斷模型的物理記憶能力。

## 先看什麼

主要場景是 episode 4：粉紅色 T 從桌面下方向上移動，也會旋轉。第二個場景 episode 2 的向上運動較短。兩段都是真實錄影；我們沒有合成 T 的物理運動。

先看設計預覽（**只有原始影像和預定輸入，沒有模型結果**）：

- [Episode 4：無遮擋與三種橫條](../../../../results/world_memory/pusht_partial_v1/input_previews/episode4_inputs.mp4)
- [Episode 2：無遮擋與三種橫條](../../../../results/world_memory/pusht_partial_v1/input_previews/episode2_inputs.mp4)
- [兩個場景與另一候選場景的原始關鍵幀](../../../../results/world_memory/partial_bridge_design/moving_sources.png)

正式推論結果與逐條件影片會在 GPU 工作實際完成、核對陣列與影片後加到本文件。提交工作並不代表已有結果。

## 直觀設計

```text
畫面上方        T 離開橫條後，再次較完整可見
                  ↑
黑色橫條      ━━━━━━━━━━━  固定在攝影機影像座標
                  ↑
畫面下方        機器人推動粉紅色 T
```

橫條只改變影像，不進入物理模擬，也不會碰撞 T。它是類似固定前景遮擋物的 **2D 遮罩**。官方資料是實拍環境，所以這一版不能稱為「在官方物理環境建立了一座橋」。它可先回答影像遮擋會造成什麼現象。

## 場景與五個條件

原始影像中心裁切並縮成 128×128，沿用既有官方資料 adapter。所有條件使用相同 source frames、actions、sampling seed=0；不是各自重新生成一條不同運動。每個來源是一個獨立開發場景，總共兩個，不能把數百幀當成數百個獨立實驗。

| 條件 | 模型讀取哪些真實 RGB？ | 用途 |
|---|---|---|
| Native clean | 只讀第 0 幀；後面使用自己生成的 latent | 官方原始推論方式的無遮擋參考 |
| P1 clean | 每幀預測完成後，才寫入該幀真實乾淨影像 | 和黑條版本匹配的觀測更新對照 |
| P1 narrow | 同上，但輸入固定窄黑條影像 | 輕度部分遮擋 |
| P1 medium | 同上，但黑條加厚 | 增加不可見區域 |
| P1 wide | 同上，但黑條更厚 | 更強遮擋；可能有接近全遮擋的時刻，需實測 |

| 來源 | source frames | 窄／中／寬橫條的 y 範圍 | 橫向範圍 |
|---|---|---|---|
| Episode 4 | 0–199 | `[57,63)`／`[53,67)`／`[47,73)` | `[0,128)` |
| Episode 2 | 0–95 | `[42,46)`／`[40,48)`／`[36,52)` | `[0,128)` |

座標是 128px 影像座標，y 向下，起點包含、終點不包含。橫條從第 0 幀就存在；T 進入及離開它由原始運動決定，不根據模型輸出移動遮罩。Episode 2 的寬條可能一開始就蓋到部分 T，因此不能把該條件描述成完整乾淨的遮擋前歷史。

## 為什麼需要 P1？模型到底看見了什麼？

原始 IWS 不會自動接收後續攝影機畫面。如果只在輸出影片貼黑條，模型的內部預測完全不會因為黑條而改變。

本輪額外加入明確的觀測更新流程 P1：

```text
先前觀測的 latent（最多 9 幀）+ 原有 action conditioning
                       ↓
                 預測並保存 RGB(t)
                       ↓
          RGB(t) 真實觀測到達 → 加固定黑條 → encoder
                       ↓
              寫入 latent history，供 t+1 使用
```

**預測 t 時沒有把真實 RGB(t) 餵給模型。** 影片中會並列同一 source frame 的真實參考、遮擋觀測、原始模型預測；中欄的觀測在右欄預測保存之後才注入。第 0 幀是 AE reconstruction，沒有「預測下一幀」意義，因此排除於預測指標。

P1 是我們加的測試介面，不能稱為官方原始 rollout。正式比較應以 P1 clean 對 P1 黑條為主；Native clean 是幫助理解差異的另一種推論方式。最多 9 幀的 history 被新觀測替換後，遮擋前資訊會被介面移除；這不能當成模型自行遺忘的證據。

## 指標怎麼讀

- **RGB MSE / clean**：預測 RGB 與原始乾淨 RGB 的像素平方誤差平均，RGB 縮至 `[0,1]`。涵蓋物體、手臂、桌面；背景多時會稀釋物體錯誤。它不代表物體位置或材料點追蹤精度。
- **RGB MSE / observed target**：預測與帶有同一黑條的影像比較。和乾淨影像 MSE 一起提供，避免只用單一目標解讀。
- **RGB MSE / outside bar**：只在黑條以外的影像位置評估乾淨參考誤差。這仍是像素誤差，不能判斷被遮住的 T 是否被正確維持。
- **Magenta proxy coverage**：用固定顏色門檻找原始畫面的粉紅色像素，再計算其中多少被橫條刪除。它僅是可見粉紅像素的近似覆蓋比例，可能受手臂原本遮擋、陰影與顏色影響；沒有粉紅像素時分母為零，標為 unknown。**不是物理 GT，也不是材料點 visibility。**
- **Partial / full proxy frames**：覆蓋比例在 `(0,0.99)`／`[0.99,1]` 的幀數，用來說明這些視覺條件實際蓋到多少物體；不能推出整個 3D T 的真實可見性。

影片先用固定 10 FPS 方便比較，同時印出原始 timestamp 相對秒數；播放速度不等於實際資料採樣頻率，報告另列 timestamp 間隔。

## 可以與不可以支持的說法

若 P1 clean 的 T 清楚、P1 黑條產生模糊／消失，可以描述「固定黑條輸入降低了此介面的影像預測品質」。同時仍可能是 OOD 遮罩、編碼器不適應、decoder 誤差或 dynamics 問題，不能單獨歸因於 memory。

若連 P1 clean 都無法合理跟隨 T，就應先檢查 baseline、資料與 action 對齊及觀測更新介面，不繼續宣稱看到遮擋記憶缺陷。若某條件只有部分遮擋，也不能把它報成 full-occlusion recovery。這兩個開發來源與單一 seed 不支持普遍性結論。

## 可重現入口

- [固定設定](../../../..//configs/world_memory/pusht_partial_v1.json)
- [隔離實驗程式：mask、plan、predict-then-observe、影片與驗證](../../../../scripts/world_memory/partial_occlusion.py)
- [官方模型 adapter 與實際執行的 encoder/dynamics/decoder](../../../../scripts/world_memory/iws.py)
- [官方片段與 action 對齊](../../../../scripts/world_memory/data.py)
- [時序測試：更改當前真實影像不能改變已保存的當前預測](../../../../tests/world_memory/test_partial_occlusion.py)

所有模型輸出、latent、實際輸入、source frame IDs、timestamps、actions、操作次數、模型／資料／程式 hash 與 Slurm 記錄分開保存，不修改舊 E0–E6 artifact。
