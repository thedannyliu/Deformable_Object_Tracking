# Codec補充投影片：兩頁繁體中文講稿

此補充搭配V6主簡報；主簡報仍為45頁，最後兩頁44／45留給你的demo failure cases。本次使用小型addendum避免在接近quota底線時再複製整份PPTX。

## 第1頁｜Calibrate the readout before rejecting the codec

這頁更正原先對自然遮擋場景codec的判讀。左圖的source RGB完全沒有經過模型，是最直接的校準控制；但它的藍色IoU只有0.0309。原因是舊規則同時把灰藍色遮擋板也判成繩子。結果很反直覺：baseline把板子重建成錯誤的灰紫色，反而取得更高的0.1183；adapted更接近GT時，這個讀出分數變成0.0436。因此不能把低IoU直接解讀成繩索重建或encoder資訊失敗。

右圖改列新增的photometric診斷。全圖背景占比很大，單看全圖MSE不夠；所以用evaluator-only的真實geometry mask，把可見繩索與工具區域分開計算。每個eligible frame先平均，再對source平均，最後16個來源等權macro。可見rope MSE約從0.0600降至0.00245，工具從0.0960降至0.000505，全圖從0.00455降至0.000180。這些新診斷是看到資料後才增加的，原始gate與原始分數都保留，不能說原來的整體品質門檻已通過。這裡也沒有任何dynamics或memory新結果。

## 第2頁｜Decoder adaptation improves reconstruction

左圖按列看：原始RGB、baseline AE、decoder-adapted AE；按欄看相同source的0、52、120、159幀。這是自建MuJoCo簡單場景，不是官方實拍PushT。圖中橘色是pusher，細藍線是rope，灰藍是被動遮擋板。Baseline有明顯紫色色偏，adapted更接近原始顏色與可見rope彎曲。展示seed43000，但數值包含全部16個sources，沒有挑最好幀或最好source來計分；其他展示與全部影片在結果文件。

右邊列出能把改善定位到decoder的證據：10個encoder state tensors不變、全部2560張驗證RGB的encoder latents逐值相同、6個image-normalizer tensors相同；488個decoder tensors改變。模型比較的precision、GPU、sampling streams與decoder推論設定一致。可見繩索RGB誤差在16/16sources改善，macro約24.5倍。

最後要強調：每一幀重建時都直接讀到當前真實RGB，這是privileged current-image diagnostic。它沒有預測未來，也沒有證明遮擋期間保留hidden state；Stage1 checkpoint的dynamics未經本次訓練，不能拿它當WM baseline。新from-scratch計畫仍只是survey，等你確認後才啟動。
