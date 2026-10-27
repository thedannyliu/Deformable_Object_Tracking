## 第 27 頁｜Pretrained initialization: a matched comparison

**這頁要傳達：**新完成的公平初始化比較：rigid 顏色 overlap 改善，rope 下降，並沒有修好所有生成問題。

**可直接講：**

這是 V1 之後新完成並核對的結果。先前我們發現 scratch dynamics 在沒有遮擋時就有問題，因此這次直接測試：如果保留官方 pretrained dynamics，再用完全相同的 simulation 資料與訓練預算適配，clean prediction 會不會改善？

兩邊每類都是相同順序的六百個 train sources、training seed 0、三千個 updates、batch size 4、十-frame clips、H200 BF16 mixed 訓練。Encoder、decoder 與 normalizer 完全相同且凍結；我們實際逐 tensor 核對，每類五百六十六個非 dynamics state tensors 全部相等。所以這次主要比較的是 dynamics 初始化，而不是再換一套資料或 codec。

右邊這個模型不是原封不動的 released IWS。初始化時保留二百一十三個 pretrained state tensors，另把 action projection 的八維輸入依正規化後的角色轉成七維，再 fine-tune。這個 mapping 沒有完整校準實際機器人與 simulation 的物理座標，simulation AE 的 latent 座標也可能與 released encoder 不同，transfer 有沒有用必須看實驗。

這張表固定使用每類三個既有 validation sources：static、moving、contact 各一個。每支 native forecast 都只看到 f23–31 的實際 RGB，再生成 f32–95，相同 actions、相同 sampling streams，完全沒有灰幕。數字顯示 rigid 三個來源的 object IoU 都提高，rope 三個來源都下降；因此這不是一個所有情境都成功的 warm-start。

Tool 欄只算有橘色 GT pixels 的 frames；沒有 GT 工具的 static／moving 顯示 N/A。原始 IoU 在雙方皆空時為 1，不能把它當成工具追蹤滿分。所有 missing predictions 仍會在 GT-present frames 得 0。

獨立驗算核對一萬六千八百九十六個逐幀數值、來源與 checkpoint hashes、AE 完全一致，以及全部六支比較影片的解碼。這支持數值可信，仍不代表六個 development sources 足以建立一般性結論。接著直接看兩類影片。

**畫面操作／補充：**先指出左半 object 的三個 rigid 改善與三個 rope 下降，再解釋 Tool N/A。IoU 是顏色區域 overlap，不是 photorealism、材料點 identity 或 memory accuracy。

## 第 28 頁｜Rope: scratch vs pretrained initialization

**這頁要傳達：**所有三個 rope 開發來源都展示；不能因 contact 起初比較像，就忽略長期仍然失敗。

**可直接講：**

這頁的三支影片分別是 static、moving、contact，每支裡面依序是 GT、scratch dynamics、pretrained init 加相同 fine-tuning。三個來源都是預先固定的，沒有從多個例子挑出最漂亮的影片。

Static 的 object IoU 從約 0.658 降到 0.210，moving 從 0.121 降到 0.077，contact 從 0.675 降到 0.586。這表示在這三個來源上，單純保留 pretrained 初始化沒有改善藍色繩子區域的吻合度。

Contact 的影片還提供另一個面向。Pretrained-init 模型起初比較能把兩個橘色工具生成出來，工具顏色 IoU 也從 0 提高到約 0.088。但後面工具仍會消失，所以不能因為前幾張看起來較好就說 dynamics 已經修好了。

這也說明我們為什麼同時保留 object 與 tool-color readouts。只看工具可能看到部分改善，只看繩子的 overlap 則看到下降；兩者都不足以完整代表物理狀態。更何況這一批沿用舊 simulator，原 GT 的接觸與形變較弱，因此它是 generation diagnosis，不是新的自然遮擋研究結果。

接下來的方向不能只憑這三個例子猜原因。可能需要檢查 action semantics、適配後 latent 座標，以及短 clip 訓練如何支撐長 rollout；在進一步 memory 比較之前，仍應先建立可用的 clean baseline。

