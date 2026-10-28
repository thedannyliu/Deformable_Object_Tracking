# PushT：由下往上穿過黑色橫條的第一版實驗

這一輪使用 **IWS 官方發布的 `pusht_cam1` pretrained checkpoint**、官方實拍 PushT 驗證片段與原有 robot actions。權重凍結，沒有訓練新模型。先檢查「實際給 encoder 的影像被部分遮住後，下一幀影像預測如何變化」。這是開發用的視覺診斷；尚不能用來判斷模型的物理記憶能力。

## 先看什麼

主要場景是 episode 4：粉紅色 T 從桌面下方向上移動，也會旋轉。第二個場景 episode 2 的向上運動較短。兩段都是真實錄影；我們沒有合成 T 的物理運動。

先看設計預覽（**只有原始影像和預定輸入，沒有模型結果**）：

- [Episode 4：無遮擋與三種橫條](pusht_partial_v1/input_previews/episode4_inputs.mp4)
- [Episode 2：無遮擋與三種橫條](pusht_partial_v1/input_previews/episode2_inputs.mp4)
- [兩個場景與另一候選場景的原始關鍵幀](../../../results/world_memory/partial_bridge_design/moving_sources.png)

**正式推論與獨立核對皆已完成，影片與結果見下方「實際完成結果」。**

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

這裡的 action conditioning 是既有 adapter 依錄影時間戳，從量測的 robot joint positions 以官方 FK／action conversion 計算的四維手臂座標，**不是直接使用 HDF5 的 raw action commands**。它提供機器人的運動條件，沒有把 T 的 GT 位置或形狀輸入模型。這是沿錄影條件重播的比較，沒有新跑機器人控制策略。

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

本次實際 timestamp 間隔中位數：episode 4 為 0.100042 秒，episode 2 為 0.100043 秒，約 10 Hz，因此 10 FPS 預覽在這兩段接近原始速度。

## 可以與不可以支持的說法

若 P1 clean 的 T 清楚、P1 黑條產生模糊／消失，可以描述「固定黑條輸入降低了此介面的影像預測品質」。同時仍可能是 OOD 遮罩、編碼器不適應、decoder 誤差或 dynamics 問題，不能單獨歸因於 memory。

若連 P1 clean 都無法合理跟隨 T，就應先檢查 baseline、資料與 action 對齊及觀測更新介面，不繼續宣稱看到遮擋記憶缺陷。若某條件只有部分遮擋，也不能把它報成 full-occlusion recovery。這兩個開發來源與單一 seed 不支持普遍性結論。

## 可重現入口

- [固定設定](../../../configs/world_memory/pusht_partial_v1.json)
- [隔離實驗程式：mask、plan、predict-then-observe、影片與驗證](../../../scripts/world_memory/partial_occlusion.py)
- [官方模型 adapter 與實際執行的 encoder/dynamics/decoder](../../../scripts/world_memory/iws.py)
- [官方片段與 action 對齊](../../../scripts/world_memory/data.py)
- [時序測試：更改當前真實影像不能改變已保存的當前預測](../../../tests/world_memory/test_partial_occlusion.py)

所有模型輸出、latent、實際輸入、source frame IDs、timestamps、actions、操作次數、模型／資料／程式 hash 與 Slurm 記錄分開保存，不修改舊 E0–E6 artifact。


## 實際完成結果（2026-10-27）

**10/10 條件已完成；不是待跑計畫。** H100 `6626698.15` 完成 4 分 7 秒，H200 `6626706.27` 完成 4 分 4 秒，exit code 都是 0。這個時間包含 Python／模型載入，不能當成穩態推論速度。兩個場景共 1,480 個保存影格，其中每條件第 0 幀為 AE reconstruction；共有 1,470 幀是 dynamics prediction。實際呼叫與來源時序均已核對。

先看五欄總覽：**真實參考 → P1 clean → P1 narrow → P1 medium → P1 wide**。

- [Episode 4：主要的由下往上推動，五欄預測總覽](pusht_partial_v1/episode4_all_predictions.mp4)
- [Episode 2：第二個場景，五欄預測總覽](pusht_partial_v1/episode2_all_predictions.mp4)
- [影片總入口：含輸入預覽與每個條件](pusht_partial_v1/index.html)

逐條件三欄影片如下。P1 中欄是 **同幀預測完成後才注入** 的影像；Native 中欄固定顯示模型唯一讀取的第 0 幀，避免誤以為 native 持續看到攝影機。

| 來源 | Native clean | P1 clean | P1 narrow | P1 medium | P1 wide |
|---|---|---|---|---|---|
| Episode 4 | [native_clean](pusht_partial_v1/episode4_native_clean.mp4) | [p1_clean](pusht_partial_v1/episode4_p1_clean.mp4) | [p1_narrow](pusht_partial_v1/episode4_p1_narrow.mp4) | [p1_medium](pusht_partial_v1/episode4_p1_medium.mp4) | [p1_wide](pusht_partial_v1/episode4_p1_wide.mp4) |
| Episode 2 | [native_clean](pusht_partial_v1/episode2_native_clean.mp4) | [p1_clean](pusht_partial_v1/episode2_p1_clean.mp4) | [p1_narrow](pusht_partial_v1/episode2_p1_narrow.mp4) | [p1_medium](pusht_partial_v1/episode2_p1_medium.mp4) | [p1_wide](pusht_partial_v1/episode2_p1_wide.mp4) |

### 數值：黑條以外也出現誤差增加

以下每一列都用 **相同的黑條外區域** 比較 P1 黑條預測與 P1 clean 預測；兩者的評估像素完全相同。排除第 0 幀。MSE 數值乘以 1,000 方便閱讀，越低越好。這不是材料點精度，也沒有使用 hidden physical-state GT。

