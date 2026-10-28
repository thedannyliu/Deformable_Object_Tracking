# Weekly progress V10：51頁繁體中文講稿

合併已驗證的codec2頁、cloth1頁、visibility／geometry2頁；最後50／51頁保留給你的demo。原數字與38支影片保留，校準範圍與未完成項目另有明確說明。從零訓練仍等待survey確認。

## 第 1 頁｜Tracking Under Occlusion

**這頁要傳達：**這週把真實影片追蹤評估，接到可控制歷史資訊的 world-model 實驗；核心問題是同一個物理狀態是否持續存在。

**可直接講：**

這週的進度分成兩部分。前半部先回到我們之前手動標註的六支影片：三支 deformable、三支 rigid，把目前完成的模型放在同一個評分流程下，並且直接看它們追蹤的點有沒有跟著原本的材料位置走。後半部則進入 IWS：當影像一段時間看不到物體時，模型能不能靠之前的資訊維持正確的物理狀態？

我想強調，我們關心的不只是畫面裡某個看起來合理的點，而是「原本指定的那個材料點」。布翻面或摺疊之後，新的可見角落不一定是原來的材料角落。同樣地，world model 生出一張像真的圖，也不代表裡面的物體位置與形狀符合這次實際的物理過程。

所以這份報告會把三種東西分清楚：已核對的量化結果、從影片直接看到的現象，以及還需要控制實驗才能確認的解釋。這週已經找到幾個很明確的失敗，但目前還不能把它們全部命名為 memory capacity 不足。

**畫面操作／轉場：**沿著三個方塊說明「六片 audit → IWS diagnostics → causal memory tests」。接著說：「先看目前完成的全部數字，再挑幾個模型看影片。」

## 第 2 頁｜Six videos, twelve primary settings

**這頁要傳達：**12 個主要設定的完整數值；先讀每片，再讀 macro，並留意時間資訊差異。

**可直接講：**

這張表是十二個主要模型設定在六支影片上的 PCK@4。Paper、Shirt、Wipe 是 deformable，Block、Tray、Cube 是 rigid。每個格子都使用相同的人工作為參考，沒有為了不同模型換 GT。

PCK@4 的意思是：先把 x、y 座標各自換算到 256 的座標尺度，再看預測與 GT 的二維距離是否嚴格小於 4。這不是原始高解析度影片裡固定四個 pixels，也不是誤差的平均值；它是通過這個距離門檻的比例。最右邊 macro 是先算每支影片的分數，再讓六支影片各占六分之一，避免 Shirt 標註比較多就主導整個結果。

在這六片中，TAPTRv3 的 macro 約 70.06%，Chat UI GPT 6 high 約 66.13%，Track-On-R 約 63.39%。但這裡不能直接宣布誰是一般性的 SOTA，因為各模型能看到的時間資訊不同：Chat 一批可能同時看到幾個稀疏 target images，offline 模型也可能看到未來 RGB；嚴格 causal 模型在當下看不到之後的影像。

我更想請大家看每一欄的差異。例如某模型在剛體上很高，在擦桌子的布上卻接近失敗，這表示一個 macro 可能把很不同的行為平均在一起。我們接下來的影片與 controlled experiments，就是要把這些差異拆開。

**畫面操作／補充：**先指 PCK@4 與 Access，再指 Macro。這是單一人工標註、稀疏 2D development reference；六片的物體、動作、攝影與標註密度不同，不能由兩類平均差直接推論「形變造成失敗」。

## 第 3 頁｜Sampling, support, and incomplete settings

**這頁要傳達：**額外控制組與未完成項目都留下；N/A 與低分是不同的事情。

**可直接講：**

除了前一頁的主要設定，我們還做了一些比較條件，這頁把它們完整列出來。第一組是 TAPTRv3、SPOT、MFTIQ 的 chat-sparse 版本，也就是只給它們 Chat 使用的那些取樣影像。這能幫助我們檢查「是不是只是因為輸入影像比較稀疏，所以分數不同」。

不過，相同取樣影像不等於所有資訊都相同。Chat 仍然可能在同一批裡看到時間較晚的 target image；tracker 的 sparse 版本仍按自己的更新流程執行。模型容量與 compute 也沒有因此變成相同。因此這是 sampling control，不是 architecture 或 memory 的單因子因果比較。

另一組是增加 support points 的設定。它們額外加入六十四個 queries，可能提供不同的空間支援，但 query budget 也確實增加了，所以必須獨立列一行，不能混成原模型的同預算替代品。

最後，只有一支影片的歷史 CoTracker3 offline 結果不能算六片 macro；ReTracker 因為權重取得失敗沒有完成推論，應標 N/A，不能填成零分。這個區分很重要：零分表示模型真的執行並失敗，N/A 表示我們沒有可評分的完整結果。

**轉場：**「表格告訴我們哪裡有差異，接下來在同樣的三個場景直接看差異長什麼樣子。」

## 第 4 頁｜Chat UI GPT 6 high

**這頁要傳達：**Chat 的視覺追蹤能力與它的輸入條件；不把 UI 名稱當成已確認的 API 模型身分。

**可直接講：**

這頁是 Chat UI GPT 6 high 在 Paper、Shirt、Tray 三支影片上的結果，後面每個模型頁也都使用這三個場景。綠色圓圈是人工 GT，粉紅色加號是模型判斷可見時的預測，灰色叉號則保留模型判斷不可見時的位置。我們保留灰色座標，是為了避免模型只要把 visibility 關掉，錯誤就從畫面上消失。

這三片的 PCK@4 分別約 84.81%、51.71%、92.37%，六片 macro 是 66.13%。這說明它在部分場景能提供很好的稀疏定位，但不是每種 deformable motion 都一樣有效。

看影片時，我會請大家對照同一個 point ID：它是否一直跟著原本的位置，還是後來落在另一個看起來相似的角落？對 Shirt 尤其要注意，點落在衣服表面並不等於材料身分一定正確。

這裡的名稱是實驗使用者回報的 Chat UI label，沒有額外宣稱它對應哪一個 API model ID。輸入是一批最多六張 target images，因此可能利用 batch 內較晚的影像；它不是一個只看當前 frame、連續運行的 causal tracker。

**畫面操作／補充：**影片只顯示實際有標註或 query 的 frames，以 2 FPS 方便檢查，沒有插值 GT，也不代表原影片的物理速度。若被問 GPT 是否「記得遮擋物體」，回答目前這些稀疏點分數還不能隔離 memory 機制。

## 第 5 頁｜TAPTRv3 R18

**這頁要傳達：**目前六片中很強的 causal baseline，但不能只憑跨模型結果把優勢歸給 memory。

**可直接講：**

這頁換成 TAPTRv3 R18，場景、GT、顏色定義都與前一頁相同。它使用全部影格的 causal streaming 設定，也就是更新當下不使用之後的 RGB。在我們測過的 native causal 設定裡，它的六片 macro 最高，約 70.06%。

Paper、Shirt、Tray 分別約 81.01%、65.58%、71.76%。這裡值得注意的是，較高的整體 macro 不表示每一片都贏。例如 Tray 的數字和 Chat 不同，Shirt 又呈現另一種分布；所以我們需要保留逐片結果，而不是只挑一個總分。

播放時可以對照遮擋前後：同一個 query 再次可見時，預測是否回到原材料位置？如果追到另一個同色區域，即使仍在物體上，也不能算完整解決材料點追蹤。

實作方面，這次使用 released R18 streaming path，MSDA 使用 PyTorch reference 路徑；upstream 的 global matching 還標記為 TODO。我們報告的是這個實際執行的版本，而不是把論文所有可能功能都假定已啟用。

**補充／轉場：**不能說「TAPTRv3 的分數較高，所以 long memory 已證明有效」；沒有同 backbone、同訓練與 compute 的 memory on/off 消融。接著用一般 causal tracker 對照。

## 第 6 頁｜Track-On-R

**這頁要傳達：**強的一般 causal baseline，並示範為何要看每片行為。

**可直接講：**

Track-On-R 的六片 macro 約 63.39%，是這次 audit 裡表現較好的 general causal baseline。這頁三片的分數是 Paper 約 65.82%、Shirt 約 69.16%、Tray 約 66.41%。

特別是 Shirt，這個設定的分數比前面幾個例子還高；但 Paper 和 Tray 並沒有同樣的相對優勢。這提醒我們，一個模型在某種 appearance 或運動下較好，不等於它在所有形變或遮擋情境都較好。

影片中我想檢查三件事：點是否跟著物體動、是否停在背景上，以及遮擋或形變後是否改附著到另一個合理但錯誤的位置。這些現象對提出下一個假說很有用，但單靠畫面無法唯一定位成 memory、matching 或 visibility 的問題。

Track-On-R 有 causal recurrence 的資訊路徑，不過我們這裡沒有在相同模型中把 recurrence 拿掉、再維持其他條件不變。所以這頁可以支持「這是一個值得保留的強 baseline」，還不能支持「分數差完全來自 recurrent memory」。

**畫面操作／轉場：**使用相同 Paper／Shirt／Tray 順序；可以在同一個 GT frame 暫停，避免因播放到不同時間誤判。下一頁再加入另一個 causal reference。

## 第 7 頁｜TAPNext++

**這頁要傳達：**相同模型在不同片中的差異，與材料點、背景點、相似位置的區別。

**可直接講：**

TAPNext++ 也是使用全部影格的 causal recurrence 設定。它的六片 macro 約 54.68%，這頁 Paper、Shirt、Tray 約為 32.91%、64.33%、55.73%。

可以看到，Shirt 的表現相對較好，但 Paper 明顯較低。這種跨影片的不一致，讓我們不能只用「deformable 比 rigid 難」作為完整解釋。影片本身的運動速度、紋理、遮擋、點的位置與大小，都可能影響結果。

我會用綠圈與預測符號的相對位置來讀這頁，而不是先看軌跡是否平滑。一條很平滑的軌跡，可能只是一直停在桌面；一個點一直落在衣服輪廓內，也可能已經換成另一塊材料。真正要評的是同一個 point ID 在相同時間的定位。

因此，這頁提供的是失敗型態檢查的材料。若要更進一步說是 temporal context 太短，就要在相同 scene、actions、seed 下只改變可使用的歷史，這也是後半部 IWS 實驗的動機。

