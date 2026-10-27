## 第 31 頁｜A clear board view can still hide the object

**這頁要傳達：**保留一個很具體的 GT 驗收失敗：遮擋比例歸零，並不表示物體已有效重現。

**可直接講：**

這一頁的兩欄都是物理 GT，沒有 world-model prediction。左邊拿掉灰色板子，右邊保留板子；工具與物體的物理狀態完全相同。請先看繩子進入板子後方，再看工具推到後段停下來時的畫面。

早期規則用「拿掉板子時看得到的物體像素，有多少被板子再擋掉」定義遮擋比例。後段這個比例可以變成零，因為剩下的一兩個繩子 pixels 沒被板子擋住。但同時，橘色推板仍擋著幾乎整條繩子，所以左欄只剩一到兩個物體像素，保存的材料點可見性也是零比八。

因此，把這段叫作 reappearance 是錯的。我們保留原先 weak gate 的數值與通過紀錄，另外清楚判定它不符合真正研究需要，沒有回寫舊分數來掩蓋問題。這也說明為什麼只有 ray 或百分比檢查不夠，還要直接看參考畫面與分母。

下一輪不只讓工具在推動後撤離，也先固定更強門檻：足夠的 reference area、實際可見且 known 的固定材料點、至少十個連續有效重現 frames，以及實際完整遮擋期間的位移與形變。這樣才不會把只剩一個像素的畫面當成成功。

**補充：**舊輸出沒有保存 depth samples，所以這裡零比八是 primary visibility output 的檢視，不宣稱它已被獨立重算。Mask 的分母與區間有獨立核對。這是資料場景失敗，不能拿來宣稱 IWS 記憶失敗。

## 第 32 頁｜Natural rope GT passes stronger development gates

**這頁要傳達：**V5 三個固定 rope 開發案例通過更強的資料驗收；還不是模型記憶能力的結果。

**可直接講：**

這張表是新的 V5 實際驗收。選的是事前排第一個的 rope 候選，必須三個 development seeds 都通過；不是看完影片再選單一最漂亮案例。完整遮擋需要至少二十個 board-off reference pixels，且至少百分之九十九被板子擋住。

重現則需要面積至少是初始三十二個 frames 中位數的一半，不能低於二十個 pixels；至少四個固定材料點被判定可見且 known，並且連續至少十個 frames。這裡三個 sources 的有效重現長度分別是二十、十三、二十三 frames；面積最少九十三、八十九、八十七 pixels，可見且 known 的點至少五、七、四個。

完整遮擋區間裡也不是靜止的。三例平均材料點位移約一百四十六、二百一十九、二百零八毫米；pair-distance change 約二十一、三十二點九、三十二點八毫米。後者是相對完整遮擋第一幀，二十八組固定材料點 pair 的距離改變取平均，再看區間最大值，所以不會把單純剛性平移當成形變。

這一輪另有六個 rope cases 與三個 rigid cases 未通過更強門檻，全部保留。獨立核對還原了所有 material state、camera depth、mask 比例以及 visibility／knownness 分類。Depth 分類是從保存的 raster samples 重算，沒有宣稱另寫一套 renderer。

現在可以說 rope 場景有足夠的可見歷史、隱藏運動與形變、有效重現，可以進入下一階段的 codec 與 clean dynamics 驗收。還不能說任何模型記得了繩子，也不能把三個近似場景的 seeds 當成跨物體與跨環境的泛化證據。

## 第 33 頁｜Visible history → hidden motion → reappearance

**這頁要傳達：**把量化門檻與實際物理影片對起來，並確認圖中沒有 WM 輸出。

**可直接講：**

這三支影片就是前一頁的三個固定 sources。每支左欄移除遮擋板，右欄保留板子；兩欄使用相同保存的物理軌跡。藍色是繩子，橘色是推板，灰色是從一開始就存在的三維遮擋板。

請先看起始階段，物體在板子前方可見；接著左右推板以有時差的動作推動繩子，讓它在遮擋期間仍然移動與形變；最後工具抬高並往兩側撤離，才真正露出足夠面積的繩子。與前一頁的失敗不同，現在不是靠剩餘一兩個 pixels 得到零遮擋比例。

播放速率是十 FPS，與保存的每個 action interval 零點一秒一致。三個 sources 全部展示，沒有因為哪一段比較難看就略過。物體的 pixel coverage 與材料點可見性仍是兩種量：有些點即使板子不再擋住，也可能因為自我遮擋而不可見，因此畫面下方另外列出有效重現 frames 與最少可見點數。

這裡要再強調，兩欄都是 physical GT，不是 IWS 已經成功生成的結果。下一步會先確認 encoder／decoder 在新場景能否重建，再驗收沒有額外遮擋介入時的 native dynamics，最後才在相同 scene、actions、seed 下做 full／short／corrupted／persistent pre-occlusion memory 的對照。Rigid 與 matched cloth 也仍要各自完成資料與觀測匹配驗收。

**轉場：**若接自己的官網 demo，提醒那是另一個層級的 human observation；不要把這裡的 synthetic GT 驗收與官網實拍外觀混成同一個 model result。

