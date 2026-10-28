# Cloth 左右摺疊：相同當前影像、不同 hidden material state 的 GT 場景

這一頁只報告 **MuJoCo 物理 GT 場景與獨立核對**，沒有 learned world model 的預測。三組開發來源皆已完成並通過預定的配對門檻。它把 Experiment B 的「相同遮擋影像下，隱藏摺疊配置不同」做成可重現的測試素材，但還不能說模型能分辨或記住它們。

**2026-10-28補充：[歷史視窗與目標可辨識性核對](CLOTH_IDENTIFIABILITY_zh_TW.md)。**三來源的 H9 過去真實 RGB＋actions 在目標 f136–152 完全相同；f152 只有 1 個目標像素不同。原充分重現段 f185–229 的近期觀測已不同，因此後段恢復不能單獨證明遮擋前記憶。此補充只有既有 GT 分析，沒有模型新結果。

## 先看影片

四欄依序是 **A 移除板子的參考／B 移除板子的參考／A 有板子的觀測／B 有板子的觀測**。四欄全是 GT；board-off 是分析者看 hidden state 的 privileged reference，未來模型的正常輸入應使用 board-on，不能把 board-off 偷餵入 memory。

- [Seed 41000，完整 230 幀](matched_cloth_v1/seed41000.mp4)
- [Seed 41001，完整 230 幀](matched_cloth_v1/seed41001.mp4)
- [Seed 41002，完整 230 幀](matched_cloth_v1/seed41002.mp4)

[Seed 41000：摺疊後／完全遮擋／重新出現關鍵幀](matched_cloth_v1/seed41000_keyframes.png)。藍色為 cloth、橘色是控制工具、灰藍色為固定遮擋板。場景是簡化的物理渲染，不是 photorealistic IWS 輸出。

## 這個配對怎麼建立？

A／B 使用完全相同的 MJCF、9×9 cloth mesh、材質、相機、81 個 vertex IDs、初始 qpos/qvel，以及相同 seed。四個暫時的 corner grasps 先做不同的摺疊操作：A 的左半邊蓋到右半邊上，B 的右半邊蓋到左半邊上；再把摺好的兩邊對齊。

在 source frame 75 同時釋放四個 grasps，**只關閉 grasp constraints，cloth 的 inextensibility constraint 持續開啟**。從第 75 幀起兩邊全部 action vectors 完全相同；共同的 pusher 由第 90 幀開始推動 cloth，穿過一塊一直存在的固定板子。板子不參與接觸碰撞，只擋相機視線，因此不需要根據物體位置開關遮擋，也沒有額外 occluder bit 通知模型。

這裡「同樣動作」指第 75 幀之後；第 75 幀之前的摺疊動作必須不同，才能製造兩個 hidden states。模型實驗若要交換 history，仍需設計交換範圍與 sham controls，不能把這個 GT 建構本身當成 history-swap 實驗已完成。

物理 timestep 是 0.001 秒，每個保存影格前積分 100 次，所以相鄰 source frames 約 0.1 秒；影片 10 FPS。相機 128×128、top-down，使用 pixel-center 63.5 的投影慣例。每個來源保留 230 幀，不刪失敗嘗試，也不重新分配材料點身份。

## 要驗證的假說與通過條件

目標不是讓 A／B 的圖片看起來很不一樣，而是讓它們在完全遮住時當前輸入相同，**同一組材料點身份的物理位置仍有差異**。因此驗收包含：

1. 相同 scene、初始狀態、釋放時間與第 75 幀後全部 actions。
2. 至少連續 10 幀 cloth 完全被板子遮住；保存的兩邊整張 board-on RGB 必須逐 byte 相同，包括桌面、工具與背景。
3. 重新出現至少連續 10 幀，具有足夠 cloth 像素與至少三個固定材料點可見，避免「板子看起來沒遮了，但 cloth 仍被工具擋住」的假恢復。
4. 完全遮擋與重新出現期間，8 個固定材料點的跨世界位置差異平均至少 2 公分；左右半邊的平均高度順序相反，且差異超過 2 mm。
5. Cloth edge 相對伸長誤差最多 5%，所有 mesh equality 持續啟用，狀態有限且不越界；不能讓 cloth 靠失去物理約束擴張成另一種物件。

## 完成結果