**補充：**不要從插播影片估計 recovery latency；這裡只有稀疏 GT timestamps，兩個標註之間何時恢復並不知道。

## 第 8 頁｜BootsTAPIR

**這頁要傳達：**offline future access 是重要實驗條件；仍保留有代表性的 general tracker 對照。

**可直接講：**

BootsTAPIR 在這個設定中是 offline tracker，可以使用整段序列，包括當前 frame 之後的 RGB。六片 macro 約 55.13%；Paper、Shirt、Tray 約為 55.70%、54.98%、64.12%。

它與前幾頁 causal trackers 的差別，不只是模型名稱。離線方法可以利用之後重新出現的物體來幫助推斷先前的位置，而嚴格 causal 方法在當下沒有這個資訊。所以分數可以並列作為實務參考，但不能把差異當成完全相同資訊下的架構比較。

即使有 future RGB，也不保證原材料點一定能找回來。對衣物或紙這類可能翻面、遮擋、改變局部外觀的物體，之後看到一塊相似區域仍然可能對錯材料位置。這也是我們為什麼堅持固定 query 身分，而不是每次重新選一個看起來合理的點。

把這幾頁放在一起，可以得到一個實用的結論：目前有多個值得比較的模型，但沒有任何一個跨所有場景都穩定解決問題。我們接著看一個所有模型都很困難的例子。

**畫面操作：**仍使用同一批保存的 predictions 與原 GT；簡報產生時沒有重跑模型，也沒有依影片外觀修正座標。

## 第 9 頁｜Wiping remains a shared failure case

**這頁要傳達：**所有模型共享的困難案例值得研究，但它還不是已隔離的 memory failure。

**可直接講：**

這頁把擦桌子這支影片獨立拿出來，因為前面的三片視覺例子沒有包含它，但它其實是我們最一致的失敗之一。這支影片在 query 之後有四十九個有效、GT 可見的位置樣本；主要模型的 PCK@4 都很低，最好的也只有幾個百分點。

這個結果表示，即使某模型在 Tray 或 Cube 很好，在原始布料材料點需要跨越手部互動與形變時，仍然可能失敗。只看六片 macro，容易低估這個問題。

但是，我們現在還不能說「擦桌子失敗證明模型沒有長期記憶」。這片同時改變了物體、紋理、動作、遮擋以及攝影條件，並沒有把這些因素各自控制住。再加上標註是稀疏的，不能確定模型在兩個標註之間何時遺失、又何時恢復。

所以這一頁比較像是研究問題的來源：當當前外觀不足以唯一決定材料狀態時，歷史資訊有沒有幫助？要回答它，我們需要一個能固定場景與動作、能知道真實隱藏狀態，而且能直接干預歷史資訊的系統。接下來因此進入 IWS。

**補充：**若被問要不要刪掉這片避免拉低平均，回答不應刪；它是原先固定的六個 development sources 之一，也是最有研究動機的負結果。

## 第 10 頁｜What does IWS predict?

**這頁要傳達：**encoder、sliding latent history、action-conditioned dynamics、decoder，以及 generated state 的回饋路徑。

**可直接講：**

IWS 的流程可以先看成這五個方塊。RGB 經過 encoder 變成 latent；dynamics 使用最近一段有時間順序的 latents，加上 actions，預測下一個 latent；decoder 再把它還原成我們看到的生成影像。

最重要的是下面這條回饋路徑：新生成的 latent 會放回 sliding history，下一步再用它繼續預測。因此模型在 open-loop rollout 中，後面使用的歷史會越來越多是自己生成的狀態。

目前稽核的設定有效 history 是九個 slots。但九個 slots 不等於物理記憶最多只有九個 frames，因為新的 latent 理論上可能把更早資訊摘要後繼續帶往未來。反過來，能生成合理影像也不表示它真的保存了正確的材料位置；需要額外量測。

還有一個重要區別：released IWS 不會直接吐出我們要追的八個材料點 XYZ。主要輸出仍是 latent 與 RGB。後面 E4 的 probe、E6 的 state heads，是我們另外訓練的讀出器。讀出失敗可能來自 representation，也可能來自讀出方式，不能直接把兩者等同。

**畫面操作／轉場：**指 dynamics 的 actions 入口，再指回到 latent history 的箭頭。「先看官方 released checkpoint 在原始 domain 的輸出，再說明為了取得 physical GT 我們新增了哪些設定。」

## 第 11 頁｜Released IWS in its original domain

**這頁要傳達：**這才是完整官方 pretrained checkpoint；與後面的 simulation-trained model 分清楚。

**可直接講：**

這兩支影片是完整 released weights 在官方原始機器人資料 domain 的輸出，分別是 Rope 與 PushT。它們從已經完成稽核的 E1a caches 取出，固定使用 episode 0、sampling seed 0、history 9，沒有從多個輸出中挑最漂亮的一支。

這裡要注意初始化方式：只有最開始的實際 frame 0 進入模型，接著連續生成。投影片顯示的 frames 32–95 開始之前，1–31 已經是生成的，所以這不是每一步都用當前真實影像修正的 teacher forcing。

Action conditioning 來自影像時間點對應的 recorded robot forward kinematics。這表示我們是在 replay 固定的條件，不是把新 policy 放到真實機器人上測試任務成功率。

從影片可以看到模型仍保有原始場景的實拍外觀，但位置、形狀仍可能與 GT 不一致。這頁可以證明 released model 的執行路徑與影像生成確實存在，不能與後面的簡化 MuJoCo 模型直接排一個好壞名次，因為輸入 domain、actions 與模型適配方式都不同。

**補充：**若被問先前「WM native」是不是這個模型，明確回答不是。先前 simulation 的 native 只表示沒有額外 E6 memory，不代表使用完整 released dynamics。

## 第 12 頁｜Two domains, two distinct evidence paths

**這頁要傳達：**官方資料的工程驗證，與為了 physical GT 自建的實驗，是兩條不同證據路徑。

**可直接講：**

這頁把整個 E0–E6 分成兩條路徑。E0 到 E2 使用完整 released checkpoint 與官方資料，先驗證 headless execution、actions、有效歷史與觀測注入流程。這部分主要回答「我們是不是在正確執行既有模型，以及操作歷史後會發生什麼」。

E3 之後為了取得精確的材料點身分、XYZ 與可見性，引入了可控制的 MuJoCo simulation。原本的做法是把官方 rope encoder／decoder warm-start 後適配五百個 updates，再讓每類 dynamics 從隨機權重訓練三千個 updates。

因此這裡的 WM native 是自建 simulation-trained IWS 架構、沒有加 E6 residual memory，不是官方 released weights。這個來源差異必須清楚揭露，否則會把自建 baseline 的問題錯誤歸到官方模型身上。

我們最初確認了 physics 穩定與 AE reconstruction，但對 clean long-horizon generation 的門檻不足。後來 Rope 與 Rigid 的 L0 影片都出現明顯問題，所以 E4–E6 即使有真實數字，也要重新限制科學解讀：目前它們是這批 checkpoints 的診斷，不能直接代表 IWS 的一般 memory 能力。

**轉場：**「先看仍然有效的官方模型歷史長度結果，再進入受 baseline 品質限制的 simulation 診斷。」

**本次驗證範圍：**補充目前已完成的初始化對照：另外兩個 fit 使用 released rope dynamics 初始化後再做 simulation fine-tuning，仍不是原封不動的官方權重。後面第27–29頁會把這個條件與 scratch 分開。新自然場景 decoder-only fit 只改善當前 RGB 重建，也不能替代 clean native dynamics。

## 第 13 頁｜More context improves released-model prediction

**這頁要傳達：**較多 temporal context 改善這些官方資料上的 RGB prediction；不是 memory capacity 的定量證明。

**可直接講：**

E1 把有效 context 設為一、二、五、九個 slots，在 released checkpoints 上比較 RGB prediction error。每個 task 有五個獨立的 development source episodes，各使用三個配對 sampling seeds。

圖的方向是誤差越低越好。PushT 的一個 slot 平均 RGB MSE 約 0.01146，九個 slots 約 0.00248；Rope 則約從 0.00989 降到 0.00320。因此在這組設定中，較多歷史資訊確實改善影像預測。

但這裡有兩個限制。第一，截短 context 的同時也截短了 action history，所以它是 image 與 action 的聯合 temporal-context 介入，還不能說改善完全來自視覺記憶。第二，三個 sampling seeds 是同一來源的生成重複，不會把五個獨立 episodes 變成十五個獨立物理場景。

RGB MSE 也只表示影像像素更接近，不能保證隱藏材料點的物理位置正確。這個結果讓我們有理由繼續研究歷史資訊，但沒有告訴我們記憶容量的上限，也不能從 Rope 與 PushT 的數值差直接推論 deformable 一定需要更多 memory。

**畫面操作／轉場：**指 H=1 到 H=9 的趨勢。「接下來要小心：把畫面蓋住與真的改變 history，是完全不同的操作。」

## 第 14 頁｜Masking outputs is different from changing history

**這頁要傳達：**P0、P1、P2 的資訊路徑不同，不能全部叫同一種遮擋。

**可直接講：**

P0 只改輸出的顯示畫面，例如把一塊區域塗灰，模型內部的 latent history 完全不變。這個操作主要是工程控制，我們也檢查了被覆蓋與未覆蓋版本的 latent 沒有因為顯示操作而改變。單看這種影片，不能說模型經歷了觀測遮擋。

P1 是先產生並保存當前 prediction，再把實際 observation 寫入 history。這個 observation 可以是完整 RGB，也可以已經被 mask。先評 prediction、後注入 observation，目的就是避免把當前答案放進輸入後再說自己預測正確。

P2 則是後來 simulation 中的 native open-loop forecast：從 prefix 啟動後不再接收實際 RGB，actions 裡還有一個事先宣告遮擋時程的 bit。Mask 結束時，模型也不會自動看到真實重新出現的物體，只是條件改變後繼續生成。

E2 在官方資料完成八十四個 observation-injection branches；與 E1 合計的二百四十個 branches 已做 artifacts 與 protocol audit。不過，這些是不同介入，不等於自然環境裡物體真的被三維幾何遮住。