| 來源／條件 | 近似最大覆蓋 | 黑條外 MSE ×1,000 | P1 clean 同區域 ×1,000 | 比率 |
|---|---:|---:|---:|---:|
| Episode 4 / narrow | 30.4% | 1.485 | 0.288 | 5.15× |
| Episode 4 / medium | 53.8% | 1.782 | 0.270 | 6.59× |
| Episode 4 / wide | 71.4% | 2.105 | 0.236 | 8.93× |
| Episode 2 / narrow | 21.7% | 0.930 | 0.278 | 3.34× |
| Episode 2 / medium | 38.3% | 3.115 | 0.275 | 11.34× |
| Episode 2 / wide | 64.3% | 1.777 | 0.263 | 6.75× |

這六個黑條條件在各自匹配的區域都比 P1 clean 的 RGB 誤差大。Episode 2 的 medium 誤差高於 wide，**並非遮得越多、黑條外誤差就一定單調上升**。全畫面的乾淨參考 MSE 另列於 CSV；黑條本來就刪除了參考中的像素，所以只看全畫面 MSE 容易把預期的影像差異也算成模型錯誤。

### 看影片時的觀察與解讀

**人工觀察：**官方權重的 Native clean 與 P1 clean 都能產生可辨識的實拍桌面、機器手臂與粉紅色 T。黑條條件中，部分影格出現 T 的輪廓扭曲／不完整，以及條帶附近不合理的長條或手臂樣結構。模型未必把黑條當成固定前景遮擋物；第 0 幀只做 AE reconstruction 時，條帶本身也已不一定保持純黑。這些是可在影片檢查的影像現象，沒有轉換成人為「成功率」。

**計算結果：**六個黑條條件都沒有達到 99% 的粉紅像素 proxy 覆蓋，故本輪全部是部分遮擋。Episode 4 窄／中／寬的最後 proxy 接觸幀是 96／122／173，最後皆完全離開橫條；但寬條在第 0 幀就有少量接觸。Episode 2 的窄／中條在片段內曾完全離開又接觸，寬條從第 0 幀到第 95 幀一直有部分接觸，不能說它已完整通過並重新出現。

**目前能主張：**在這兩個官方實拍開發來源、seed=0、固定權重與 P1 流程下，固定黑條的輸入干預伴隨黑條外 RGB 預測誤差增加，也可見生成結構失真。

**目前不能主張：**不能說已測出 world memory 的容量或全遮擋恢復能力；不能排除 OOD、AE／decoder 對遮罩的重建誤差或 dynamics 對新輸入分布的不適應；這不是官方模擬環境中有接觸幾何的橋。黑條仍可能遮住機器手臂等內容，所以不是「只刪 T、不改其他視覺線索」的介入。兩個開發來源與單一 seed 也不能支持普遍性因果結論。

### 檢查與下一步

已完成 137 個測試、2 個略過；功能測試驗證 RGB(t) 不能影響先保存的預測(t)，會影響預測(t+1)。獨立 CPU readback 核對 7,480 個數值／陣列項目，最大差異 0；核對 source frames、timestamps、actions、原始輸入與未遮擋像素、checkpoint/config/artifact hashes、實際 Slurm 完成狀態，並完整解碼 12 支結果影片。資料／程式與操作次數均保留。另有一個 CPU 覆蓋 helper 的軸序錯誤與第一版 auditor 的區域變數錯誤，皆在正式報告前修正，失敗紀錄保存在本地 runbook；沒有更改已完成的 GPU 輸出。

下一輪若要問「遮擋前記憶有沒有幫助」，應先加入 masked-image AE reconstruction 對照，確認失真有多少在 dynamics 前已發生，再固定有乾淨前史與乾淨離開橫條的片段，配對改變可用歷史。真正的橋則需另外做官方 MuJoCo scene 的被動遮擋幾何，並先通過 released checkpoint 的 camera/domain 適配檢查。本輪沒有訓練新模型。

[完整數值 CSV](pusht_partial_v1/summary.csv)・[主要報告](pusht_partial_v1/report.json)・[獨立核對](pusht_partial_v1/audit.json)・[固定設定與來源 hash](pusht_partial_v1/manifest.json)・[Slurm 指令與狀態](pusht_partial_v1/slurm_steps.json)・[可重現核對程式](pusht_partial_v1/audit_operator.py)


**後續已完成：**[黑條 AE／previous-frame persistence 對照](PUSHT_CODEC_CONTROLS_zh_TW.md)。六個黑條條件即使不經 dynamics，當前 AE 的黑條外 MSE 也增加約 4.98–7.83 倍；請搭配此結果解讀上面的生成失真，不能直接稱為 memory failure。


## 2026-10-28：看清楚輸入／輸出時序

新增[四欄因果時間線影片](pusht_partial_timeline_v2/episode4_p1_medium_causal.mp4)：左欄顯示實際輸入的最多9張過去RGB，第二欄為預測t，第三欄是僅供比較的GT(t)，第四欄才是預測後注入的觀測(t)。重用本輪已保存的同一組預測，沒有重新跑模型，也沒有改原始輸出。[clean版本](pusht_partial_timeline_v2/episode4_p1_clean_causal.mp4)與[產生紀錄](pusht_partial_timeline_v2/report.json)一併保留。

此處v1固定黑條**全部只有partial occlusion**。另行補做clean／定時partial／定時full的v2，不覆寫或重新命名舊結果；詳見[v2收尾與驗收文件](PUSHT_PRETRAINED_OCCLUSION_V2_zh_TW.md)。