**畫面操作：**三支都可播放，尤其暫停 contact 的 f32、f50 與 f95 看工具是否仍在。每支都是 10 FPS inspection preview；未新增 GT interpolation，也未用 future GT 修正模型。

## 第 29 頁｜Rigid: scratch vs pretrained initialization

**這頁要傳達：**量化改善確實存在，但不代表剛體形狀與動態已物理正確。

**可直接講：**

Rigid 這頁與前一頁完全相同的比較方式。Static object IoU 從約 0.272 提高到 0.893，moving 從 0.078 提高到 0.293，contact 從 0.185 提高到 0.446。三個預先固定的來源都改善，所以保留 pretrained dynamics 對這組 rigid adaptation 確實有正向證據。

不過，0.893 的 static 不能代表 moving 和 contact 也已經學會；moving 的 0.293 仍然很低。顏色 IoU 主要量紫色區域在哪裡、大小是否吻合，並沒有要求 T 形的 stem 和 cap 一定維持剛性連接。

在 contact 影片後段，新的模型雖比 scratch 保留更多紫色物體，仍會把 T 形拆成不連續的片段。這是人工從 keyframes 直接觀察到的形狀問題。因此我會把這個結果描述為「rigid clean-generation 的某些像素指標改善」，而不是「world model 已經懂剛體物理」。

這個區分對後面的 memory 研究很重要。如果物體即使可見也會在 open-loop 中破碎，遮擋後的 state error 就仍混有基本 dynamics failure。現在合理的下一步，是保留這個比較結果，繼續把 clean competence 與自然遮擋場景驗收補齊，再做因果記憶介入。

**補充／轉場：**沒有用單一 training seed 或每 regime 一個來源建立統計顯著性的宣稱。下面的新頁是「資料場景的進展」，也不等於模型成功。

## 第 30 頁｜Natural occlusion: development gate

**這頁要傳達：**自然遮擋的物理與幾何開發有具體進展；query-ray gate 與真實 pixel visibility 仍分開。

**可直接講：**

這頁報告新的場景建置，不是 learned model 的預測結果。我們在三維場景中加入固定、沒有碰撞效果的遮擋板，讓物體真的從板子前方移進遮擋區，再被推到另一側。Clean 與帶板版本以相同 actions 重播，用來確認遮擋物沒有改變物理軌跡。

開發過程中的失敗全部保留。早期球形工具與小圓柱推不動完整繩子，後來近端圓柱會滑開；寬推板可以讓繩子通過，但起初形變不夠。這一輪增加左右工具的 action-only phase offset，才讓繩子有足夠形變，而不是只做剛性平移。這些修改都使用 development seeds，不拿正式 test 來挑場景。

本頁的十二個 cases 包含九個 rope、三個 rigid。九個 rope 都通過這一階段的 physics／query-ray gates，預先排序的第一個候選也在三個 development seeds 全部通過；rigid 三個都還沒有通過全部門檻，所以沒有合格的 rigid candidate。

門檻包括：前 32 frames 的八個 query rays 不被板子遮住、至少十個連續 full-query frames、至少十個連續重新可見 frames、隱藏期至少三公分位移、rope 至少一公分的平均 pair-distance change，以及有限、有界、沒有 simulator warnings、clean／board physics 一致。

但八個 query rays 都被擋住，不代表整個物體的每個像素都消失；沒有被板子擋住，也不保證沒有工具或自我遮擋。因此 renderer segmentation、depth visibility 與整體 pixel coverage 是下一個獨立門檻，這頁沒有把它假裝成已完成。只有資料有效、模型的 clean baseline 也過關後，才會把自然遮擋接到 A／B／C memory experiments。

**補充：**九個 rope cases 是三個候選設定乘三個 seeds；不是九個全部不同的獨立場景 family，也不是九個模型成功。這頁的「passed」只指表明的場景開發門檻。