尤其是如果介面把所有 history slots 都強制換成同一個 masked observation，兩個場景之後輸入相同是我們施加的結果，不能再把輸出相同當作模型自己「忘記」的發現。

**補充：**灰色輸入也可能改變資料分布。原 M-occ 的 AE 與 dynamics 訓練看過同樣灰幕，因此不能說完全沒看過；長遮擋與自生成 history 的 shift 仍未被排除。

## 第 15 頁｜State readout did not beat simple controls

**這頁要傳達：**E4 是有稽核的負結果：目前的 generated-bank probe 較差；不等於 latent 完全沒有資訊。

**可直接講：**

E4 想回答的是：當 IWS 在生成時，我們能不能從它保存的 latent history 讀出八個材料點的物理狀態？做法是固定 world model，用 training split 訓練較小的 readout，再和簡單控制組比較；主要 comparator 只用 validation 選擇，最後才到 test 評分。

這張圖畫的不是準確率，而是「bank probe 的 normalized clipped 3D EPE，減去 selected control 的誤差」。所以正值代表 bank probe 比控制組更差，不能把柱子越高讀成越好。L18 條件下，Rigid 的差值約 +0.424，Rope 約 +0.198，source-level confidence intervals 都在零以上。

每類有一百個獨立 test sources，三個 training seeds 先在同一 source 內平均，再估計 source-level 的配對不確定性。也就是說，不會把同一個物理場景的重複模型當成新增三倍資料。

可以下的結論是：對目前這些 checkpoints、feature pooling、readout family 與訓練預算，這個讀出方法沒有超過控制組。但 probe 失敗並不能證明 representation 裡完全沒有狀態資訊，也可能是資訊被我們的 pooling 丟掉，或 readout 不夠適合。更何況 clean generation 本身也不夠好，所以不能把負結果唯一歸因於 memory capacity。

**畫面操作／補充：**先說清楚正負方向，再讀兩類差值。這是正規化且有 clipping 的誤差，不是公尺；不要把 0.424 說成 42.4 公分。完整統計程序放在第 25 頁。

**本次驗證範圍：**這張主要數字是對所有八個固定材料點計分，不以 visibility 篩掉位置誤差。後續發現的 raster confidence／geometry phase 問題不會改寫這些已保存的 all-point 數值，但 visibility 分層與 recovery eligibility 必須另行校準。這裡也沒有新的自然遮擋 memory 結論。

## 第 16 頁｜No semantic rescue from history interventions

**這頁要傳達：**有執行 memory/history 的介入，但目前沒有可靠的「正確記憶帶來正確結果」證據。

**可直接講：**

E5 往因果方向多走一步：不是只讀 latent，而是直接交換或插入歷史資訊。每類有四十組成對 worlds，它們的初始物理狀態不同，但在 masked 區間讓 observation 與後續 actions 對齊。我們比較 older-slot swap、full swap、sham，以及插入先前真實觀測過的 anchor。

最有意思的檢查是正確 anchor 與錯誤 anchor：如果模型真的利用了對應的過去物理狀態，正確的資訊應該產生更符合該世界的結果。這裡展示的是遮擋結束後 frames 72–95 的 normalized clipped state error。

目前兩種 anchor 的誤差幾乎相同。例如 Rope 約 0.267925 與 0.267926，Rigid 也都約 0.606299。因此這批結果沒有顯示可靠的 semantic rescue。Sham 和 full-swap 等工程 invariants 有檢查通過，但那只代表介入實作符合定義，不代表介入得到我們希望的語意效果。

還要注意，這裡 anchor 是在一個指定時間插入一次，不是把遮擋前資訊持續保留、每一步都可以讀取的 persistent memory。而且原 baseline 已經不準，這會限制介入的可解釋性。這也還不是後來提出的 cloth 左壓右與右壓左、當前可見影像相同的 matched-fold test。

**補充／轉場：**四十組 pair 才是物理樣本單位；三個 training seeds 不等於一百二十組獨立 worlds。「接下來我們直接檢查，問題是否早在沒有遮擋時就已存在。」

**本次驗證範圍：**這裡的 mask 結束是原 simulation conditioning flag 的事件；native 之後沒有讀入新的真實 RGB，不能把它當成 reobservation recovery。主要位置數字仍保留原固定點與 clipping 定義；visibility-dependent eligibility 的限制在第47–48頁交代。

## 第 17 頁｜Rope: separate reconstruction from forecasting

**這頁要傳達：**無遮擋 L0 已失敗；用分段診斷縮小原因，不能直接怪 memory。

**可直接講：**

這頁是同一個 Rope checkpoint、同一個固定 validation source，在完全沒有灰幕的 L0 下做四欄比較。第一欄是 simulator GT。第二欄 AE 每一步看當前真實 RGB，只做 reconstruction。第三欄 one-step，每一步都看實際過去九張影像。最後一欄 open-loop 只用開始的真實 prefix，之後持續使用自己生成的 history。

第二欄與第三欄都取得 native 沒有的資訊，所以不是拿來競賽的 memory methods，而是 privileged diagnostics。它們能幫我們區分：畫面細節是否在 codec 就丟掉、即使看真實過去影像是否也預測不好，以及反覆使用自己生成狀態後是否進一步崩壞。

為了讓比較有意義，one-step 與 open-loop 的第一個 predicted latent 必須逐元素相同，actions 與隨機來源也固定。之後兩者才因為 history 來源不同而分開。

從這批診斷可以看到，AE 對工具顏色與細節已有誤差；one-step 也不是完美；open-loop 累積後更差。原 Rope GT 的互動又很弱：某個先前受到質疑的案例，f31 到 f50 平均只移動約 6.6 毫米、投影不到半個 pixel，所以人眼看起來繩子幾乎不動有其依據。

因此這頁支持先改善 GT 的實際互動與 clean dynamics。它不支持把球消失、畫面變糊直接解釋成「遮擋讓記憶耗盡」，因為這裡連遮擋都沒有。

**畫面操作：**可以先暫停在工具接觸與離開繩子的 frames，再看最後一欄是否跟著 GT 的工具位置走。不要把 reference 欄誤認為模型取得的 future input。

**本次驗證範圍：**後來在另一批自然遮擋板資料中，decoder-only 適配確實改善當前 RGB 重建；那是不同資料／checkpoint 的 privileged AE 診斷，不能用來宣稱本頁的 open-loop dynamics 已修好。

## 第 18 頁｜Rigid: separate reconstruction from forecasting

**這頁要傳達：**問題也發生在 rigid；不能把現有落差全當成 deformable memory 的特殊困難。

**可直接講：**

這頁沿用相同的四欄診斷，只把物體換成 Rigid 的 T 形物體。GT、AE current RGB、one-step actual past nine、open-loop 的資訊權限與前一頁相同，而且同樣是 L0，沒有灰幕。

這個對照很重要。原先我們可能把 Rope 的失敗聯想到形變狀態太複雜，但現在看到 rigid open-loop 也會明顯改變形狀、失去物體或工具，代表一般的 simulation dynamics learning、codec 或自生成分布問題都還沒有被排除。

如果 AE 相對接近 GT，而 one-step 較好、open-loop 明顯較差，合理的工作方向是檢查連續 rollout 的訓練與狀態分布。但這仍不是唯一原因的證明，因為不同診斷取得不同的實際觀測，dynamics 本身也可能一步就有偏差。

整個 foundation diagnosis 保存了二十四個 cases，涵蓋兩類物體、固定不同 regime，以及不同訓練條件與 L0／L18。每個保存的逐幀數值與影片 frame count 都已核對，沒有只看這一支影片後下結論。

所以我們目前最確定的是：兩類 clean baselines 都需要先過關。當 rigid 本身也不合格，不能把後面 rigid 與 rope 的 probe 差異直接說成形變導致的記憶需求差異。

**轉場：**「這些負結果不是全部沒用了；下一頁把仍能保留的結論，以及必須停止宣稱的部分分開。」

**本次驗證範圍：**這支影片屬於舊 simulation 模型，和官方實拍 PushT released weights 的 clean／partial／full 影片分開。後面的 codec 改善也是當前影像重建，沒有替這個 native forecast 通過品質門檻。

## 第 19 頁｜What the evidence supports

**這頁要傳達：**保留可信的工程與負結果，縮小因果主張；E6 training 完成不等於全實驗完成。

**可直接講：**

左邊是目前仍然站得住腳的證據：released IWS 的執行與 attention 等操作有實際核對；在官方資料上，joint temporal context 改變 RGB prediction；E4 readout 沒有贏過選定控制組，E5 也沒有帶來可靠 semantic rescue。這些數字與負結果不需要因為設計有問題就全部丟掉。

中間是限制它們解釋的因素：舊 Rope GT 互動偏弱，兩類 clean rollout 都有失敗，灰幕加上已知的 occluder bit 與自然遮擋不同，以及 readout 方式與 representation 之間還有混淆。這些不是抽象的可能風險，而是目前已經從程式與影片確認需要補足的問題。

右邊則是尚未證明的主張。我們沒有證明 IWS 一般性缺乏 world memory，沒有完成自然遮擋下的材料點恢復，也沒有證明完整 structured memory 改善長時間預測。

E6 的十八個候選模組確實都完成指定訓練與 checkpoint 檢查，但完整 cohort evaluation 尚未全部驗收，而且目前 material slots 也不等於原先提出的完整 p、v、feature、confidence 設計。因此不能把「十八個 fits 完成」說成「memory 方法比較已經做完」。

**補充／轉場：**這頁重點不是否定已做工作，而是把工程完成、量測完成與研究問題回答完成分開。接著說明修正後如何更直接測試原本的問題。

## 第 20 頁｜Next: natural occlusion and causal memory tests

**這頁要傳達：**A／B／C 的研究問題保持原範圍；目前完成的是部分 GT 與介面診斷，不是自然 memory 測試全數完成。

Experiment A 固定 initial scene、actions 與 sampling seed，只改 full／short／corrupted history，以及能跨越遮擋期的 persistent pre-occlusion memory。單次插入 anchor 不等於持久保存。

