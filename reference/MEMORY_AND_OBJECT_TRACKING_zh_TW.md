# Memory：從 point tracking 失追到 SAM 物體追蹤的對照

2026-10-13。狀態：**依使用者最新指示先做文獻survey；以下memory方案暫定，尚未推論**。
這份文件區分人工觀察、已測量結果、程式事實與下一輪假設。

先讀[Memory、遮擋恢復與材料點身分survey](MEMORY_TRACKING_SURVEY_zh_TW.md)。
新增核對包括SPOT的visibility-guided初始特徵傳遞、DAM4SAM的可靠distractor
anchors、SAM2Long的多memory路徑，以及Track-On2 v2已比較的固定容量分區
更新。以下方案保留作診斷選項；實作前先對齊既有方法、干預與時間設定。

## 起點與已有證據

使用者觀察：在**其他影片**上，SAM2／SAM3只給第一幀提示，能自行追到結束，
沒有依賴中途人工補點。影片、checkpoint、prompt種類及API模式尚未固定；
目前是質性經驗，不是六片的已計算比較。

原六片中，遮擋／翻面後不恢復與錯點重新出現值得研究memory，但尚不能從
動作較長、遮擋較久與失追的關聯，證明memory是原因。外觀、位移、候選搜尋
與身分可辨識性都可能共同改變。

已完成數字與負結果：

- [完整量化表](../docs/presentations/progress_20261013/QUANTITATIVE_RESULTS_zh_TW.md)：六片八模型、公開GT、密集擦桌、候選聯集、紋理×更新。
- [統一結果與洞見](RESEARCH_RESULTS_zh_TW.md)：位置／visibility／oracle的證據範圍。
- [人工逐模型review](SIX_VIDEO_INSIGHTS_zh_TW.md)：背景吸附、false-hidden、wrong reattachment。

晚期GT282＋fresh-state的AllTracker／CoTracker3在283–306是24/24，
但同時更換位置、當前外觀與state，不是純memory對照。
自動history／support先前zero admission，不能視為有效memory干預後的負結果。

## 已核對的本地實作事實

Track-On-R／配對DINOv3 Track-On2的介面可分開存取`q_init`、`point_memory`及
`temporal_mask`。目前發布設定的推論memory長度72，visibility threshold0.8。

1. 每幀從原始`q_init`的clone開始，並讀取歷史。已有initial anchor，不能把
   「加入固定query身分」本身當新方法。[trackon.py](../external/track_on_r/model/trackon.py:475)
2. `q_new`每幀寫入，最新memory slot直接設為可讀，之後才算visible；
   hidden預測也可能留下可讀歷史。這是**實作事實**，不是memory污染已被量到。
   [trackon_predictor.py](../external/track_on_r/model/trackon_predictor.py:176)
3. 前一幀的輸出`xy`沒有直接作為`track_frame`的state輸入；不能只改輸出座標，
   就稱為「位置修正但memory不變」。[track_frame介面](../external/track_on_r/model/trackon.py:467)

## SAM提供的具體啟發