| 開發 seed | 完全相同 RGB／全遮擋幀 | 有效重現幀 | 遮擋時材料配置差異 | 重現時材料配置差異 |
|---|---:|---:|---:|---:|
| 41000 | 25 | 45 | 65.7 mm | 68.3 mm |
| 41001 | 25 | 45 | 56.1 mm | 50.4 mm |
| 41002 | 25 | 45 | 53.4 mm | 46.1 mm |

三個來源的全遮擋共同區間皆為 `[127,152)`，即 127–151，共 25 幀；有效重現為 `[185,230)`，即 185–229，共 45 幀。所有全遮擋幀的 **整張** A／B board-on RGB 均完全相同，不只是遮擋區相同。隱藏及重現時，A 左減右的材料高度差約 +9.5～+9.7 mm，B 約 −8.9 mm，摺疊上下層順序持續相反。

### Metrics 定義

- **Material configuration contrast**：固定 material vertex IDs `[18,22,26,36,40,54,58,62]`，同一幀計算 A／B 同身份點的 3D 距離，再平均 8 點與指定時間區間。這是兩個 GT 世界的配置差異，**不是模型 prediction error**，也不是找最近表面的距離。
- **Layer height order**：使用最初 mesh 的左右材料分區（vertex IDs 0–35 與 45–80），比較平均世界座標 z。分區不隨視覺形狀重命名；符號相反支持同一材料的上下順序不同。
- **Full RGB equality**：每幀 128×128×3，所有像素所有通道逐 byte 比較。Full interval 要求 A／B 差異 pixel count=0。
- **Edge strain**：每條 edge 的目前長度除以 rest length，再減 1 取絕對值，對所有 edges 取最大。這是物理 GT 的約束檢查，不是 world model 的 shape score。
- **Point visibility**：相機到固定材料 vertex 的線段，先查 cloth 自身其他 triangles，再查 MuJoCo native geometry rays，另檢查 FOV。這是 ray geometry visibility，沒有從模型預測或未來影格猜 visibility。

## 獨立核對範圍

獨立程式重放六個世界全部 qpos/qvel/mocap/equality states，重算 81 vertices、固定材料點、camera projections、208 edges strain、board rays、自遮擋與 native-geometry visibility：22,080 個 visibility、11,040 個 self-occlusion、111,780 個 board-vertex labels 全部相同；vertices／投影／strain 與保存結果最大差異皆為零。三支影片皆完整解碼 230 幀，檔案 hash 也符合。

這個核對程式用獨立的 plane intersection＋Gram barycentric 計算 triangle hit，沒有直接呼叫主要 renderer 的 triangle intersection helper。**Segmentation masks 僅做保存陣列的 readback，沒有再次渲染 segmentation**；這個限制記在 audit JSON。整張 RGB equality 與所有 vertex 的 camera-box intersection 則有獨立核對。

前面兩次失敗也保留：V1 曾誤關 mesh equality，cloth 不合理擴張，已標 invalid；V2 仍因最大 edge strain 6.26% 超過預定 5% 而失敗；V3 收緊 solver constraint 參數，沒有放寬 5% 門檻，才通過。不能只留最後通過版本、隱去這些修正。

## 可以主張到哪裡？

**可以：**現在已有三組開發 GT 配對，能製造相同當前遮擋影像／相同後續動作，卻有不同且持續到重現的材料配置與摺疊順序。這是做 Experiment B 的必要素材。

**尚不可以：**還沒有 learned cloth model 的 clean-generation gate、A／B 各自正確的 hidden prediction、history/memory swaps、sham／wrong-anchor controls 或 held-out 評估，因此不能宣稱模型有或沒有物理記憶。生成 latent 可以保留無法從當前 RGB 看出的資訊；不能因當前圖相同，就先假設 native IWS 的 latent history 也相同。

下一步需先通過匹配 cloth domain 的 codec／clean-dynamics gate，再比較正常 history、short/corrupted history、persistent pre-occlusion memory 與跨世界交換。既有 scratch 生成失敗不會被這份 GT 報告自動修正。

[完整 audit](matched_cloth_v1/audit.json)・[原 renderer 報告](matched_cloth_v1/primary_report.json)・[物理報告](matched_cloth_v1/physics_report.json)・[CSV](matched_cloth_v1/summary.csv)・[核對程式](matched_cloth_v1/audit_operator.py)・[場景／動作程式](../../../scripts/world_memory/cloth_counterfactual.py)・[影像與 visibility 程式](../../../scripts/world_memory/cloth_counterfactual_render.py)