Experiment B 使用左右相反的 cloth fold，讓遮擋中的整張 RGB 與共同 actions 相同，但固定材料配置不同。三組 GT pair 已驗收；仍沒有 learned cloth model 的正確預測、memory swap、sham 或 held-out 成績。後面第46頁也顯示，九張真實觀測會在隱藏期失去區分力，而充分露出後已重新得到線索，所以不能只評後段 recovery。

Experiment C 比較 implicit history、global recurrent state 和顯式材料狀態。舊 FF／GRU／slots 已有 fits，但完整 p／v／feature／confidence 更新機制與公平改善結論尚未完成。

共同前提是 calibrated physical GT、可分開量測的 partial／full，以及合格的 clean native WM。新資料的當前影像 AE 重建改善，不代表未來預測已通過。本輪新增的五頁補充會在第44–48頁交代這些進展與限制；新 from-scratch 計畫仍只在 survey，等待確認。

## 第 21 頁｜A1  Reference and metric definitions

**這頁要傳達：**六片的 position、visibility、missing coverage 各在量什麼。

**可直接講：**

這頁是評分細節備用。每個 query 的材料身分、起始時間與 source-frame mapping 固定；初始化 query frame 不計分，人工判為 ambiguous 的資料也不放進可評分分母。稀疏 GT 之間沒有插值，因此不會憑空增加精確標註。

PCK 在 x、y 各自縮放到 256 座標後計算歐氏距離，使用嚴格小於門檻。PCK@4 只看一個門檻；delta average 則把 1、2、4、8、16 五個門檻的通過率再平均，避免只看單一距離尺度。

Average Jaccard 同時考慮位置與 visibility 的正確配對以及 false positives，因此不是 PCK 的另一種寫法。Visibility accuracy 則回答模型的可見／不可見判定是否對；missing rate 回答有多少應提供的座標沒有有效輸出。

最重要的規則是：只要 GT 可見，模型即使把 prediction 標成 hidden，該位置仍然要評分；missing prediction 也不能從分母刪掉。否則模型可以透過把困難點全部標 hidden，讓剩下的定位分數虛高。

這組指標仍然是二維 development audit，不會因為分數高就自動驗證 metric 3D、材料在遮擋期間的真實路徑，或精確的 recovery latency。

**被問到時：**若比較同樣的四個 pixels，要先確認原圖尺寸與 axis-wise normalization；若引用其他 benchmark 的數字，也要先核對 protocol，不能只對齊 metric 名稱。

## 第 22 頁｜A2  All complete settings: complementary metrics

**這頁要傳達：**十八個完整設定的其他指標，避免單一分數遮住 visibility 與 coverage 問題。

**可直接講：**

這頁把十八個完整設定的 complementary metrics 放在同一張數值表。十八個不是十八種完全不同的 backbone，也包含 sparse-schedule variants 與 support-query controls；它們是不同的實驗設定，應該各自保留。

讀表時可以分三個問題。第一，位置夠不夠準，看 PCK 與 delta average。第二，模型是否知道點可不可見，看 visibility 與 joint position-visibility 指標。第三，輸出有沒有缺漏，看 missing rate。

這些指標可能不同步。例如全程都有 finite 座標，代表 coverage 完整，並不代表點沒有漂移。又例如 visibility 判得很好，也不代表可見時的材料點位置準確。相反地，只在容易 frames 輸出座標，則可能提高條件式 accuracy 卻降低 coverage，所以需要同時呈現。

所有 macro 仍然是六片等權，不是把所有 labels 混在一起算，也沒有為了簡報重新選 threshold。若要追到每個 clip 的分子、分母與未四捨五入數字，可以看附帶 CSV 與 source reports。只有部分 clips 或權重不可用的設定，則留在前面的 incomplete inventory，沒有硬給一個假的總分。

**畫面操作：**不需要逐列念；挑一個 PCK 高但 joint metric 較低的設定，說明為何位置與可見性要一起看，避免在未核對時臨時替差異發明機制。

## 第 23 頁｜A3  Temporal access is part of the condition

**這頁要傳達：**同樣叫追蹤，能看的時間資訊可能不同；sampling 與 causality 要分開。

**可直接講：**

這頁把前面多次提到的 temporal access 明確列出來。Chat 是稀疏 target batches，同一批最多六張，可能使用 batch 內較晚的影像；native causal trackers 使用全部可用 frames，但不看之後的 RGB。

CoTracker3 online 與 AllTracker 在這次流程使用十六 frames 的視窗、每次前進八 frames，因此名稱雖然有 online 或是滑動更新，視窗內仍可能有 lookahead。Offline trackers 則取得完整序列，future access 更明確。

Chat-sparse tracker controls 只對齊取樣到哪些影像，沒有因此給 tracker 同樣的 batch lookahead，也沒有額外加入一個明示的 delta-time 輸入。所以「相同 image schedule」只控制了一部分因素。

這對研究 memory 特別重要：如果一個方法可以看 reappearance image，另一個還在遮擋中做純預測，兩者的高低差不能全歸因於過去資訊的保存能力。要提出這種因果主張，最好固定同一個 backbone 與輸入時程，只開關指定的 memory 路徑。

**補充：**報告表格可以放不同實務系統，但要把 Access 當成設定欄，不要把它藏到註腳後又宣稱 equal-input ranking。

## 第 24 頁｜A4  IWS settings and reference access

**這頁要傳達：**物理 GT 怎麼建立、模型看了哪些 frames、灰幕結束不等於真實 reappearance feedback。

**可直接講：**

Simulation 的材料點不是每一張影像重新挑一個最近的像素，而是固定在特定 geometry 的 local surface coordinate。物體運動後，用同一個 local point 轉換到 world coordinate，因此能維持原本的材料身分。GT 的 XYZ 與 visibility 用於 evaluator，或指定 training split 的輔助監督，不拿 future test GT 來初始化或修正預測。

原本 simulation AE 由官方 rope encoder／decoder warm-start，再適配五百個 updates；dynamics 分別從隨機初始化訓練三千個 updates，每個 clip 十個 frames。這個 training horizon 與我們要做的六十四步 native rollout 並不一樣，不能假定長期動態已經學好。

Native evaluation 在 f31 前取得真實 prefix，後面生成 f32–f95。即使 L18 或 L40 的 mask 時程結束，也不會注入真正的 reappearance RGB；模型只是繼續生成。所以這個 protocol 與「真實影像中物體重現後，tracker 重新定位」是不同問題。

另外，mask 是中央灰色區域，actions 有事先宣告的遮擋 bit。M-occ 訓練看過這種 mask，不能說它完全沒見過；但短 clip training、長遮擋與 self-generated history 的 distribution shift 仍需要另外檢查。

**補充／轉場：**這頁讓聽眾知道我們有 exact physical GT，但 exact GT 不會自動讓 dynamics baseline 正確。下一頁再說 probe 的統計單位與因果限制。

## 第 25 頁｜A5  Readout and intervention result scope

**這頁要傳達：**H1 的統計與驗證支持特定負結果，不把 repeat 或多重比較當成額外證據。

**可直接講：**

H1 的比較是 bank probe 減 selected control 的 normalized clipped 3D EPE。Rigid 約 +0.424192，95% source interval 約 +0.407310 到 +0.440533；Rope 約 +0.198218，interval 約 +0.195325 到 +0.201193。兩者都表示目前 bank readout 比控制組差。

Comparator 只在 validation 上選，不用 test 先選最有利的對手。每類一百個 independent physical sources，同一 source 的三個 training seeds 先平均，再進行 source-level paired bootstrap 與 sign-permutation；各使用一萬次 draws，兩個主要比較再用 Holm adjustment。

這樣做是為了避免把 frames、points 或同一 scene 的 seeds 當成大量獨立 samples。E5 也一樣，每類四十組物理 pairs 才是主要單位，不能說三個 seeds 就變成一百二十組新 worlds。

獨立 readback 核對了保存位置、visibility、RGB metrics、source／model hashes，以及介入的 invariants。但部分歷史 bank 沒有完整保存，不能憑空重建再聲稱全部中間狀態都已 independently reproduced。

因此統計支持的是「這個設定的 probe 表現較差」與描述性的 intervention 結果，不是完整 H2 family、一般 IWS memory capacity，或所有可能 readout 都失敗。Normalized clipped EPE 也是無因次分數，不可直接讀成公尺。

**被問到時：**信賴區間離零很遠代表這個比較估計穩定，並不會消除 baseline 品質與模型選擇對外推的限制。

**本次驗證範圍：**本頁 EPE 對所有固定點計分；新 reference 診斷沒有重算這些模型輸出。Visibility accuracy、可見／不可見分層與15-frame recovery eligibility 則依賴舊 depth proxy，需另行校準。

## 第 26 頁｜A6  Memory candidates: fits and measured cost

**這頁要傳達：**已有真實 training 與 cost evidence；完整 accuracy 與結構化 memory 尚未完成。

**可直接講：**

這裡的三類候選是 feed-forward control、global GRU 與 recurrent material slots，總共十八個註冊模組都完成了指定訓練與 checkpoint verification。保留 FF 很重要，因為額外的 train-only state／visibility labels 本身就可能帶來改善；不能只拿有更多監督的 GRU 對完全沒有這些監督的 baseline，然後把增益全歸因於 recurrence。

目前 material slots 有位置與 visibility heads，但還不是完整的顯式 position、velocity、feature、confidence，也沒有完整實作看得見時由 observation 更新、遮住時由 action-conditioned dynamics 推進的設計。因此它是候選原型，不是原始 object-centric memory 提案已完成。

表格報告 H200 上生成六十四 frames 的時間。Native 約四秒，幾個 memory candidates 也在相近範圍。這只是一個預先指定 validation source／kind，各重複三次的工程測量；不是大量場景的 runtime 統計，也不能用幾十分之一秒的差異宣布某方法一定更快。

時間不包含 model load、input loading 或寫檔。Native probe 與 memory head 還有不同的 CPU／GPU 路徑，prefix burn-in 也有差異；這些都應揭露。表中 peak allocated 是 Torch 所量的 allocation，不等於整張 GPU 的所有佔用。這批測量裡 decoder 約占主要成本，所以 memory head 較小的 overhead 不代表 decoder 可以省略。

**補充：**18/18 fits 是 training 完成，不是 18/18 完整結果驗收，也不是成功改善的數量。這頁不展示尚未完成的完整 cohort accuracy claim。

