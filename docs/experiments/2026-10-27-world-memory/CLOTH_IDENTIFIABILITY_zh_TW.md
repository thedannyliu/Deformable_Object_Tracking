# Cloth 反事實場景：哪些時間點真的需要遮擋前資訊？

2026-10-28。這是對**已存在的三組物理 GT 配對**做的來源資料分析，沒有新訓練、模型推論或模擬。它補強 Experiment A／B 的設計，**不是 learned world model 的記憶成績**。

這次最重要的發現是：九張過去真實影像會在遮擋中失去區分 A／B 的資訊，但原本的後段 reappearance 評分已經重新看到區別。兩種時間點必須分開報告。

## 1. 先看場景與影片

沿用 [matched-cloth GT 實驗](MATCHED_CLOTH_GT_zh_TW.md)：A 是左半邊摺在右半邊上，B 是右半邊摺在左半邊上。兩邊從相同初始狀態開始，先做不同摺疊；第 75 幀釋放 grasps 後，所有 16 維 action vectors 完全相同。Cloth 經過固定、只遮相機視線的板子；板子不參與接觸碰撞。這是簡化 MuJoCo sheet，沒有校準真實布料或 photorealistic 外觀。

完整 GT 影片：[seed41000](matched_cloth_v1/seed41000.mp4)／[41001](matched_cloth_v1/seed41001.mp4)／[41002](matched_cloth_v1/seed41002.mp4)。影片中的 board-off 是**特權診斷視角**，模型應使用 board-on。

![A／B 的實際 board-on 輸入影像](cloth_identifiability_v1/seed41000_input_contact_sheet.png)

這張圖全部是 GT：上排 A，下排 B。藍色是 cloth，橘色是工具，灰藍色是遮擋板。依序看：

1. f126 尚有少量不同的可見像素。
2. f127 到 f151：整張 RGB 逐 byte 相同，不只是 cloth 的 bounding box 相同。
3. f152：開始露出，兩個世界的影像只有 **1 個像素**不同。
4. f185：已能看到不同形狀；seed41000 的整張 RGB 有 481 個像素不同。

三個來源的完整遮擋區間都是 `[127,152)`，也就是 f127–151，共 25 幀；原先充分重現的合格區間都是 `[185,230)`，共 45 幀。所有幀號為原始 source frame、從 0 起算，無重採樣；資料為 10 Hz。

## 2. 這次實際檢查的輸入是什麼？

對每個目標幀 t，比較 A／B 的：

\[
X_t^{(H)}=\left(\mathrm{RGB}_{t-H:t},\ a_{t-H:t+1}\right).
\]

Python slice 的結尾不包含在內：影像是 **t-H 到 t-1**，動作是 **t-H 到 t，包含當前 action(t)**。沒有把 RGB(t) 或未來影像放進輸入。只檢查有完整 H 幀歷史的時間點，不做 padding。這是跟目前 P1 predict-then-observe 設定對齊的觀測介面分析；沒有把 16D cloth actions 說成官方 PushT 的 4D conditioning。

若整段 RGB 與整段 actions 都精確相同，稱為「輸入無法區分 A／B」。程式先計算逐幀是否相同，再對**每個有效視窗直接重讀原陣列切片**核對；每個來源 1,228 個視窗，三個來源共 3,684 個。沒有依相似度容忍誤差、沒有重新量化影像、沒有訓練分類器。

參考：[設定](cloth_identifiability_v1/config.json)・[實際執行的 frozen 核對程式](cloth_identifiability_v1/audit_operator.txt)・[現行程式](../../../scripts/world_memory/cloth_identifiability.py)。

## 3. 不同 history length 的結果

三個來源得到相同的時間區間。以下只列共同動作開始後、具完整歷史的目標：

| H：過去 RGB 張數 | A／B 輸入完全相同的目標幀 | 其中 fully hidden 目標幀數 | 首次露出 f152 是否仍無法區分？ |
|---:|---|---:|---|
| 1 | f128–152 | 24 | 是 |
| 4 | f131–152 | 21 | 是 |
| 9 | f136–152 | 16 | 是 |
| 18 | f145–152 | 7 | 是 |
| 40 | 無 | 0 | 否，歷史仍包含不同 RGB |
| 80 | 無 | 0 | 否，且較早動作也可能不同 |

例如 H=9、t=136 的輸入影像是 f127–135，九張都處在完全遮擋中。到 t=152，輸入仍是 f143–151，也全部一樣；此時當前目標影像開始不同。到 t=153，歷史已經包含不同的 RGB152，因此不再是完全相同的輸入。

![三個來源的可觀測性與歷史視窗](cloth_identifiability_v1/history_collisions.png)

左圖：藍線是 A／B **GT 影像之間**的 MSE，橘線是八個固定材料點在 A／B 之間的平均物理距離；不是模型預測誤差。右圖：深色橫條代表輸入完全相同的目標幀。灰底是完全遮擋，綠底是原先合格的充分重現區間。右圖使用半開區間，橫條到 153 表示最後包含的目標幀是 152。

H40 沒有精確相同的視窗，只代表原始輸入保有差異；**不代表模型一定讀得到、用得到或預測正確**。

## 4. 畫面相同，但物理狀態差多少？

固定八個材料 vertex IDs：`[18,22,26,36,40,54,58,62]`。不跨世界重配點、不依當前外觀重命名。物理 GT 提供全部點的 XYZ，因此下表也包含被遮住的點；這不是只對可見點計分的 tracker 指標。

定義 A／B 的材料狀態差距：

\[
D_t=\frac{1}{8}\sum_i\|p^A_{t,i}-p^B_{t,i}\|_2.
\]