SAM2保留prompted-frame記憶與近期預測的spatial memory，另用object pointers
表達物體層級資訊；在first-frame-only VOS設定中保留第一幀記憶。
這是借鏡「穩定參考＋近期狀態」的依據，不代表需要照搬它的容量。
[SAM2原論文§4](https://arxiv.org/html/2408.00714v1)。

SAM3的concept-video模式把detector與memory tracker分開；原文說只保留物體
有信心存在的影格，並週期性用高信心detection mask重新提示tracker，補入比
單靠tracker自身預測更獨立的參考。這不等於所有SAM3視覺prompt API都啟用
相同detector更新策略，實驗須固定checkpoint／API／prompt模式。
[SAM3原論文§3](https://arxiv.org/html/2511.16719v1)。

相關預印本[Rethinking Memory Design in SAM-Based Visual Object Tracking](https://arxiv.org/abs/2512.22624)
研究短期appearance與長期distractor-resolving memory的分工；其頁面標明部分
結果可能更新。目前只作文獻定位，不採用其分數作本專案測量，也不宣稱
「雙層memory」本身新穎。

**待驗證的可轉移設計：**什麼時候存、存什麼範圍、讀哪段歷史，以及何時用
獨立證據修正memory。SAM的物體身分與我們的物體內部材料身分分开驗證：
同一件衣服的mask正確，不認證原腋下／角點仍被追到。

## 暫定診斷選項：同一歷史的memory讀取反事實

先使用Track-On-R及配對DINOv3 Track-On2，從既有development來源建立實作
parity；原六片是case study，公開GT sources按已存在split處理。
本階段不替換query位置／初始外觀、不讀未來影格、不訓練模型。

對每個評估幀固定相同`q_init`、相同frame features、相同baseline歷史bank：

| 條件 | Memory讀取方式 | 驗證問題 |
|---|---|---|
| M0 原始 | 全部原始可用slot | 原系統參考 |
| M1 無歷史 | mask掉全部過去slot，保留當前query slot | 歷史是否幫助／傷害當下定位？ |
| M2 預測可見歷史 | 只讀在写入時被模型判visible的slot | GT-free visibility read filter能否改善當下輸出？ |
| M3 GT品質歷史 | 只讀當時GT可見且baseline位置誤差<4的slot | 可靠歷史是否具有潛在價值？**privileged** |
| M4 數量匹配隨機歷史 | 從同bank取與M3同樣數量的slot，seed預先固定 | 改善是否只因讀得更少？**oracle-count control** |

各分支的bank一律取M0的原始歷史，GT品質只用已過去時間的記錄，但依然是
query後GT資訊，M3／M4不能標成可部署GT-free方法。
只提交M0的state到下一幀；其他條件是單幀counterfactual，不是新的完整軌跡。
Memory tensor長度、temporal embedding與query/support數不變，避免同時改容量。
M4控制slot數，但沒有完整匹配slot年齡；若有差距，再加年齡分層匹配對照。

另報M3的past-GT覆蓋、可靠slot數與空memory比例。未知GT不標成「已知錯誤」。
若原baseline過去沒有可確認的正確位置，M3可能沒有可靠slot，不能把這種
空bank的負結果說成「可靠memory也無效」。原六片稀疏區間先作case study；
有充分已知時序GT的公開來源才適合正式評估這個oracle。

必要驗收：M0和官方adapter相同輸入的輸出parity；q_init每幀不變；拒讀slot
確實不進attention key；baseline bank及模型參數不被其他分支改寫；attention
實際執行。任何parity問題先修正，不能用有限輸出假裝干預成功。

## 第二優先：將有效策略放入完整追蹤

若M1／M2／M3顯示有可重複收益，再比較逐幀實際累積的baseline、visibility
admission、短期＋保護參考、多假設／verified admission；固定容量的分區更新
需包含Track-On2 v2 TableVIII已有schedule作對照，不能將雙層更新本身當新方法。记录admission次數、
slot數／年齡、空memory比例、GT錯誤寫入比例及後續失追；GT只作事後診斷，
不能替部署策略決定接收。對拒收造成更少memory的情況加預先定義的稀疏化對照。

若oracle可靠歷史也無法改善，優先檢查初始外觀、候選生成與當前可辨識性；
不能只因memory無效就認定encoder或材料鄰接無效。

## 第三優先：SAM物體memory是否幫助材料點

在同一影片固定first-frame-only visual prompting，不給後續人工修正。
SAM3的concept detector模式另列，因為其自動detection／re-prompt增加不同線索。
兩個問題分開量：

1. 衣物本體mask／object ID是否能穿過遮擋恢復？有獨立mask GT才報IoU；
   少量人工mask或qualitative overlay不冒充完整mask benchmark。
2. 在物體恢復後，point tracker能否找回原材料點？比較原tracker、相同初始
   region提示但不傳遞mask，以及SAM傳遞的object region／context。

Object mask可以提供搜尋範圍與物體上下文，但不直接產生材料correspondence。
比較soft region evidence與明確的GT-mask oracle，避免不可靠SAM mask把正確
候選全部刪掉。所有query ID／GT不變；報額外初始提示、模型與時間成本。
材料memory的後續方案可保存局部外觀＋材料鄰接證據；不是只保存mask內一個
任意可見點。這尚屬方法提案。

## 評估與決策

- 位置、visibility、correct+visible、missing和accepted coverage分開。
- 分遮擋時長與memory age；觀察性分層只顯示關聯。容量／時間跨度分开干預，
  相同影格重複不能代替真實觀察密度實驗。
- 再現後5／15／30 exported-frame窗口、恢復延遲與持續成功；GT不完整時
  右設限或N/A，不插值。UV／geodesic只在GT及輸出支持時使用。
- Scene／source為獨立單位，配對差值與CI；已看過的held-out用於選方法後
  僅屬探索性，確認結論需新source plan。新的樣本數只按timing與事前目標決定。
- 若SAM物體追得好而材料點仍錯：支持兩層身分的任務差距，不能只靠mask分數
  宣稱材料memory成功。若模型都失去物體：先處理物體再定位與外觀線索。

這輪僅完成資料／state／文獻audit和實驗規劃，尚未下載或跑SAM，尚未提交
memory GPU批次。既有baseline、verifier、DINOv3及cue96已完成；CPU文件watch
不增加實驗結果，互動allocation仍在不代表GPU實驗仍在推論。
