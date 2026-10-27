# Weekly progress deck：設計與證據凍結

2026-10-27。使用者已同意開始製作，並要求總表用純數值table取代heatmap；其餘設計保留。本文件是可執行storyboard，尚未製作／發布完整投影片。預設15–20分鐘主報告，英文投影片與逐頁英文講稿；方法細節、資料限制及完整數表放附錄與講稿。

## 敘事

六片手標影片的tracking audit → 成功與共同失敗 → 為何需要測試hidden-state prediction → IWS pipeline → 已完成診斷與負結果 → 可保留的結論及下一個受控實驗。

已有結果的數字與影片取自本次設計前已完成、可稽核的來源；正在跑的pretrained adaptation、natural development與未完成E6全cohort不填入結果。自建IWS基線失敗要明示，不能以美化版型掩蓋或暗示它是官方pretrained能力。個人官網demo觀察與研究cohort分開。

## 視覺語言

- 16:9，白底、深灰標題與大留白；單一藍綠強調色，失敗標記才用暖色。無漸層、裝飾性圖案或3D圖表。
- 大標題32–36pt、一般正文22–26pt，主要表格最低約16–18pt；每頁一個重點，通常不超過三段短句。密集表格拆頁，完整數字保留備用表與CSV。
- Pipeline以可編輯向量方塊／箭頭呈現；圖示中的encoder、latent history、dynamics、decoder名稱與程式一致。官方模型／自建重訓兩條線使用固定標籤。
- 每個tracker一頁，2–3部可比影片＋極短數字／一句觀察；優先固定Paper／Shirt／Tray三場景，另用共同failure頁交代Wiping。保留成功與失敗，來源先選定後製作，避免只挑最好看的段落。
- H264影片配poster與click-to-play；另提供可點完整影片來源。PDF是靜態版，播放以PPTX／HTML版驗證。字幕保留clip、frame range、播放速度與GT／prediction圖例，不生成或插值不存在的GT。

## Main story：20頁草案

| 頁 | 英文標題 | 視覺與內容 |
|---|---|---|
| 1 | Tracking Under Occlusion: Weekly Progress | 標題、日期、一條從tracking到world-state的細線圖 |
| 2 | Six Videos, Twelve Primary Tracking Settings | 12主要設定×6片＋macro PCK@4純數值表格；表頭六張縮圖，3deform／3rigid分色細線；不跨時間資訊宣稱公平排名 |
| 3 | Sampling, Support, and Incomplete Settings | 6個完整對照設定另表；partial與checkpoint unavailable明確N/A，覆蓋所有已有設定 |
| 4 | Chat UI GPT 6 high | 單模型2–3影片、各clip數字與macro66.13%；標示稀疏6張／批與batch lookahead，模型名稱按原紀錄 |
| 5 | TAPTRv3 R18 | 單模型相同來源影片，macro70.06%；native causal與chat-sparse對照分清楚 |
| 6 | Track-On-R | 單模型影片，macro63.39%；代表較強的一般causal tracker |
| 7 | TAPNext++ | 單模型影片，macro54.68%；例子含成功與偏移 |
| 8 | BootsTAPIR | 單模型影片，macro55.13%；明示offline future access |
| 9 | Wiping Remains a Shared Failure Case | 一張GT情境圖＋逐模型PCK小圖；稀疏GT的49個有效位置標籤，無精確recovery-latency推論 |
| 10 | What Does IWS Predict? | RGB→encoder→9-slot latent history＋actions→dynamics→next latent→decoder；回饋箭頭 |
| 11 | Released IWS in Its Original Domain | 官方Rope／PushT兩支已完成原場景影片；外觀與state正確性分開，不與自建domain直接排名 |
| 12 | From Replay Checks to State-Memory Tests | E0–E2官方線與E3–E6物理GT線的簡單流程；明確標出自建scratch dynamics |
| 13 | More Context Improves Prediction in Released IWS | E1 H1／2／5／9兩條RGB MSE曲線；五sources／task、三sampling seeds；joint visual/action context |
| 14 | Masking Output Is Not the Same as Changing History | P0 output-only／P1 predict-then-observe／P2 conditional open-loop三個小圖，搭配E2已驗收結果 |
| 15 | State Readout Did Not Beat Simple Controls | probe示意＋H1 bank-minus-control source-level CI點圖；rigid／rope，不利於目前readout |
| 16 | Counterfactual Interventions Did Not Rescue State | A/B history swap與anchor小圖＋目前E5負結果；不是cloth左右fold實驗 |
| 17 | Rope: Separate Reconstruction from Forecasting | 同一模型、GT／AE／One-step／Open-loop對照；AE與one-step是privileged診斷 |
| 18 | Rigid: The Clean Baseline Also Drifts | 相同四欄對照，顯示問題不限Rope |
| 19 | What the Evidence Supports | 三欄：已驗證工程／目前有限的負結果／尚未建立的memory主張；E6僅列完成範圍，不報未完成勝負 |
| 20 | Next: Natural Occlusion and Causal Memory Tests | visible→natural occlusion→hidden state→reappearance；A history、B matched folds、C structured memory，全部標planned |