如果模型只有完全相同的輸入、沒有其他持久狀態，而且在 A／B 輸出相同的 \(\hat p\)，三角不等式要求：

\[
\frac{\mathrm{EPE}(\hat p,p^A)+\mathrm{EPE}(\hat p,p^B)}{2}
\geq \frac{D_t}{2}.
\]

這是兩個世界等權的**共同輸出誤差下限**，不是實測模型誤差；不代表每個世界個別都至少錯這麼多，也不是一般資料分布的 Bayes error。

| 物理來源 | 全部 25 個 fully hidden 幀：A／B 材料距離平均 | H9 輸入相同且 fully hidden 的 16 幀：共同輸出 EPE 下限平均 | f152：共同輸出 EPE 下限 |
|---|---:|---:|---:|
| seed41000 | 65.74 mm | 33.14 mm | 32.93 mm |
| seed41001 | 56.08 mm | 27.71 mm | 27.41 mm |
| seed41002 | 53.42 mm | 26.40 mm | 26.27 mm |

因此，若要判斷 hidden-state tracking，材料 GT 有明確可分的目標；單靠 fully hidden RGB loss 則沒有這個辨識能力，因為兩邊那時的 RGB 目標也完全相同。

## 5. 為什麼只評 reappearance 還不夠？

必須區分兩個問題：

**首次露出 f152：**H9 的輸入完全相同，物理 GT 差異很大，但整張 RGB 只有 1 個像素不同。兩邊 RGB pair MSE 約 `2.20–2.28e-6`（RGB 除以 255 後計算）。在共同輸出的假設下，其 RGB MSE 下限只有 pair MSE 的 1/4，約 `5.49–5.69e-7`。一個全圖 RGB 指標可能幾乎看不出這項物理差異。f152 不應被當成「已充分顯露物體」的強視覺測試。

**充分重現 f185–229：**形狀已不同，而且九張過去真實影像也已不同。三個來源在整段合格重現區間的 H9 精確相同輸入次數都是 **0**。模型可以使用最近露出的影像重新判斷 A／B，不一定需要遮擋前記憶。這不是證明近期資訊足以完美預測，而是指出「較早記憶不可或缺」的控制尚未成立。上述共同輸出下限不能當成這段 H9 模型必須承受的誤差下限。

另外，**native autoregressive IWS 的 generated latents 可能攜帶更早資訊**。本分析只證明真實 RGB／action 視窗相同，沒有比較模型 latent；不能從此宣稱 native IWS 的 H9 也必定失憶。具有 recurrent state 或 pre-occlusion cache 的模型也不符合「沒有其他持久狀態」的假設。

## 6. 對正式 A／B 的具體調整

以下是後續設計建議，尚未執行 learned-model 實驗：

1. **分開報 hidden 物理狀態、首次露出、充分露出後恢復。** 不把三段平均成一個 memory 分數。Hidden 段使用 evaluator-only 固定材料 XYZ；RGB 可作輔助，但不能代替材料身分。
2. **保留 teacher-forced 短視窗作資訊不足控制。** H9 在 f136–151 的碰撞段確實無法只由輸入區分世界；跟保留遮擋前資訊的 persistent memory 比較時，保持近期 RGB、actions、sampling stream 與目標相同。
3. **另外評固定起點的 open-loop rollout。** 在模型重新讀到可區分的 reveal RGB 前，保存各自的完整預測；不要一邊讀 GT reveal、一邊把後續成功全部算成遮擋前 memory 的貢獻。交換 memory、sham 與 wrong-world controls 也須對齊此介面。
4. **先確認對應 cloth domain 的 clean WM 品質。** 本次只有 GT；沒有把不匹配 domain 的官方權重直接當作合格 cloth baseline。Official PushT 的 pretrained／partial／full 收尾證據仍是[另一條已完成的實驗](PUSHT_PRETRAINED_OCCLUSION_V2_zh_TW.md)。

三組都是同一家族的 development sources，沒有 held-out model 成績或跨場景統計結論。這次可以主張「已驗證短觀測視窗的資訊衝突，並找到原 reappearance endpoint 的歸因限制」；**不能主張模型已有或缺乏物理記憶，也不能標示 E5／A／B 全部完成。** 從零訓練仍依你的要求等待 survey 確認。

## 7. 可重現性與完整數據

CPU step **6636604.10，COMPLETED 0:0，15 秒**；沒有使用 GPU。完整測試 **158 passed、2 skipped，4.80 秒，exit 0**。最初 `.9` 因 frozen cwd 的相對路徑錯誤，在讀來源資料前失敗；失敗 snapshot／log 保留，修正 ROOT 路徑後以獨立 attempt02 執行。發布前再從原始 NPZ 逐 byte 核對三個來源的全部 RGB equality timeline，並直接重算 f136／151／152／153／185 的 H9 輸入、目標像素差與材料距離。

來源 hash／frame mapping／點 ID 沒有改動。原數值與原圖保留在 `results/world_memory/cloth_identifiability_v1/`；發布圖只調整頁腳留白，未改數值或取樣。

- [完整報告與逐來源各 H 結果](cloth_identifiability_v1/report.json)
- [690 列逐來源／逐幀 CSV 與 metric 欄位](cloth_identifiability_v1/frames.csv)
- [獨立發布核對、實際 Slurm accounting、hash 與環境](cloth_identifiability_v1/publication_audit.json)
- [發布／獨立來源核對程式](cloth_identifiability_v1/publication_operator.txt)

CSV 的 `collision_H*` 空白表示該幀尚無足夠歷史，或未進入共同動作開始後的分析區間；不是失敗預測。`shared_output_*_lower_bound` 欄位均為「強制共同輸出」的條件式量；只有輸入相同且沒有持久 side channel 時，才能把它解讀為該介面的資訊限制。