**本次驗證範圍：**這一波三組full readbacks共重算3,300 cases。前兩組有402個舊cases，只新增1,798；本次rope seed2 slots再新增1,100，累積dated＋incremental數值驗證為17,600／19,800，尚有2,200未完成。這不是重新驗證全體17,600個arrays，也不是獨立scene數或H3結論。三組producer與audit均COMPLETED 0:0；舊baseline的clean-generation competence仍未通過。18個2000-update fits有artifact證據，但不把早期failed enclosing jobs改稱成功。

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

**本次驗證範圍：**此處三個 rope 下降與三個 rigid 上升指的是 legacy 無板場景的 color IoU，數字保留。第44頁的灰藍遮擋板 readout confound 來自另一個 natural domain，不能拿那個問題撤銷本頁的數值方向。兩者都不構成 photorealism 或完整物理品質的驗收。

## 第 28 頁｜Rope: scratch vs pretrained initialization

**這頁要傳達：**所有三個 rope 開發來源都展示；不能因 contact 起初比較像，就忽略長期仍然失敗。

**可直接講：**

這頁的三支影片分別是 static、moving、contact，每支裡面依序是 GT、scratch dynamics、pretrained init 加相同 fine-tuning。三個來源都是預先固定的，沒有從多個例子挑出最漂亮的影片。

Static 的 object IoU 從約 0.658 降到 0.210，moving 從 0.121 降到 0.077，contact 從 0.675 降到 0.586。這表示在這三個來源上，單純保留 pretrained 初始化沒有改善藍色繩子區域的吻合度。

Contact 的影片還提供另一個面向。Pretrained-init 模型起初比較能把兩個橘色工具生成出來，工具顏色 IoU 也從 0 提高到約 0.088。但後面工具仍會消失，所以不能因為前幾張看起來較好就說 dynamics 已經修好了。

這也說明我們為什麼同時保留 object 與 tool-color readouts。只看工具可能看到部分改善，只看繩子的 overlap 則看到下降；兩者都不足以完整代表物理狀態。更何況這一批沿用舊 simulator，原 GT 的接觸與形變較弱，因此它是 generation diagnosis，不是新的自然遮擋研究結果。

接下來的方向不能只憑這三個例子猜原因。可能需要檢查 action semantics、適配後 latent 座標，以及短 clip 訓練如何支撐長 rollout；在進一步 memory 比較之前，仍應先建立可用的 clean baseline。

**畫面操作：**三支都可播放，尤其暫停 contact 的 f32、f50 與 f95 看工具是否仍在。每支都是 10 FPS inspection preview；未新增 GT interpolation，也未用 future GT 修正模型。

**本次驗證範圍：**這三支屬於 legacy 無板資料；表中的 color IoU 是原數值，不能把後來 natural board 場景的藍色閾值問題直接套到這裡。Native 動力學仍需獨立品質驗收，低 IoU 也不是 memory-capacity 測量。

## 第 29 頁｜Rigid: scratch vs pretrained initialization

**這頁要傳達：**量化改善確實存在，但不代表剛體形狀與動態已物理正確。

**可直接講：**

Rigid 這頁與前一頁完全相同的比較方式。Static object IoU 從約 0.272 提高到 0.893，moving 從 0.078 提高到 0.293，contact 從 0.185 提高到 0.446。三個預先固定的來源都改善，所以保留 pretrained dynamics 對這組 rigid adaptation 確實有正向證據。

不過，0.893 的 static 不能代表 moving 和 contact 也已經學會；moving 的 0.293 仍然很低。顏色 IoU 主要量紫色區域在哪裡、大小是否吻合，並沒有要求 T 形的 stem 和 cap 一定維持剛性連接。

在 contact 影片後段，新的模型雖比 scratch 保留更多紫色物體，仍會把 T 形拆成不連續的片段。這是人工從 keyframes 直接觀察到的形狀問題。因此我會把這個結果描述為「rigid clean-generation 的某些像素指標改善」，而不是「world model 已經懂剛體物理」。

這個區分對後面的 memory 研究很重要。如果物體即使可見也會在 open-loop 中破碎，遮擋後的 state error 就仍混有基本 dynamics failure。現在合理的下一步，是保留這個比較結果，繼續把 clean competence 與自然遮擋場景驗收補齊，再做因果記憶介入。

**補充／轉場：**沒有用單一 training seed 或每 regime 一個來源建立統計顯著性的宣稱。下面的新頁是「資料場景的進展」，也不等於模型成功。

**本次驗證範圍：**提高的是這三個 legacy sources 的顏色 overlap，不是材料身分或 photorealism。Pretrained-init 模型已微調、共享適配 codec，和未改動的官方實拍 checkpoint 分開。

## 第 30 頁｜Natural occlusion: development gate

**這頁要傳達：**這張表保留早期物理／query-ray 開發結果；它只驗收被列出的門檻。

先確認固定材料點真的有位移、rope 有形變，且相機到八個 query 的線段會經過遮擋板。工具、動作時差與 solver 設定在 development sources 開發，失敗也保留。

這個階段的 query coverage 不是整個物體的像素遮擋率，也不是每個材料點的真實可見性。後面的 V4 假重現與 V5 像素／depth gate，就是為了檢查這項缺口。更晚的獨立材料射線與 MSAA 校準，又指出 raster confidence 不能直接等同於連續材料 visibility。

因此表中通過數字維持原定義，不追認為新的完整資料驗收，更不是 learned model 成功數。Rigid V7 也只能按其原門檻保留 FAIL，再另看後續量測診斷。

## 第 31 頁｜A clear board view can still hide the object

**這頁要傳達：**遮擋百分比歸零，仍可能只剩極少可見物體，不能直接叫作有效重現。

兩欄都是同一保存物理 state 的 GT：左欄移除板子，右欄保留板子。V4 後段只剩一到兩個 rope pixels，而這些剩餘 pixels 沒被板子覆蓋，所以 board-relative fraction 可以是零；工具仍擋住大部分物體。

保存的 primary depth-visibility proxy 也報0／8。這個數值保留為原規則的輸出，不是獨立精確材料 ray 的結果；V4 沒有保存足夠 depth samples 供該項重新計算。後來發現的 MSAA／confidence 問題更提醒我們，不應把這個 proxy 直接叫作真實材料 visibility。

物體面積只剩1–2pixels本身已足以否定這個弱 reappearance endpoint。後續把 reference area、連續區間、固定點與隱藏運動條件分開檢查。這是 GT 場景診斷，不是 IWS memory 失敗。

## 第 32 頁｜Natural rope GT: original development gate

**這頁要傳達：**保留 V5 三個 rope development sources 的原始通過紀錄，並清楚說明可見點使用舊 raster confidence 規則。

原 full gate 要求 board-off reference 至少20pixels，且至少99%被板子遮住。原 return gate 要求 reference 面積至少是前32幀中位數的一半、至少20pixels，以及至少4個 raster known-visible 點，連續至少10幀。三來源原 return 長度20／13／23幀，最小面積93／89／87pixels，原可用點至少5／7／4。

原完整遮擋區間內平均點位移約146／219／208mm，pair-distance change約21／32.9／32.8mm。這些位移與形變數字保留，不因後來的 visibility 診斷改分。

後續獨立材料 ray 核對指出，保存 depth samples 重算正確，不等於它們是精確物理 visibility；取樣與 confidence band 會改變可用點數。因此原 flags、數字與失敗 cases 全部保留，但新 reference 仍需分開定義 ray visibility、raster confidence 與 pixel coverage。

目前只能說這些 development 場景具備已量測的隱藏運動與原門檻結果。當前影像 decoder 適配在16個驗證來源改善，clean native dynamics 與正式 A／B／C 仍未驗收。

## 第 33 頁｜Visible history → hidden motion → reappearance

**這頁要傳達：**三部影片全是 physical GT；字幕點數依原 raster known-visible 規則，不是新模型成果。

每支左欄 board-off、右欄 board-on，使用同一保存軌跡。藍色是 rope、橘色是推板、灰藍色是固定視覺遮擋板。先看32幀前史，再看工具推動時的隱藏運動與形變，最後看撤離後露出的物體面積。

影片10FPS對應0.1秒保存間隔。三來源全保留，沒有挑最好的一支。20／13／23幀與5／7／4點是原 gate／depth-confidence 定義；後續 ray／MSAA 校準另列第47頁，沒有回寫此影片或字幕。

這不是 IWS 已成功生成 GT。後面第44–45頁的 current-image codec 重建改善也是 privileged AE，不能替 native forecast 通過未來動力學驗收。Rigid 與 cloth 的新 reference／clean model、以及真正的 memory 比較仍須各自完成。

## 第 34 頁｜Partial occlusion with released PushT weights

**這頁要傳達：**先用真的官方權重和實拍 PushT 做一個能看懂的部分遮擋展示；這次沒有訓練新模型，也不是之前那組自建模擬資料上的 scratch dynamics。

**可直接講：**

這裡我們換回 IWS 發布的 pusht_cam1 checkpoint，使用官方的兩段實拍驗證影片。粉紅色的是 T，橘色部件屬於機器人的工具；T 真的有被推動，從畫面下方向上移動，也會旋轉。兩段來源是在看模型輸出前，依原始運動選來做開發診斷的，不是獨立測試集。每段固定原始 source frames、四維手臂 action conditioning 和 sampling seed 0，所以不同條件比較的是同一段運動與生成噪聲。

先播放上面兩支輸入預覽。四欄是原始乾淨影像，以及窄、中、寬黑條。它們還不是模型輸出。黑條固定在影像座標、整個影片都存在，只改 encoder 看到的 RGB，不改機器人的動作或 T 的物理軌跡。Episode 4 的條帶是 6、14、26 像素高；episode 2 是 4、8、16 像素高。這是二維相機遮罩，不能稱為在官方 MuJoCo 環境建立了一座橋。

下面的流程是理解結果最重要的地方：原本 native IWS 只讀真實第 0 幀，後面沿自己生成的 latent 往下推。如果我們只在輸出影片上貼黑條，模型完全不會收到新遮擋。因此我另外加 P1：先拿最多九幀過去觀測 latent 預測並保存 t，再把當前真實影像加黑條、經 encoder 寫回 history，供下一步使用。當前觀測不能影響已保存的當前預測，這點有功能測試。無遮擋 P1 clean 也使用同樣流程，是對應的公平介面對照；native clean 則另外保留。