每個模型視覺化頁以同一套簡潔版型呈現；若有不可解碼／非同時刻素材，先保留可核對的poster與完整影片連結，不用假動畫補足。

## 六頁技術附錄（主報告後，個人空白頁之前）

A1：Six clips／immutable queries／PCK、δ avg、AJ、visibility與missing的定義及分母。

A2：全部18個完整設定＋部分／N/A的完整數表與CSV來源。

A3：逐幀causal、window lookahead、offline、Chat batch與chat-sparse的實際資訊預算。

A4：IWS checkpoint來源、訓練設定、P0/P1/P2與GT／oracle資訊流；物理GT弱互動限制。

A5：E4／E5完整數值、100sources的統計單位、seed處理與解讀邊界。

A6：E6已訓練模組、matched supervision／容量、指定H200成本範圍與尚未完成項目。

## 最後兩頁：留給使用者

27. **IWS Web Demo — PushT Failure Cases**
28. **IWS Web Demo — Rope Routing Failure Cases**

僅放英文標題與一致的頁碼／細線，內容留白。使用者後續放自己的螢幕錄影／截圖；不代寫未觀察的failure原因。兩頁留在整份deck最後，不被附錄推到中間。

## 講稿與交付格式

製作階段預定交付：可編輯PPTX、靜態PDF預覽、HTML影片播放版，以及逐頁英文speaker notes。每頁notes依序交代說法、設定、結果能支持什麼、限制、來源路徑；主頁不塞入長段落。完整報告版附錄可在講稿後閱讀。新的已驗收結果以獨立頁插入，不重寫舊頁的證據身分。

## 已核對來源

- 六片完整矩陣：`docs/experiments/2026-10-27-long-memory/ALL_MODELS.csv`／`ALL_MODELS_zh_TW.md`，12primary＋6complete controls，另1partial。六片等權macro，不用標註列混池。
- Chat：`docs/experiments/2026-10-26-chat-tracking/ALL_SIX_RESULTS_zh_TW.md`、`TEMPORAL_ACCESS_zh_TW.md`；保留原UI回報名稱，不推定API版本。
- 新long-memory trackers：`docs/experiments/2026-10-27-long-memory/RESULTS_zh_TW.md`、`VISUALIZATION_AUDIT.json`；36runs／72videos已decode。
- 一般tracker：總表逐列run路徑連到既有relocalization／DINO對照／歷史六片結果；製作前逐支再核對所選影片與GT frame mapping。
- IWS：`docs/experiments/2026-10-27-world-memory/E0_RESULTS.md`、`E1_RESULTS.md`、`E2_RESULTS.md`、`H1_AUDITED_RESULTS_zh_TW.md`、`EXPERIMENTS_zh_TW.md`、`FOUNDATION_RESULTS_zh_TW.md`、`PRETRAINED_BASELINES_zh_TW.md`。
- 研究修正：`REDESIGN_AND_VALID_CLAIMS_zh_TW.md`。使用負結果時保留validity限制，不把稽核／訓練完成當成memory方法成功。
