# 前置診斷：物體為何沒有被正確預測？

2026-10-27。使用者觀察到Rope GT互動微弱、L0生成模糊與工具消失。這些問題若未定位，遮擋後失敗不能解釋為memory limitation。本診斷在看新輸出前固定以下選擇；不是新增memory方法，也不重訓既有模型。

## 問題與比較

| 畫面 | 可使用資訊 | 要定位什麼 |
|---|---|---|
| GT | MuJoCo實際RGB，供評分者參考 | 物體／工具實際有沒有移動或形變？ |
| AE | 每個時間點當下的實際RGB，encode再decode | 單張影像codec是否能保留物體與工具？這是privileged control |
| One-step | 每步重新取得真正的前9幀影像latent，再預測下一幀 | 乾淨歷史下的一步dynamics是否已出錯？相對原prefix forecasting有額外真實觀測，是privileged control |
| Open-loop | 僅frame23–31的實際影像，之後使用自己生成的latent | 即使一步合理，連續回饋是否造成漂移／崩壞？ |

AE使用當前RGB，因此其良好表現不能證明預測能力。One-step在時間t的歷史嚴格限t−9至t−1，沒有把當前答案latent送進dynamics；但它在32之後持續看到真實過去，所以也不能當同資訊條件下的競爭方法。Open-loop與原主實驗資訊相同。三種方法的decoder使用相同frame／sampling-noise streams；one-step與open-loop的frame32 latent必須逐值完全一致。

## 固定資料與設定

- 每類rigid／rope各取最低numeric seed的validation static、moving、contact source，依manifest選取；不依運動大小、影片美觀或任何模型分數挑例子。每類3個獨立來源，屬開發診斷，沒有群體顯著性主張。
- 每類使用training seed0的clean及occlusion-trained checkpoints；sampling seed0。每個source測L0與L18，共12cases／kind。訓練設定、checkpoint與原forecast caches維持不變。
- Prefix32幀、預測32–95共64幀；實際原生prefix使用23–31。128×128 RGB，時間間隔0.1s；影片只呈現32–95，10FPS。
- L18沿用合成ROI `[8:120,8:120]` 灰色127，於32–49開啟，並沿用7維actions中的已知遮擋bit。這裡仍不是自然遮擋測試；clean-trained模型的masked condition可能含OOD。
- 純FP32、TF32關閉、完整math SDPA。每case預期encoder105、dynamics128、attention1408、decoder576次；這些是三個診斷arm合計，不能拿來當單一模型推論成本。

## 保存、量測與判讀

保存三種方法全部64幀RGB與latent、source frame IDs、模型／輸入／程式hash、執行計數、每幀分數與H264預覽。先保存模型輸出，再讀物理GT作量測。位置GT不初始化模型或決定其輸出。

- RGB MSE：預測與該條件實際觀測RGB的pixel平方誤差；背景占比大，不能單獨判施物體正確。
- Object IoU：預測物體色彩mask與renderer實際物體mask的交並比；L18遮住的mask部分扣除。完全漏掉非空物體得0，兩者皆空時得1，故必須同時看object pixels分母。
- Object MSE：僅在實際可見物體pixels計算；分母為0時記null。
- Tool-color IoU／MSE：橘色閾值診斷，不是獨立標註的工具segmentation，也不是材料點3D準確率；無GT橘色pixels時MSE記null。
- Observed-latent MSE：與當前實際影像encoding的MSE；區分decoder顯示與latent dynamics誤差。它不是隱藏physical-state正確性的證明。
- GT運動：固定8點31→50／95的平均3D位移及投影pixel位移；32–95內pair-distance相對31的最大平均變化（只算不重複點對），另列全部contact frames與32–49有contact的frame數。

若AE已失敗，先處理codec；若AE合理但one-step失敗，先處理資料／dynamics學習；若one-step合理而open-loop失敗，才支持研究generated-history分布與閉迴路誤差累積。這些分類可能同時發生，不能用單一影片或顏色分數指定唯一成因。GT互動／形變本身若微弱，仍須建立新的development場景。此診斷不設定事後成功門檻，也不以舊test20002調參後重用為未看過的test。

程式入口：[foundation.py](../../../scripts/world_memory/foundation.py)。CLI：`foundation-check --config CONFIG --output OUTPUT --kind KIND --ffmpeg FFMPEG`。原始A／B／C研究需求仍見[有效性檢討](RESEARCH_VALIDITY_REVIEW_zh_TW.md)，不能由本診斷取代。