**一定要補充：**九幀以外的資訊是這個介面逐步替換掉的，不能說這證明模型自己遺忘。兩段的寬條在第 0 幀已碰到部分 T，也不是乾淨前史後才完整遮住的設計。這輪先看輸入遮擋會造成什麼影像問題，沒有宣稱測出 memory capacity。

## 第 35 頁｜Black-bar inputs affect pixels outside the bar

**這頁要傳達：**黑條的影響並不只是在黑條內刪除像素；在相同的黑條外區域，模型預測也偏離乾淨參考更多。但這仍然是 RGB 層級的證據。

**可直接講：**

這張表每一列比較 P1 的一種黑條和 P1 clean。先不要看全畫面的 MSE，因為我們原本就故意把一部分乾淨影像塗黑，直接和乾淨 GT 比較，會把預期的輸入差異也算成錯誤。我們改成只評估黑條以外的位置，而且每一列都重新在完全相同的像素集合計算 clean control。這樣比的是同一段 source、同一批 actions、同一個 seed，在相同評估位置的差異。

RGB 縮到零到一，平方差對像素、色彩通道和預測幀取平均；表上乘以一千，數字比較好讀。第 0 幀只有 AE reconstruction，排除於預測評分。Ratio 是黑條條件的黑條外 MSE，除以 P1 clean 在同一區域的 MSE。Episode 4 三種條帶分別約 5.15、6.59、8.93 倍；episode 2 約 3.34、11.34、6.75 倍。因此六個條件都比對應的 clean control 差。

但請注意 episode 2：medium 比 wide 更差，不能說遮得越多就一定越差。Max cover 也不是物理可見性，它是在原始畫面以固定顏色門檻找粉紅色像素，再計算其中多少被黑條刪除。機器手臂本來遮到 T、陰影或顏色誤差都會影響它。這個 proxy 只能幫我們確認大概遮到多少影像內容；六個條件都沒有到 99%，所以這一輪沒有全遮擋。

**證據與限制：**兩個開發來源、單一 sampling seed，不能把每幀當成獨立樣本，也沒有材料點或 hidden 3D state 的 GT。獨立核對程式讀回 7,480 個數值／陣列項目，最大差異是零，並核對 frame IDs、timestamps、actions、checkpoint 與 artifact hashes，以及實際 Slurm 完成狀態和所有結果影片。這能支持在這個固定權重 P1 流程下，黑條輸入伴隨黑條外影像誤差上升；不能排除 OOD、codec 或 dynamics，也不能單獨歸因於 memory。

## 第 36 頁｜PushT episode 4: clean vs partial inputs

**這頁要傳達：**用主要場景直接看 T 在由下往上通過遮擋區時，乾淨與黑條條件的生成差異。

**可直接講：**

這支影片從左到右是原始實拍參考、P1 clean，以及窄、中、寬三種條帶輸入之後的模型預測。只有第一欄是真實參考，後四欄都是真的模型輸出；我們沒有再把黑條貼在輸出上。因此如果某一欄的條帶變成不合理的手臂樣結構，那是模型生成的結果，不是視覺化後製。

先看無遮擋欄。這次用官方 real-domain checkpoint，桌面、手臂和粉紅 T 都仍然可辨識，和之前那組不具實拍外觀的 scratch 模擬結果不同。再看黑條幾欄：T 接近和通過條帶時，部分幀的輪廓變得不完整或扭曲，條帶附近也可能長出不合理的長條結構。這裡我先描述看得到的現象，不把它們轉成沒有定義的成功率。

Episode 4 的近似最大粉紅像素覆蓋約是 30%、54%、71%，全是部分遮擋。窄、中、寬條最後碰到 proxy 的幀分別是 96、122、173，影片結尾都已離開遮擋區。寬條則從第一幀就有少量接觸，因此不能把它講成有一段完全乾淨的前史，再突然被完整遮住。片段是 200 幀；原始時間戳約十赫茲，這裡用十 FPS 顯示。

**看畫面時要提醒：**第 0 幀只是 encoder/decoder 重建，不含 dynamics 預測；這時黑條本身也不保證保持純黑，已經提醒我們 codec 對新輸入可能有反應。P1 每一步都注入當前觀測，所以 T 離開條帶後重新出現，也不能直接說模型靠長期記憶恢復了它。若要區分 codec、OOD 和記憶，下一輪應先做逐幀 masked-image AE 對照，再固定乾淨前史、操控 history，而不是只看這支影片下 memory 結論。

## 第 37 頁｜PushT episode 2: clean vs partial inputs

**這頁要傳達：**第二個來源保留同樣的生成對照，也保留不理想的遮擋設定；不能只秀主要影片看起來最順的一段。

**可直接講：**

這一頁與上一頁欄位完全相同：原始實拍參考、P1 clean、窄、中、寬輸入的模型預測。這個場景的 T 也是向上移動並旋轉，但運動區間比較短，只取 96 個 source frames。兩個來源都是在模型輸出前挑選的開發診斷，不是從很多完成結果中挑最好看的影片。

我們仍能看到乾淨版本保留了場景，而黑條版本有額外失真。但這裡要特別看限制：窄、中條在片段內曾完全離開 T 的粉紅像素 proxy，後來又有接觸；寬條從第 0 幀到第 95 幀一直蓋到部分 proxy。因此這支寬條影片不能說已經完成「遮擋後重新出現」，更不能稱為 full-occlusion recovery。它只是持續部分遮擋下的輸入魯棒性診斷。

前頁數值也顯示 medium 在黑條外的 MSE 高於 wide；如果我們預設遮擋越寬一定越差，就會漏掉這個反例。這可能和當時 T 的位置、手臂被遮到的內容、codec 對特定條帶的反應等有關，現在沒有進一步受控證據，不能挑一種原因當成結論。橫條是整個畫面寬度，不只刪 T，也可能刪機器人或桌面線索，所以不是只介入物體記憶的純實驗。

**接到下一步：**這兩頁證明了我們可以在既有官方資料與權重上，實際把遮擋加入 encoder 輸入並得到可檢查的結果；它們也顯示合成黑條可能帶來顯著失真。下一步先拆解 masked-image AE reconstruction 與 dynamics 的責任，再設計有乾淨前史、可觀察離開時刻的 history ablation。真正的自然橋遮擋與 hidden-state prediction 仍是另一個需要通過 camera/domain 和 baseline gates 的實驗，這一輪沒有因為能生成影片就跳過那些條件。

## 第 38 頁｜Masked inputs already distort the image codec

**這頁要傳達：**黑條實驗的失真，至少有一部分在沒有執行 dynamics 的 codec 流程中就能出現，因此不能直接把前面影片當成 memory failure。

**可直接講：**

前面看到的 T 扭曲，現在多補一層診斷：如果把當前真實黑條影像直接 encode 再 decode，不預測下一個 latent，會發生什麼？這就是表上的 AE(t)。它看得到當前真實影像，因此是 privileged control，不是和世界模型公平競爭的預測器。表中的 RGB(t−1) 則是最簡單、真正只看過去的基線：把上一張真實影像沿用到現在，不經 encoder 或 decoder。IWS P1 是上一輪已保存的預測，沒有為了這一頁重新抽噪聲或替換結果。

每一列都只看黑條以外的區域，同一列的方法使用完全相同的評估像素；第 0 幀不列入預測評分。MSE 乘以一千是為了閱讀，並不是不同的誤差定義。最右欄把黑條 AE(t) 的誤差除以它自己在相同 ROI 的 clean AE(t) 誤差。六個條件都上升，介於 4.98 到 7.83 倍。這件事沒有經過 dynamics，所以可以支持 codec 對這種輸入的重建有問題；但 codec 同時包含 encoder 和 generative decoder，現在還不能判定是哪一半負責。

我們另外做了上一幀 AE persistence，把上一張影像的 latent 原封不動 decode 成現在的預測，decoder 使用和 IWS 相同的目標幀 RNG。它不放在這張簡表裡，完整 CSV 和圖都有。結果必須兩種基線都說：在 clean 的兩段影片裡，P1 都勝過 raw RGB 與 AE persistence；在六個黑條條件裡，P1 只贏 raw RGB persistence 兩個，但贏 AE persistence 四個。不能只選對自己有利的基線。

**不能跳過的限制：**當前 AE 多看到了真實當前影像，所以 AE 和 IWS 的 MSE 不能直接相減，當成 dynamics 的誤差比例。這也沒有排除 dynamics 的問題，更沒有拆出 memory。兩個來源都是開發診斷，單一 sampling seed，沒有 hidden 3D state 或材料點預測 GT；這裡沒有統計普遍性主張。

## 第 39 頁｜Inspect reconstruction before attributing failure

**這頁要傳達：**先用影片看清楚失真在哪一段流程已出現，再討論可能的研究機制。

**可直接講：**

這頁左右分別是 episode 4 的 medium 和 wide 黑條。每支影片四欄依序是模型實際會收到的當前觀測、看得到當前真實影像的 AE(t)、只沿用前一張 latent 的 AE(t−1) persistence，以及原本 IWS P1 的預測。只有第二欄是 privileged；第三和第四欄的影像資訊都只到 t−1。所有預測輸出都沒有再後製貼黑條。

可以先把注意力放在輸入的純黑條帶和 AE 重建的差異。某些幀裡，AE 已把條帶重建成不合理的機器手臂樣結構；在 wide 條件下，T 的輪廓也可能在完全不跑 dynamics 時就扭曲。再看第四欄，P1 有時會產生更多形狀變化或額外結構。這是人工能直接檢查的現象，和表上的黑條外 MSE 相互補充，但我們沒有把它擅自評成一個沒有定義的視覺成功率。

公平的地方是，同一條件沿用父實驗的官方 checkpoint、normalizer、FP32 math attention、GPU 類型、輸入影像與 decoder(seed,target frame) 隨機流。每個條件的第 0 幀 AE RGB 和 latent 都和上一輪逐值完全相同；這幫我們確認不是換了模型或介面才得到另一組畫面。新跑的八個條件一共 1,184 次 encoder、7,080 次 decoder forward，dynamics 是零。獨立核對也檢查了 15,448 個數值／陣列項目，最大差異零，八支影片全部解碼。

