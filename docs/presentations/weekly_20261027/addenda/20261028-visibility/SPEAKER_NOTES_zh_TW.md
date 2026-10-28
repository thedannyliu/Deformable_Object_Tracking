# Visibility／MSAA補充：逐頁繁體中文講稿

一頁英文補充搭配V6主簡報。原主簡報45頁、codec兩頁與cloth一頁補充都保留；本頁是GT量測校準，不是新模型結果。

## 第1頁｜Visibility errors can come from sampling

我們原先要求至少四個確定可見的固定材料點，才能把重現區間納入評分。但「確定可見」原本是用投影後最近像素的深度，和材料點的精確深度比較；兩者不是同一條視線。這頁先說明量測器本身的一個問題，避免把它誤讀成環境沒有讓物體重現，或模型缺乏記憶。

先做不需要GPU的幾何核對：原有rope和rigid各三個開發來源，每段160幀、八個固定材料點、兩種board視圖，同時算材料精確射線與最近像素中心射線。MuJoCo native ray和獨立plane／box／capsule解析公式的30,720條交點距離都符合凍結容忍值；最大差約2.33e-11m。Rigid的第93和95幀，八個點其實都幾何可見，但原confidence只留下三個，其他五個落在ambiguous band。

為了定位原因，我們只重播同一份已保存狀態，不重新跑物理、不施加新動作、不使用world model。每個rigid來源固定看第0幀，以及它原先有效return區間結束後的第一幀。相機、state、points、硬體和renderer版本全部相同，只改4x MSAA和關閉MSAA。先驗證原設定：96個float32深度值和先前資料逐值完全一致，避免比較到不同的環境重播。

左邊是對同一整數像素中心射線的平均絕對深度差。原4x約1.886mm，關閉MSAA後約3.19微米。這是三個來源等權平均；每來源兩個固定幀、兩個board視圖、八個點，沒有把這些samples當成獨立場景做顯著性檢定。實際讀出的GL sample0位置是bottom-origin0.375、0.125，影像翻轉後，相對pixel center有正0.375個垂直像素位移，和保存深度反推的偏移一致。這個受控比較支持本管線的subpixel sampling會影響depth confidence，不能泛化到所有MuJoCo版本和硬體。

右邊是原邊界幀的可用點數。三個來源在4x設定下分別3、3、6個；關閉MSAA變8、7、8個；精確材料ray都是8個。第95幀還有一點ambiguous，因為即使沒有MSAA，最近整數像素也不是材料點本身。第125幀另有原物體面積284小於門檻285的問題，所以不能把所有失敗都歸因於MSAA。

結論是正式GT必須把連續材料visibility、raster confidence與object pixel coverage分開定義。這次原GT、原FAIL、原數值都保留，尚未追認rigid V7正式通過；需要新reference版本與來源驗證。Visibility分層、recovery eligibility與訓練使用的visibility auxiliary labels需要校準，但固定XYZ和舊all-point position error的數值定義沒變。官方實拍PushT的pretrained／partial／full RGB實驗沒有使用這套MuJoCo深度標籤，也沒有因本頁被改動。沒有新訓練，從零訓練仍等survey確認。