**接到後續研究：**這輪把 synthetic-mask robustness 的問題看得更清楚，並沒有證明 OOD 是唯一原因。我們尚未確認官方訓練分布包含這種黑色橫條；真實手臂遮擋和固定人工條帶也可能不同。若要正式回答 world memory，下一步需要自然遮擋的有效 GT、匹配 domain 的 codec 與 clean-dynamics gate，再對可用 history 做配對干預。不能只靠把黑條加得更厚，就把問題變成更有說服力的 memory 實驗。

## 第 40 頁｜Cloth folds behind identical observations

**這頁要傳達：**使用者提出的左右摺疊反事實構想，現在已經有通過獨立核對的三組 GT 場景；但這頁沒有 learned world model 的預測。

**可直接講：**

先看影片四欄：A 拿掉板子的參考、B 拿掉板子的參考、A 有板子的觀測、B 有板子的觀測。四欄全都是 MuJoCo 的物理 GT；左兩欄是我們為了檢查 hidden state 才看的 privileged reference，正常模型輸入不能偷看它們。這是簡化的藍色 cloth、橘色工具和固定遮擋板，不能把它說成官方 IWS 已生成寫實的 cloth。

A 和 B 的 scene、9×9 mesh、81 個材料 vertex IDs、初始 qpos/qvel 和 seed 完全相同。前段使用不同摺疊動作，製造左半覆右半和右半覆左半。到第 75 幀同時釋放四個 corner grasps，cloth 的 mesh inextensibility constraint 保持開啟；從這時起兩個世界全部 actions 逐值相同。共同工具把它們推過一直存在的被動遮擋板，沒有突然開一個遮擋開關，也沒有額外 bit 告訴模型該遮住了。

三組開發 seed 都在第 127 到 151 幀，連續 25 幀完全遮住 cloth，而且整張 board-on RGB 逐 byte 相同，包含背景和工具。第 185 到 229 幀則有 45 幀有效重新出現。表中的 hidden 和 reveal mm 是同一組八個固定材料 IDs 在 A、B 的三維距離差，對點和時間平均；它是兩個 GT 世界的配置差異，不是模型預測誤差。即使粗略輪廓看起來接近，同一塊材料的左右層仍可不同：A 左減右的平均高度約正 9.5 到 9.7 mm，B 約負 8.9 mm，方向持續相反。

**證據與界線：**獨立 CPU audit 重放六個世界，核對 22,080 個 visibility labels、11,040 個自遮擋 labels、111,780 個板子到 vertex 的 ray labels，材料位置、投影與 edge strain 最大差異零。三部完整 GT 影片都保留在文件；這頁放第一個 seed。Saved segmentation masks 只做 readback，沒有重新 render segmentation，限制也有記錄。前面誤關 mesh constraint、以及 edge strain 超標的兩個失敗版本也都保留。

這讓 Experiment B 的素材有效性往前走了一步；clean cloth model、hidden-state prediction、history/memory swap、sham 和 held-out 評估仍未完成。另外，生成 latent 可能保留目前 RGB 看不到的資訊，所以當前圖片相同不表示 native IWS 的 latent history 也相同。這正是後續需要實際驗證的地方。

**Endpoint補充：**第46頁來源分析核對H9的RGB/actions在目標136–152相同，但152只差一個目標像素；185之後近期RGB已不同。後段恢復不能單獨歸因於遮擋前memory。

## 第 41 頁｜Official weights, explicit partial and full inputs

這頁先交代本次已排除的工程疑慮：使用官方實拍PushT、camera1、四維機器人條件，以及完全未微調的released checkpoint。兩個development sources各跑clean、partial與full，共六組，沒有換actions或另生成不同軌跡。圖示是同一張source frame52的三種實際encoder輸入，黑色矩形只在40到63幀存在。Full在全部24幀罩住可見T，另以source-only color proxy與逐幀檢視確認；不是精確逐像素GT。下方流程強調先預測t，再讀真實RGB(t)，所以當下影像沒有洩漏進同一幀的預測。這是P1觀測更新介面與合成遮擋；不是物理橋，也沒有開始從零訓練。

## 第 42 頁｜Input degradation reaches the image codec

上半表只評估41到63幀的ROI外像素，每一列都和相同ROI的clean版本比較。Forecast誤差增大，current-image AE也變差，表示失真不必經過dynamics就會發生，因此不能把它直接歸因於memory。AE有當下RGB，是privileged診斷，不是公平的next-frame模型競賽；兩種比率也不能相加相減來分解因果。下半表改看65幀：64幀的遮擋移除是外部事件，模型沒被告知，不能期待它提前預知；65幀才是讀過清楚RGB64後的第一個預測。Full兩來源仍有較大短期誤差。到73幀所有history均已換成乾淨觀測，輸出與clean逐bit相同，這是介面檢查，不是自主找回hidden state。

## 第 43 頁｜Same checkpoint, different occluded inputs

這頁播放兩個來源的全部預測，不挑最好幀。四欄分別是乾淨GT、clean、partial與full的P1原始預測；黑塊只加在encoder輸入，沒有加到輸出。觀察full時，模型可能生成方塊、粉紅邊緣或不合理的機械結構，partial則仍能保留可辨識T。影片第0幀是AE初始化，量化預測分數排除它。若要看模型真正用過哪些影像，請開結果文件的四欄因果影片：past RGB、prediction、GT、預測後才注入的observation。這輪已確認官方環境資料域與released權重，但不是natural bridge或memory A/B/C。下一步從零訓練仍只有survey，等你確認才會開始。

## 第 44 頁｜Calibrate the readout before rejecting the codec

本頁使用natural rope／gray-blue board資料，和第27–29頁legacy無板的color-IoU比較分開。

這頁更正原先對自然遮擋場景codec的判讀。左圖的source RGB完全沒有經過模型，是最直接的校準控制；但它的藍色IoU只有0.0309。原因是舊規則同時把灰藍色遮擋板也判成繩子。結果很反直覺：baseline把板子重建成錯誤的灰紫色，反而取得更高的0.1183；adapted更接近GT時，這個讀出分數變成0.0436。因此不能把低IoU直接解讀成繩索重建或encoder資訊失敗。

右圖改列新增的photometric診斷。全圖背景占比很大，單看全圖MSE不夠；所以用evaluator-only的真實geometry mask，把可見繩索與工具區域分開計算。每個eligible frame先平均，再對source平均，最後16個來源等權macro。可見rope MSE約從0.0600降至0.00245，工具從0.0960降至0.000505，全圖從0.00455降至0.000180。這些新診斷是看到資料後才增加的，原始gate與原始分數都保留，不能說原來的整體品質門檻已通過。這裡也沒有任何dynamics或memory新結果。

## 第 45 頁｜Decoder adaptation improves reconstruction

左圖按列看：原始RGB、baseline AE、decoder-adapted AE；按欄看相同source的0、52、120、159幀。這是自建MuJoCo簡單場景，不是官方實拍PushT。圖中橘色是pusher，細藍線是rope，灰藍是被動遮擋板。Baseline有明顯紫色色偏，adapted更接近原始顏色與可見rope彎曲。展示seed43000，但數值包含全部16個sources，沒有挑最好幀或最好source來計分；其他展示與全部影片在結果文件。

右邊列出能把改善定位到decoder的證據：10個encoder state tensors不變、全部2560張驗證RGB的encoder latents逐值相同、6個image-normalizer tensors相同；488個decoder tensors改變。模型比較的precision、GPU、sampling streams與decoder推論設定一致。可見繩索RGB誤差在16/16sources改善，macro約24.5倍。

最後要強調：每一幀重建時都直接讀到當前真實RGB，這是privileged current-image diagnostic。它沒有預測未來，也沒有證明遮擋期間保留hidden state；Stage1 checkpoint的dynamics未經本次訓練，不能拿它當WM baseline。新from-scratch計畫仍只是survey，等你確認後才啟動。

## 第 46 頁｜Does reappearance require earlier memory?

這頁先問：我們選的評分時間，真的需要遮擋前記憶嗎？左邊上排是世界A，左半邊摺在右半邊上；下排是世界B，右半邊摺在左半邊上。這些都是現有MuJoCo GT輸入，藍色是cloth，灰藍色是固定遮擋板。兩邊先用不同摺疊動作建立不同狀態，第75幀起全部actions相同。展示seed41000，但三個來源都有做核對。

第一欄f127完全被遮住，兩邊整張RGB相同。這個狀態一直維持到f151。若模型每次只讀九張過去真實RGB，目標f136的輸入就是f127到135；直到目標f152，過去九張仍都一樣。動作包含當前action(t)，也完全相同。因此f136到151有16個fully hidden目標無法從該觀測視窗區分世界，這是資訊不足的控制條件，不是模型實測失敗。

第二欄f152剛開始露出。肉眼看起來幾乎仍一樣，實際只差一個RGB像素；但八個固定材料點在兩世界之間的平均距離仍達52.5到65.9mm。只用全圖影像loss，可能幾乎看不見這項物理差異。所以首次露出也不能直接當成強視覺memory測試，需要同時看固定材料GT的hidden-state error。

第三欄f185是原本充分重現門檻開始的時間。這時已能看到不同形狀，而且九張過去RGB早就出現差異。若此時使用teacher forcing，模型可能靠新露出的線索判斷是哪個世界。因此後段預測得好，還不能單獨歸因於遮擋前記憶。這也不是說近期線索一定足以完美預測，而是目前的控制還沒有排除這條路徑。

接下來正式A/B要分開三段：hidden物理狀態、尚未讀入可區分reveal影像的預測，以及已讀入新觀測後的恢復。需要固定起點open-loop與memory swaps/sham，而不是只評後段恢復。Native IWS的generated latents或recurrent state可能保留早期資訊，不能把真實RGB視窗相同解讀成latent也必然相同。

這次只有三個同家族development來源；沒有learned cloth model的成績，E5／A／B還沒正式完成。官方PushT的pretrained／partial／full結果是另一條已核對的線。從零訓練仍等survey確認，這一頁沒有啟動新訓練或收集資料。

## 第 47 頁｜Visibility errors can come from sampling

我們原先要求至少四個確定可見的固定材料點，才能把重現區間納入評分。但「確定可見」原本是用投影後最近像素的深度，和材料點的精確深度比較；兩者不是同一條視線。這頁先說明量測器本身的一個問題，避免把它誤讀成環境沒有讓物體重現，或模型缺乏記憶。

先做不需要GPU的幾何核對：原有rope和rigid各三個開發來源，每段160幀、八個固定材料點、兩種board視圖，同時算材料精確射線與最近像素中心射線。MuJoCo native ray和獨立plane／box／capsule解析公式的30,720條交點距離都符合凍結容忍值；最大差約2.33e-11m。Rigid的第93和95幀，八個點其實都幾何可見，但原confidence只留下三個，其他五個落在ambiguous band。

為了定位原因，我們只重播同一份已保存狀態，不重新跑物理、不施加新動作、不使用world model。每個rigid來源固定看第0幀，以及它原先有效return區間結束後的第一幀。相機、state、points、硬體和renderer版本全部相同，只改4x MSAA和關閉MSAA。先驗證原設定：96個float32深度值和先前資料逐值完全一致，避免比較到不同的環境重播。

左邊是對同一整數像素中心射線的平均絕對深度差。原4x約1.886mm，關閉MSAA後約3.19微米。這是三個來源等權平均；每來源兩個固定幀、兩個board視圖、八個點，沒有把這些samples當成獨立場景做顯著性檢定。實際讀出的GL sample0位置是bottom-origin0.375、0.125，影像翻轉後，相對pixel center有正0.375個垂直像素位移，和保存深度反推的偏移一致。這個受控比較支持本管線的subpixel sampling會影響depth confidence，不能泛化到所有MuJoCo版本和硬體。

右邊是原邊界幀的可用點數。三個來源在4x設定下分別3、3、6個；關閉MSAA變8、7、8個；精確材料ray都是8個。第95幀還有一點ambiguous，因為即使沒有MSAA，最近整數像素也不是材料點本身。第125幀另有原物體面積284小於門檻285的問題，所以不能把所有失敗都歸因於MSAA。

結論是正式GT必須把連續材料visibility、raster confidence與object pixel coverage分開定義。這次原GT、原FAIL、原數值都保留，尚未追認rigid V7正式通過；需要新reference版本與來源驗證。Visibility分層、recovery eligibility與訓練使用的visibility auxiliary labels需要校準，但固定XYZ和舊all-point position error的數值定義沒變。官方實拍PushT的pretrained／partial／full RGB實驗沒有使用這套MuJoCo深度標籤，也沒有因本頁被改動。沒有新訓練，從零訓練仍等survey確認。

## 第 48 頁｜Align render geometry before scoring

前一頁發現raster depth和精確材料射線不同，接下來問：能不能把射線方法直接套到舊E3到E6資料？答案是先要對齊geometry phase。這六個舊開發來源在每幀最後一個5ms的implicitfast子步之後保存qpos，但當時derived geometry尚未重新forward。RGB和材料XYZ一起來自較早的geometry，所以兩者彼此一致；直接把保存qpos載回再forward，則會得到晚5ms的形狀。這不是整段影片錯一幀，也不改幀間0.1秒的間距。

左圖畫同一個source frame內的兩個階段。只在evaluator用保存速度反向還原最後一次position integration，再forward，就能在全部1200幀重現原固定材料XYZ到7e-16m以內；UV也對上，點ID和frame mapping沒有變。這不是反向跑物理，也沒有恢復前一步速度或forces，不能拿來宣稱完整的過去動力學state已恢復；更沒有把這些privileged資訊給模型初始化。

對齊後計算9600條固定材料ray，native MuJoCo與獨立plane、box、capsule、sphere和cylinder公式的交點符合凍結誤差門檻。接著只檢查參考資料的eligibility，不載入任何模型預測。原L18規則要求source50到64共15幀，每一幀都known且clean-visible，才能算某個點的recovery。右表列原raster規則和對齊ray的可用點數。

Rope的static是8到8，moving和contact都是0到0；rigid則static7到8、moving0到8、contact0到4。尤其rigid moving原本沒有eligible events，不代表模型恢復率是0%，而是這項指標在該分母下沒有定義。改reference可能改變事件分母，但現在沒有重新算模型分數，也不是memory改善。

每個regime只有一個開發來源，不能拿這六列比較一般rigid／deformable難度。差異也不能全部歸因於MSAA，還有最近像素、材料表面朝向、工具遮擋及15幀conjunction。本次保留原GT和原數字；正式採用新reference需要版本、phase、ray visibility和raster confidence分開定義，再驗證更多來源。

最後提醒，舊native／memory rollout在第31幀後沒有真實RGB，因此mask flag消失後的預測準確不是讀到新觀測後的recovery。正式實驗要分開open-loop prediction和P1 reobservation。沒有新訓練，從零訓練仍等survey確認。

## 第 49 頁｜Validate recovery denominators across sources

**這頁要傳達：**固定材料幾何與visibility規則，先通過完整validation，再以同一門檻檢查held-out reference。圖的高低是可評分來源比例，不是模型準確率。

**可直接講：**

前面六來源診斷發現舊exporter有5毫秒position-integration階段差，也發現raster depth confidence不能直接當材料點可見性。現在先對rope與rigid各100個validation場景凍結並驗證相同幾何規則，再以完全相同的公式和門檻檢查各100個held-out reference來源。合計四百來源、八萬幀與六十四萬組native／analytic ray交點比對全部通過，三千六百個source×length eligibility條件另外獨立重算。

這張圖的縱軸是「至少有一個eligible材料點的物理來源比例」。L18要求原第50到64幀連續十五幀全部known而且clean-visible。橘色是舊raster參考，藍綠色是對齊後material ray診斷；每一個bar的分母都是100個來源，而不是影格數。

Rigid的validation從45個可評分來源變100個，held-out從49個變100個。Rope則是35變42、30變41。這表示舊分母排除部分可評分機會的現象，不只在少數開發片段出現。但是rope contact在兩個split仍各為0／33，意思是沒有點符合整段十五幀條件，不能叫模型recovery accuracy為零，也不表示每一幀都不可見。

這次GT QA沒有讀模型預測，沒有根據test誤差調門檻，原GT、訓練labels、failed gates、模型權重與舊分數都保留。這裡的held-out是指未用來選這套校準規則的reference來源；這些舊test資料先前已經被舊模型scorer使用，不能冒稱新增了一份完全沒看過的model benchmark。

我們能說的是，舊recovery結果需要附上reference與分母定義。不能從這張圖宣稱memory提升，或直接比較rigid與deformable的因果難度。正式採用新reference、重新評分、涉及訓練labels的公平重訓，以及合格clean dynamics仍是不同工作。從零訓練仍等survey確認。

**補充：**兩split合併的最大XYZ座標分量差9.44e−16m、UV差1.14e−13px、native／analytic交點距離差1.32e−10m；這是幾何一致性，不是模型EPE。六來源舊診斷array bytes保持不變。

**證據：**[完整validation QA](../../../experiments/2026-10-27-world-memory/LEGACY_VALIDATION_REFERENCE_QA_zh_TW.md)・[完整held-out reference QA](../../../experiments/2026-10-27-world-memory/LEGACY_HELDOUT_REFERENCE_QA_zh_TW.md)。最新full tests177passed、2skipped；原生Office播放未在本機驗證。

## 第 50 頁｜IWS Web Demo — PushT Failure Cases

**這頁狀態：**刻意保留空白，等報告者放自己的官網 demo；目前沒有可照念的已驗證 failure 結論。

**錄影放上後可用的講述模板：**

接下來這個例子是我直接在 IWS 官網 demo 操作 PushT 的個人觀察。先看開始的畫面，然後看我施加了什麼操作；我觀察到的現象是「［填入實際錄影可見的變化］」。在這段操作後，生成的物體與我預期的推動反應出現差異。

這個例子主要用來展示系統在某個互動情境中的 failure mode。目前我沒有對這次官網執行取得獨立 physical GT、完整 checkpoint hash 與內部 state，也沒有完成同 seed 重複的定量對照。因此我會把它標為 human observation，而不是放進前面的 benchmark 分數，或直接宣稱它證明某種 memory 機制失效。

如果要把這個例子變成正式研究證據，下一步應該先記錄可取得的 demo 版本、完整操作順序與時間點，保存原始錄影，再設計能重播、能控制條件的對照。現在先請大家看具體的視覺現象。

**補充：**方括號是待補內容，不能未填就當成實際結果念出。若尚未放入影片，直接跳過這頁。

## 第 51 頁｜IWS Web Demo — Rope Routing Failure Cases

**這頁狀態：**同樣保留給報告者自己的 Rope Routing demo，沒有預先編造現象或結論。

**錄影放上後可用的講述模板：**

最後這個例子是 Rope Routing 的官網互動。我先指出初始繩子與障礙物的位置，以及這次希望觀察的互動，再播放完整操作。這段影片中，我直接看到的是「［填入實際的穿越、斷裂、漂移、接觸或其他現象；只填真的發生者］」。

如果繩子在生成中看起來仍然存在，我們還需要問它的連接性、與工具接觸的位置、以及繞過障礙物後的形狀是否符合這次操作。相反地，如果畫面變模糊或物體消失，也不能只靠這段錄影就確定原因是 memory，而非 dynamics、rendering 或操作介面的條件。

這頁與前面的受控實驗是不同層級的證據：它提供真實使用中的失敗線索，幫助我們提出可驗證的假說；之後仍要在同一場景與動作下改變可用歷史、建立正確 GT，再檢查模型是否因記憶資訊不同而恢復不同的 hidden configuration。

**補充／結尾：**若已有錄影，可用一句具體觀察收尾，再接回下一步的 controlled A／B／C。若沒有錄影，就跳過，不需要為空白頁補一個想像的 failure。

---

證據入口：[PushT codec與persistence](../../../experiments/2026-10-27-world-memory/PUSHT_CODEC_CONTROLS_zh_TW.md)・[Matched cloth GT](../../../experiments/2026-10-27-world-memory/MATCHED_CLOTH_GT_zh_TW.md)・[E0–E6](../../../experiments/2026-10-27-world-memory/EXPERIMENTS_zh_TW.md)。
