# IWS 遮擋記憶研究：從模型、程式與影片理解 E0–E6

更新：2026-10-28。**E0–E6尚未全部驗收完成。**本文件先解釋研究，再列實驗與證據；排程、配額與各時間點的完成數放在第14節。

**E6最新增量：**rope seed2 slots已完成1,100-case獨立數值readback，55,700 scalar comparisons、最大差異1.12757e-17；producer／audit均COMPLETED0:0。新增1,100後累積dated＋incremental驗證 **17,600／19,800**，未重新讀取全部舊arrays，也不是H3。最後rigid seed2 GRU／slots共2,200僅完成輸入核對，fresh容量檢查缺約7.38GiB，尚未提交GPU。[增量、未提交原因與完整證據](E6_RECOVERY_20261028_zh_TW.md)；[V10英文簡報／中文講稿](../../presentations/weekly_20261027/v10/README.md)。下面原16,500等敘述保留其當時snapshot。

**Held-out參考收尾：**[完整200test來源的凍結規則QA與圖](LEGACY_HELDOUT_REFERENCE_QA_zh_TW.md)通過40,000幀幾何／320,000-ray pairs與1,800個分母獨立重算。L18有eligible點的來源，rigid49→100／100、rope30→41／100，rope contact仍0／33。沒有讀取模型預測或調門檻；這是test reference技術驗證，不是新模型test score，尚未採用新GT／重評分。

**完整validation參考收尾：**[200來源geometry／visibility QA與圖](LEGACY_VALIDATION_REFERENCE_QA_zh_TW.md)把相同規則擴展到rope與rigid各100個validation來源，40,000幀與320,000-ray pairs通過，1,800個eligibility條件獨立重算。L18至少有一個可評分點的來源，rigid從45／100變100／100、rope35／100變42／100；rope contact仍0／33。這是reference分母問題的範圍，不是模型recovery accuracy或memory改善；原GT與模型分數保留。

**E6 新增正式數值核對：**rigid seed1 slots／rigid seed2 FF兩組各1,100 cases，已完成獨立array／source hashes、固定IDs與全部score windows核對（合計120,400 scalar comparisons），producer與CPU audits均 `COMPLETED 0:0`。扣除402個舊cases，只新增1,798，累積dated＋incremental驗證為 **16,500／19,800**；其他舊arrays沒有因此被宣稱重新驗證，完整H3與baseline品質驗收仍缺。Rope seed2 slots正在H200續跑。[增量證據與目前續跑條件](E6_RECOVERY_20261028_zh_TW.md)保留原數字、failed attempts與科學限制。

**新增 legacy 參考適用性核對：**[舊資料 render geometry／eligibility](LEGACY_REFERENCE_ALIGNMENT_zh_TW.md)驗證六個 development sources 的 qpos 與 RGB-derived geometry 有 5 ms 積分階段差；只在 evaluator 還原後，1,200 幀材料座標可重現，且部分 recovery 分母明顯改變。沒有改寫 GT／timestamps 或重算模型分數，all-point XYZ 數值定義仍保留。

**新增 GT 量測校準：**[自然 visibility／MSAA 控制實驗](NATURAL_VISIBILITY_CALIBRATION_zh_TW.md)核對 30,720 條射線，並以同一保存狀態的 4×／0× MSAA 重播，確認原深度取樣與像素中心的偏差會影響 known-visible 分母。Rigid f93／f95 的八點幾何可見，舊 confidence 僅保留三點；原 FAIL 仍保留。Visibility 分層／recovery eligibility 需重新校準；固定 XYZ、all-point position error 與官方實拍 PushT 結果未改。沒有新模型訓練或推論。

**新增 A／B 設計核對：**[Cloth 歷史視窗與目標可辨識性](CLOTH_IDENTIFIABILITY_zh_TW.md)顯示，三組配對的 H9 真實 RGB＋actions 在目標 f136–152 完全相同，但 f152 的兩個 GT 影像只差 1 個像素；原充分重現段已重新讀到不同觀測。因此必須分開 hidden 物理狀態、首次露出與讀入 reveal 後的恢復，不把後段成功直接歸因於遮擋前 memory。這是既有來源分析，不是模型推論結果。

**2026-10-28收尾：**[官方pretrained PushT clean／partial／full](PUSHT_PRETRAINED_OCCLUSION_V2_zh_TW.md)已完成六組A100推論與八支影片獨立核對；模型全部參數與buffers不變，兩來源各24幀full遮擋通過source影像檢視。這仍是合成定時影像遮擋與P1診斷，不能歸因於memory。另有[從零訓練完整survey](IWS_FROM_SCRATCH_SURVEY_zh_TW.md)，依你的要求等待確認，尚未啟動下載／訓練。

**新增官方權重部分遮擋展示：**[PushT 從下往上穿過黑條：設定、10 個完成條件與影片](PUSHT_PARTIAL_OCCLUSION_zh_TW.md)。使用未訓練修改的官方 `pusht_cam1` 權重與官方實拍片段，兩個場景各比較 native clean、P1 clean、窄／中／寬黑條。此處 P1 是先預測、再寫入當前真實觀測的額外流程；不是官方 native rollout，也不是物理橋。六個黑條條件皆為部分遮擋，不能當成 full-occlusion 或 memory-capacity 證據。

**後續定位已完成：**[PushT AE／persistence 對照](PUSHT_CODEC_CONTROLS_zh_TW.md)顯示，不執行 dynamics 的當前 masked-image AE 也有黑條外失真，六條件約為對應 clean AE 的 4.98–7.83 倍；這進一步限制了 memory 歸因。[Cloth 左右摺疊配對 GT](MATCHED_CLOTH_GT_zh_TW.md)的三個開發來源則通過獨立核對：完全遮擋時整張 RGB 相同 25 幀，重現 45 幀且材料點配置／摺疊順序仍不同。這是 Experiment B 的場景驗收，尚無 learned cloth model 的記憶預測結果。

**2026-10-28舊線獨立收尾與更正：**[自然codec適配結果](NATURAL_CODEC_VALIDATION_zh_TW.md)證實encoder不變、16/16來源的可見繩索RGB誤差改善；原始GT RGB的藍色IoU卻僅0.0309，先前以低object IoU判定品質不足的讀出器未校準，該解讀需撤回，原數字保留。這仍不是新的WM／memory結果。[Rigid V7 GT收尾](NATURAL_RIGID_V7_CLOSURE_zh_TW.md)的數值／幾何可重算，但原return gate仍全未通過，部分邊界由known-visible點數及像素數閾值中斷。[E0–E6逐項驗收清單](ACCEPTANCE_LEDGER_20261028_zh_TW.md)區分已完成診斷與尚缺正式實驗，整體仍未完成。

**研究有效性修正：**使用者指出GT互動過弱，且Rope與Rigid兩支影片的L0生成均不合格；目前兩類結果均不能把生成失敗歸因於memory failure。灰幕／已知occluder-bit診斷也不等於自然遮擋。自然partial/full對照、cloth左右fold matched counterfactual及完整p/v/f/c memory尚未完成。現有數字保留為診斷證據，主研究路徑須先補足資料與clean-dynamics gate；見[研究有效性檢討與缺項](RESEARCH_VALIDITY_REVIEW_zh_TW.md)。

**影片模型來源：**`WM native`指自建MuJoCo資料上重新訓練、未加E6 memory的IWS架構；不是官方發布的pretrained dynamics示範。Shared AE由官方rope權重warm-start後適配500updates，各類dynamics從隨機初始化訓練3000updates。影片目前屬失敗診斷；原標籤未充分表達這項區別。兩類皆正在做[AE／單步／連續預測前置診斷](FOUNDATION_PROTOCOL_zh_TW.md)。

修正後的完整研究順序與逐項可保留結論，見[實驗重設與仍有效的結論](REDESIGN_AND_VALID_CLAIMS_zh_TW.md)。以下保留原實驗的實際設定與證據，不能視為修正後設計已執行。

新完成：[兩類AE／單步／連續預測對照影片與結果](FOUNDATION_RESULTS_zh_TW.md)。24cases已核對；這是baseline失敗定位，不是memory改善證據。

另附：[完整官方pretrained在原場景的比較影片](PRETRAINED_BASELINES_zh_TW.md)。它們來自已稽核E1a caches，與自建MuJoCo模型的domain／初始化不同，不能直接排名。

最新完成：[保留 pretrained dynamics 初始化後的 matched clean-generation 比較](PRETRAINED_ADAPTATION_RESULTS_zh_TW.md)。相同資料／codec／3,000 updates 下，三個 rigid 開發來源的 object IoU 都提高，三個 rope 來源都下降；六支 GT／scratch／pretrained-init+FT 影片全部保留。影片仍有破碎與工具消失，尚不能說 clean baseline 已合格，也不是 memory 改善結論。

自然場景進度：[V1–V5 GT 開發與影片](NATURAL_DEVELOPMENT_zh_TW.md)。V4 曾出現「比例為0%卻只剩1–2個物體像素」的假重現，已保留並判定不合格；V5 rope 三個固定 development seeds 通過較強的面積／depth visibility／hidden deformation 門檻。這是 GT 場景驗收，rigid／cloth 與模型記憶能力尚未完成。

## 0. 用同一條繩子，一步步理解整個研究

### 第一步：先分清楚「答案」與「預測」

想像機器人正在推動桌上的繩子，畫面中央接著被灰幕遮住1.8秒。我們想知道：模型是否仍保留繩子的位置與形狀，足以預測原來那8個材料點之後在哪裡？

這裡有兩個名稱都像simulator的系統，角色卻不同：

| 角色 | 在這套實驗中做什麼？ |
|---|---|
| MuJoCo物理模擬器 | 產生物理軌跡、影像與8個固定材料點的3D答案，稱為GT |
| IWS world model | 看過前段影像與機器人動作後，預測後續；這是接受考試的模型 |
| 評估器 | 比較模型的預測與MuJoCo答案 |

這一段是E3以後的主物理實驗；E0–E2另用官方真實機器人資料檢查原始IWS，沒有同樣的材料點3D答案。GT是模擬器中的reference，並不表示已校準所有真實世界物理。

「材料點」是繩上預先選定的同一批位置：繩子彎折後仍追同一個位置，不換成附近另一個點。輸入RGB裡沒有把這8個答案點畫出來。

### 第二步：IWS保留的是內部表示，不是一份3D座標表

影像經encoder轉成一組數值，稱為latent，先理解為「影像的內部表示」。Dynamics根據最近9格表示與actions產生下一格，再把新表示放回history bank。Decoder把表示轉成讓我們看的畫面。

```text
前段真實影像 → encoder → 內部表示
                           ↓
                最近9格表示＋機器人actions
                           ↓
                     下一步內部表示 ──→ decoder → 生成畫面
                           │
                           └── 放回最近9格，繼續預測
```

可以把9格想成9頁筆記：舊頁退出前，重要內容可能已抄進新頁。因此9格window不自動代表只能記9幀；也不能只看影片裡有沒有物體，就判定內部是否保存正確物理資訊。

### 第三步：最關鍵的時間線——frame50沒有重新收到答案影像

以主實驗P2的L18為例：

| 時間 | 模型的資訊來源 |
|---|---|
| 0–31 | 提供已觀測的simulator影像prefix；原生IWS直接encode最後9張23–31，E6三方法都處理0–31 |
| 32–49 | 已知actions與「遮擋開啟」條件；之後的表示與畫面自行預測 |
| 50–95 | 「遮擋關閉」條件；仍繼續自行預測 |

**Frame50沒有注入真實繩子影像。**所以「取消遮擋條件後生成得對不對」，與「重新看到相機影像後能否校正」是兩種不同問題。後者屬P1 observation injection。

同一個受過遮擋訓練的模型，可分別測L0／L18／L40。訓練有沒有遮擋，與這次測試遮擋多久，是兩個不同欄位。第1.3節會再精確定義P0／P1／P2。

先看[同一條繩子的GT／L0／L18／L40影片](media/examples_v1/rope_native_comparison.mp4)：GT是參考答案，WM是模型生成；L18／L40不是把L0影片塗灰。再看第2.6節的標註與關鍵幀。

### 第四步：用probe測量「內部是否讀得出狀態」——E4

IWS原本沒有8個材料點的3D輸出，所以另訓練一個小讀出器probe：

```text
IWS內部表示 → probe → 8個預測3D位置 → 與GT比較誤差
```

訓練probe時固定IWS權重，只使用train資料的表示與位置標籤；最後在未見過的test場景評分。這是在測量某類讀出器能讀出什麼，不等於IWS原本就有一個定位head。

還要比較簡單猜測：last-seen先從最後可見影像估計位置，之後假設物體不動。它沒有使用frame31的GT座標。繩子若真的幾乎沒動，這個控制就會很強。

目前Rope暫定L18結果：last-seen EPE0.01849、generated-bank probe0.21671，越低越好。這表示目前probe尚未勝過簡單控制；不表示任何讀出器都無法讀出資訊，也不能單獨認定失敗原因是memory capacity。完整表與限制在第7節。

### 第五步：把「讀得出」「真正使用」「加入新記憶」分開

| 層次 | 要回答什麼？ |
|---|---|
| E4：讀資訊 | 能否從內部表示讀出有用的物理狀態？ |
| E5：做介入 | 換掉歷史後，預測是否朝對應的正確物理狀態改變？只是影片不同還不夠 |
| E6：比較方法 | 加入持續狀態的GRU／slots，是否勝過容量與監督相近的FF控制？ |

E6的FF仍有原IWS的9格history；它沒有的是額外的跨步state。只勝過原IWS也可能來自額外3D標籤，因此真正重要的比較是GRU／slots對FF。

E0先排除工程錯誤；E1／E2確認改歷史與遮擋各在改什麼；E3建立可靠物理答案。它們是讓E4–E6的數字能被解釋的前提。

### 第六步：先認識三個分數，再讀結果

EPE量同一材料點的預測位置離GT多遠，越低越好；PCK量落在容許誤差內的比例，越高越好；coverage只量有多少有限座標，不保證座標正確。Rope的PCK@0.05容許3cm，因固定尺度是0.6m。

模型把點判成hidden，位置仍須評分；missing位置算失敗。完整公式、clipping／missing與visibility分母的例子在第2.5節。程式閱讀可以從[forecast.py：`native_forecast`](../../../scripts/world_memory/forecast.py)的表示傳遞，再到[state_evaluate.py：`evaluate_states`](../../../scripts/world_memory/state_evaluate.py)的probe與評分開始。

本文回答四件事：每個實驗如何比較、驗證什麼假說、實際量到什麼，以及目前可以提出什麼主張。
原始執行前規劃見[PLAN](PLAN_zh_TW.md)，目前工作清單見[EXECUTION](EXECUTION.md)，
主test評分前凍結的統計規則見[STATISTICAL_PROTOCOL](STATISTICAL_PROTOCOL.md)。

第一次閱讀建議依序看：**第0節導讀 → 第2.6節影片 → 第7節E4小表 → 再讀第1節與E0–E6細節**。
這樣可以先知道每個畫面和數字代表什麼，再判斷它能否支持「物理記憶」。

## 1. 研究問題與基本定義

核心問題是：**觀測中看不見物體時，world model是否仍保存足以預測原來材料點狀態的資訊？**
研究不是只檢查影片是否合理，也不預設deformable一定比rigid更需要記憶。

| 名稱 | 本實驗中的定義 | 解讀限制 |
|---|---|---|
| 當前影像encoding | 對單張RGB使用原生encoder得到的表示 | Encoder本身沒有跨幀recurrent state；相同影像產生相同encoding不代表忘記過去 |
| Generated latent | Dynamics產生的下一幀latent | 可能含有從更早時間傳遞的資訊，不等同單張影像encoding |
| History bank | 下一次dynamics可直接讀取的9格歷史latent | 有限window不等於只能記9幀；資訊可能經生成latent遞迴傳下去 |
| Physical state | Simulator固定材料點的3D位置；rigid另有姿態GT | 每個episode內保留原始物理身分，不逐幀找最近點替代 |
| Probe | 凍結world model後，用train資料訓練的狀態讀出器 | Probe讀不出資訊，不足以證明所有資訊都不存在 |
| Persistent memory | GRU或材料點slots在多幀間維持的額外狀態 | 必須與相同容量、訓練資料及supervision的控制比較 |

整體邏輯為：**E0排除工程錯誤 → E1/E2確認context與遮擋介入的意義 → E3建立物理GT → E4讀資訊 → E5檢查因果作用 → E6比較方法。**

### 1.1 我們到底在研究哪個模型？

基礎模型是 **Interactive World Simulator（IWS）**。它接收影像歷史與機器人actions，逐步產生未來影像的latent表示，再把latent解碼成RGB。
本研究要知道：物體看不見時，這些中間表示是否仍帶有足以預測原來材料點的資訊，而不只是生成一段看起來合理的影片。

這裡有兩個資料階段，模型來源也不同，不能把其分數直接混成同一個benchmark：

| 階段 | 模型與資料 | 這一階段回答什麼 |
|---|---|---|
| E0–E2：released-model diagnostics | 官方`pusht_cam1`、`bimanual_rope_cam0`權重，官方真實機器人mini episodes | 原始IWS的replay是否正確？改context、遮擋或寫回觀測，會如何影響RGB預測？這批資料沒有獨立的材料點3D GT |
| E3–E6：physical-state experiments | 同一IWS架構，在自建MuJoCo rigid／rope資料上重新訓練dynamics；codec由官方Rope權重暖啟動後校準 | 有獨立物理GT時，能否讀出／保存／利用同一個材料點的狀態？ |

因此，E3以後的結果不是「官方real-world checkpoint直接在新simulator上zero-shot成功或失敗」。我們先檢查renderer domain gap，再建立匹配新renderer的模型。
主要adapter在[iws.py：`IWSAdapter`](../../../scripts/world_memory/iws.py)，訓練在[training.py：`build_model`／`train`](../../../scripts/world_memory/training.py)。

E4的Ridge／MLP是**評估用讀出器**；E6的FF／GRU／slots則是真正加入forecast loop的模組，會改變下一步使用的latent。兩者作用不同。

### 1.2 IWS裡的「記憶」在哪裡？

在本設定中，128×128 RGB經encoder變成`4×32×32` latent。Dynamics每次直接讀取9個過去latent，生成下一個latent；新的latent再放回history bank。

```text
已觀測的RGB ── encoder E ──► observed latents
                                  │
                                  ▼
            9-slot history bank + actions ── dynamics F ──► 新generated latent
                       ▲                                      │
                       └──────── 放回bank、移除最舊slot ────────┤
                                                              ▼
                                                       decoder D → RGB
```

原生forecast把**latent**往後傳，並不需要把剛生成的RGB重新encode。這是為什麼「把播放影片塗灰」本身不會消除world model內部資訊。
同時，9格window也不代表只能記9幀：舊資訊可能已經被寫進較新的generated latent，經由自回歸一路傳下去。

E3以後的核心程式可簡化為下面這段；完整實作見[forecast.py：`native_forecast`](../../../scripts/world_memory/forecast.py)：

```python
bank = encode(rgb_observed[23:32])       # 9張已觀測影像；沒有未來RGB或GT
for t in range(32, 96):
    z_next = dynamics(bank, controls[t-9:t+1], sampling_seed, t)
    bank = concatenate(bank, z_next)[-9:]
    rgb_prediction[t] = decode(z_next)   # 顯示／評分用，不會自動寫回bank
```

這是資料流示意，實際程式把forecast與render分開執行，並用獨立RNG streams保持數值可重現。
`controls[t-9:t+1]`有10格，因為官方介面要求action長度比history latent多1；E0專門驗證這個時間對齊，沒有任意對齊影像與actions。

### 1.3 三種「遮擋」是三個不同實驗

| Protocol | 程式實際做什麼 | 模型後續有沒有收到真實RGB？ | 可回答的問題 |
|---|---|---|---|
| P0：output-only mask | 只在顯示／送給tracker的RGB上加遮擋；world-model bank保持原樣 | 沒有額外觀測 | Tracker或影片讀取流程受遮擋的影響；不代表測到world-model memory |
| P1：observation injection | 先預測frame`t`，再encode實際當前觀測，寫入下一步bank；可把這個觀測局部遮住 | 有，每步在預測之後寫入 | 遺失觀測、覆寫歷史和重新看見物體，如何影響預測？這改動了原始open-loop inference |
| P2：trained occlusion＋native forecast | 訓練資料包含灰色遮擋與已宣告的occluder bit；測試從已觀測prefix開始，自行生成後續latent／RGB | **frame31以後沒有** | 在指定訓練分布與control schedule下，生成狀態是否保留有用物理資訊？ |

E2主要研究P0／P1；E3–E6主批次是P2。P2的occluder是固定image compositor：`[8:120, 8:120]`區域設為127，不參與物理碰撞。
機器人command的6個XYZ分量，加1個已知occluder bit，構成7維conditioning。遮擋不會改變底層物理軌跡。

**最容易誤讀的一點：P2在L18結束時，模型並沒有重新收到frame50的真實影像。**它只知道occluder bit已關閉，後面的畫面仍須自行生成。
所以我們可以量「取消遮擋條件後的forecast誤差」，但不能把它寫成「重新看到物體後的感測恢復速度」。P1才真的有重新注入觀測。
程式對應：[campaign.py：E2的predict-then-write流程](../../../scripts/world_memory/campaign.py)、[training.py：`SimulationInputs`](../../../scripts/world_memory/training.py)、[forecast.py：`read_forecast_inputs`](../../../scripts/world_memory/forecast.py)。

### 1.4 E0–E6分別排除哪一種解釋？

| 實驗 | 如果沒有這一步，可能把什麼誤認成memory？ | 所以這一步要建立什麼證據？ |
|---|---|---|
| E0 | Action／frame對錯、RNG串流污染、attention沒有實際執行 | 原生運算與replay可信 |
| E1 | Short context變差就直接稱為容量不足 | 先確認temporal context確實會影響RGB，並承認visual/action context一起改變 |
| E2 | 只遮顯示圖，卻聲稱模型沒看見物體；或用覆寫bank當自然遺忘 | 把display mask、感測介入、歷史覆寫分開 |
| E3 | Renderer不匹配、物理不穩定或一般dynamics不會預測 | 有可信物理GT與基本codec／動態能力的校準 |
| E4 | 影片像真的，就認為內部知道8個材料點在哪 | 凍結模型後，用train-only probe直接讀狀態，與強baseline比較 |
| E5 | Latent有差異或attention有反應，就認為資訊對預測有用 | 交換／救援歷史後，看物理預測是否朝正確方向改變 |
| E6 | 加大模型或加入3D標籤變好，就歸功persistent memory | FF／GRU／slots共享標籤、訓練budget與近似容量；比較持久狀態本身的增益 |

本文的H1/H2/H3採用[正式統計協定](STATISTICAL_PROTOCOL.md)的定義：H1為有用hidden-state readout、H2為條件式rigid／rope遮擋代價、H3為GRU／slots相對FF的收益。
原始idea在不同討論階段也用過「H1」稱呼context-duration效應；那是E1的診斷問題，不能和這裡的primary H1混成一個檢驗。

## 2. 共通設定與公平比較原則

### 2.1 資料與時間

主物理benchmark為同一MuJoCo renderer下的rigid T與rope：每類600train、100validation、100test sources。
Scene／physical seed是獨立單位；frames、材料點、遮擋長度及模型種子是重複量測。
每個source有8個預先定義的材料點。這是固定點集合的狀態研究，尚不是任意query的通用tracker。
這裡的source就是一次獨立初始化的物理rollout；同一source的不同遮擋版本共用GT軌跡。
輸入RGB沒有8個材料ID的彩色標記；影片中的彩色圈／點是事後評估overlay，沒有提供給模型。

物理時間解析度10Hz。主forecast使用實際RGB歷史0–31，原IWS直接encode最後9幀23–31，預測32–95。
主native rollout之後不再注入真實RGB。遮擋從32開始，L=18代表32–49被遮擋；L=40代表32–71。
取消遮擋條件後仍由模型生成，不能把它描述成模型重新取得真實感測器影像。

| Source frame | L0 | L18 | L40 |
|---|---|---|---|
| 0–31 | 已觀測的simulator RGB | 相同prefix | 相同prefix |
| 32–49 | Native generation，occluder bit=0 | Native generation，bit=1 | Native generation，bit=1 |
| 50–71 | Native generation，bit=0 | Native generation，bit=0 | Native generation，bit=1 |
| 72–95 | Native generation，bit=0 | Native generation，bit=0 | Native generation，bit=0 |

在生成frame40之前，bank仍包含最後一個原始觀測frame31；生成40後它退出bank，**frame41開始只直接讀到generated latents**。
這也會發生在L0，因為所有條件都採native forecasting；差別在生成狀態是否學會遮擋下的傳遞，而非是否還有外部感測器影像。
L18=1.8秒、L40=4秒；直接9格history約0.9秒。影片上的frame index和物理時間戳分開保留，避免把播放時間當原始時間。

另注意：E1/E2採官方replay產生的共同prefix（frame0初始化，再原生生成到31）；E3以後則給真實的simulator觀測0–31。
它們的初始化與可用資訊不同，因此E1的RGB分數不和E4的3D誤差作跨實驗排名。

主test長度為0／4／5／9／10／18／20／36／40；9附近測試有效window邊界，較長條件測試遞迴維持能力。
Clean與occluded版本共用底層物理軌跡。遮擋改變觀測及已知occluder bit，不改物體物理運動。

### 2.2 三種seed不能混為一談

| Seed類型 | 用途 |
|---|---|
| Physical source seed | 決定物理場景與初始條件；train/validation/test分離 |
| Model-training seed 0/1/2 | 得到三組獨立訓練模型；同一source上仍是重複量測 |
| Rollout sampling seed | 控制生成噪聲；E1/E2使用0/1/2，主物理forecast與目前E5使用0 |

三個training seeds不能當成三個sampling seeds；目前E5不能宣稱已完成多噪聲種子穩健性檢查。

### 2.3 實作與版本

IWS固定於`3ba69b41d070d7a56e79c287da5b24a7d90742aa`；模型revision為
`6705a00b8366d2399e41154c60bf6bb5c1e42a60`，mini-data revision為
`987c175bcc29ddd0f6e6e3096b2c20df300253b0`。
GPU實驗使用隔離的`.venv-iws`：Python3.11、PyTorch2.7.1/cu126、MuJoCo3.3.0。
完整鎖定套件、CLI與模組分工見[scripts/world_memory/README](../../../scripts/world_memory/README.md)。
各批次使用不可變code/config snapshot；沒有在已開始的test工作內更換模型或調參。

### 2.4 評分與操作稽核

- 位置主指標為物體尺度正規化3D EPE，越小越好；rigid尺度0.36m，rope尺度0.6m。
- 主EPE上限為1；缺失／非有限位置以失敗計入。同時保留coverage、未截斷的有限值誤差與PCK。
- 可見性另外評分，不用模型預測的invisible去排除位置錯誤。影像visibility不確定不等於物理GT位置不確定。
- Source內先平均模型種子，再計算source-level差值與bootstrap。主hypothesis的p值按預先凍結的family做Holm校正。
- 原規劃的預設最小實用差值為0.01 object-scale EPE；統計上非零不自動表示有實用意義。
- 原生encoder、dynamics、decoder與attention確實執行，保存時間對齊、hash、RNG、precision與操作計數。

### 2.5 Metrics：每個分數在量什麼？

#### 2.5.1 固定材料點的3D位置

令`p[t,i]`是第`t`幀、第`i`個固定材料點的GT位置，`p_hat[t,i]`是同一ID的預測。
原始距離為`d[t,i] = ||p_hat[t,i] − p[t,i]||₂`，單位公尺。固定尺度`s`在rigid為0.36m、rope為0.6m，是事先指定的benchmark常數，不隨每幀預測調整。

| Metric | 定義 | 解讀與缺失處理 |
|---|---|---|
| Primary normalized clipped3D EPE | 每點`min(d/s, 1)`，再對指定frames／8點平均 | 越低越好；非有限／缺失位置直接給1。GT在影像中被遮擋，仍保有物理位置GT，照樣評分 |
| Unclipped finite EPE | 只對有限位置平均`d/s` | 顯示錯誤有多大，但必須和coverage一起讀；不取代含missing penalty的primary |
| PCK@0.05 | 有限且`d/s ≤ 0.05`的比例 | 越高越好；rigid約1.8cm、rope約3cm。Missing算失敗 |
| Coverage | 有限XYZ預測的比例 | 不是visible比例，也不是成功追蹤比例；有限但錯很遠的點仍有coverage，EPE會懲罰 |

若沒有任何值被截斷，normalized EPE=0.1大約對應rigid3.6cm、rope6cm；**有截斷時不能把平均分數乘`s`就當真正平均公尺誤差**。
例如8個點中7個完美、1個missing：primary EPE=0.125、PCK=87.5%、coverage=87.5%；不會把那個missing點丟掉後報EPE=0。

材料點以原來ID評分，沒有nearest-neighbor／Hungarian重新配對。Rope使用固定element及初始化後保持不變的local surface offset；rigid使用固定geom與local coordinate。
GT知道ID，不代表均勻表面的RGB一定能辨認ID；若兩個材料點幾乎重疊，也不能單靠位置分數保證身分被正確辨識。
程式：[state_evaluate.py：`position_errors`與`evaluate_states`](../../../scripts/world_memory/state_evaluate.py)、[memory_evaluate.py：`evaluate_memory`](../../../scripts/world_memory/memory_evaluate.py)、[sim.py：`_material_points`](../../../scripts/world_memory/sim.py)。

Rigid pose補充驗收另由8個**固定對應**的預測點估計平移與yaw：translation error為`min(||T_hat−T_GT||/0.36,1)`，yaw error是wrap到±180°後的絕對角差。
不能形成有效pose的預測，translation給1、yaw給180°，並另外報pose coverage。Shape-fit residual量預測點是否符合固定rigid形狀。
這些pose指標尚待正式彙整；fit只使用固定TRAIN物體幾何與預測點，**不把預測對齊到test GT、也不以fit後的點取代原始材料點EPE**。
程式：[rigid_pose.py：`point_pose`／`pose_errors`](../../../scripts/world_memory/rigid_pose.py)。本輪只評平面XY/yaw，不涵蓋自由6-DoF。

#### 2.5.2 Visibility與位置必須分開

`point_visible_clean`來自simulator相機／深度檢查；`visibility_known`標記可否明確判定，深度殘差模糊區不作visibility GT。
外部矩形覆蓋後的expected observed visibility，是clean visibility再扣掉被compositor覆蓋的點。

Visibility accuracy是已知GT上的visible／hidden分類正確率。Reference/generated probe以輸出≥0.5判visible；memory head用sigmoid(logit)≥0.5。
**模型把一個GT可見點判成hidden，位置誤差仍照算。**Visibility不確定只影響visibility相關子集，並不抹去simulator本身已知的3D位置。
原生IWS沒有材料點visibility head；這些是額外讀出器的結果，不是官方模型原本就提供的輸出。

#### 2.5.3 影像品質：RGB MSE、PSNR、object IoU

| Metric | 定義／範圍 | 為何不能單獨證明物理記憶？ |
|---|---|---|
| RGB MSE | RGB先除255，對pixel／channel／frames平均平方誤差；越低越好 | 大部分畫面是背景。物體消失，也可能只有少量pixel受到懲罰 |
| PSNR | 每幀`−10 log10(MSE_frame)`後平均，單位dB；越高越好 | 逐幀平均PSNR不等於把彙總MSE直接換算；仍是影像分數 |
| Object ROI MSE | 只在事先固定的物體影像區域計算MSE | 比全圖更聚焦，但不告訴我們同一個材料點的3D是否正確 |
| Object IoU | 預測的顏色foreground mask與GT segmentation的交集／聯集 | 是本renderer的簡易物體存在／形狀讀出，不是通用segmentation或材料身分指標 |

Rigid的foreground採紫色差值門檻，rope採藍色差值門檻，詳見[sim_evaluate.py：`color_mask`](../../../scripts/world_memory/sim_evaluate.py)。
在外部遮擋期間，預期foreground會扣掉遮擋區；兩個mask都空時IoU定義為1。**因此，一張正確的灰幕可以有很好的影像分數，卻完全沒有證明模型知道灰幕後的物理狀態。**
PSNR／MSE實作在[evaluate.py：`observation_metrics`](../../../scripts/world_memory/evaluate.py)。

#### 2.5.4 遮擋期、重現窗與遮擋代價

- `masked`：source frames32到`31+L`。L18為32–49，L40為32–71。
- `first_unmasked5`：L18為50–54，L40為72–76。L0沒有重現事件，其同名baseline窗是32–36。
- `all32_95`：整個64步forecast平均。不同L的masked窗長度不同，所以另保留固定時間窗，避免把時間變長本身當成記憶效應。
- H2遮擋代價：同一source、同一方法的`E(L)−E(0)`，再比較rigid與rope；不是直接比較兩類的絕對誤差。

原規劃的first-unmasked15與「連續5步準確」評分已實作，待完整cohort的readback驗收。P1可分析重新注入觀測後的恢復；native P2只有occluder-bit移除後的forecast，不能稱為sensor recovery latency。
任何延遲分析都需明列可見GT區間、閾值、未恢復的censoring及時間資訊；不能只平均恢復成功的case。

具體定義：從取消遮擋的frame32+L起，材料點須有連續15幀known／clean-visible GT才符合這個額外事件分析的eligibility。於start offset0–10搜尋最早連續5幀PCK@0.05正確的位置；未恢復者保留並right-censor在10幀，同報eligible比例與成功比例。10幀=1秒，但這個restricted statistic不是未截斷平均恢復時間。材料點主要EPE不因這個eligibility而刪除。L0只是從32開始的對照窗，沒有實際取消遮擋事件。

在P1中，frame50先預測、才寫入當前未遮擋觀測，所以frame50的預測尚未利用該觀測，它最早影響51。Tracker的補充統計固定對齊frame50，用PCK@4、相同15幀eligibility／5幀連續準確規則；offline或online-window最終輸出可用的future context仍不變，因此不能把這個最終軌跡閾值時間當成實時系統何時恢復。
程式：[physical_metrics.py：`recovery_after_unmask`／`trajectory_values`](../../../scripts/world_memory/physical_metrics.py)、[secondary.py](../../../scripts/world_memory/secondary.py)。

#### 2.5.5 E5 latent差距與因果效果

`bank mean absolute difference`是A/B兩個完整history banks逐元素絕對差的平均，沒有公尺單位。
它下降不等於物理誤差下降；非零也不表示資訊有用，接近零更不等於資訊理論上完全消失。

介入效果主要看同一source的物理EPE差：例如`swap-old8 EPE − native EPE`；anchor另比正確與錯誤anchor。
若正確／錯誤anchor都以相近幅度變好，一般表示擾動或readout分布效應仍是解釋，不能稱為特定歷史rescue。
完整bank交換重現donor與sham精確重現recipient是工程控制，並不自動表示兩者物理預測正確。
程式：[counterfactual.py：`_resume`／`run_counterfactual`](../../../scripts/world_memory/counterfactual.py)。

#### 2.5.6 下游tracker與成本

下游PCK@4以128×128工作座標的4pixel為閾值，主要在GT clean-visible／known點上評分；人工遮擋期間仍保留這些位置評分，不用tracker的predicted visibility篩掉錯誤。
CoTracker3 online使用window資訊，BootsTAPIR offline可看整段影片；最終軌跡的準確度不能直接當成兩者相同資訊預算下的即時恢復能力。
程式：[secondary.py：`tracker_pipeline`](../../../scripts/world_memory/secondary.py)、[run_rgb_tracker.py](../../../scripts/run_rgb_tracker.py)。這個延伸尚未產生正式結果。

Timing須分開model loading、burn-in、dynamics、decoder、CPU readout及檔案I/O。MAC／參數量相近不保證latency或VRAM相近；目前memory的參數／主要矩陣MAC已量測。Matched-device成本已完成（原排隊6628192／6628193改由H200 steps6626706.4／.5執行，詳第9.1節）：每類固定最小numeric validation moving source、seed0／L18，Native-bank／FF／GRU／slots各1次完整warmup＋3次相同sampling0測量，逐次驗證prediction hash、完整attention及memory update counts。分別報core forecast（含burn-in）、render、CPU readout、總推論時間與resident／peak VRAM；load／input／write／GT評分不列入總推論時間。這是工程成本重複量測，不能把3次timings當3個獨立場景。程式：[cost_profile.py：`profile`](../../../scripts/world_memory/cost_profile.py)。

#### 2.5.7 如何讀平均值、CI和「有改善」？

每個source先平均frames／points，再把同一source上的模型種子平均，最後才對獨立sources算差值與bootstrap。
100sources×3training seeds仍是100個獨立scene，不是300；E5的40pairs也不因兩個worlds／多seed變成更多獨立pairs。
正式統計採10,000次source-level bootstrap；95% CI和經Holm校正的p值分開列，H1與H3的family依預先凍結協定處理。
差值為「方法減控制」，負值較好。統計上非零還需看0.01 normalized EPE的實用門檻、coverage及基線動態能力。

### 2.6 先看實際影片：同一場景，遮擋與未遮擋各生成什麼？

先辨認場景：**藍色是rope；橘色的兩個球是受XYZ指令控制的球形推具**，用來簡化機器人與繩子的接觸操作，沒有模擬完整手臂。8個材料點在繩子上；灰色矩形才是影像遮擋。

`rope_native_comparison.mp4`的畫面配置與標籤：

| 位置 | 標籤 | 代表什麼？ |
|---|---|---|
| 左上 | GT clean | MuJoCo的未遮擋參考影像 |
| 上中 | WM native L0 | 相同IWS模型，在沒有遮擋條件時自行預測 |
| 右上 | WM native L18 | 相同模型，遮擋條件在32–49開啟時自行預測 |
| 左下 | GT expected mask L18 | 直接在GT影像32–49加灰幕的參考畫面；不送回模型 |
| 下中 | WM native L40 | 相同模型，遮擋條件在32–71開啟時自行預測 |
| 右下 | 設定說明 | Source、seed、已觀測／生成區間 |

`f95`是source frame95，10Hz下約9.5秒，並非95FPS。這時L18／L40的遮擋皆已結束，所以GT clean與GT expected mask L18的影像內容應相同；L18描述整次實驗的時程，不表示每一幀都在遮擋。

三個WM panels共用同一個occlusion-trained checkpoint；L0不表示換成clean-trained模型。Native指沒有E6額外memory模組、沒有逐步真實RGB injection。0–31顯示共同觀測prefix（native實際encode23–31）；32起才是生成。Frame50／72關閉的是已知遮擋條件，並沒有把真實影像送回IWS。


以下全部從已保存的正式forecast製作，沒有重新訓練或挑選最好的生成噪聲。
選例規則是每類**最小numeric test contact seed=20002**、occlusion-trained模型、training seed0、sampling seed0。
這裡的`contact`是場景設計類別，實際在32–71的40步中，這個rigid例子有4步接觸、rope有2步；不能把名稱當成40步都持續接觸。

**影片讀法：**每支96幀、10FPS、9.6秒。0–31是相同已觀測prefix；32–95才是模型生成。
L18的bit在32–49開啟，L40在32–71開啟。各條件共用模型權重與初始觀測；機器人XYZ commands相同，已宣告的occluder bit依L改變。
**GT after31只放在參考panel，不會送回world model。**L18／L40畫面取自實際生成的RGB，沒有把L0影片塗灰來冒充模型遮擋結果。

| 物體 | 建議先看 | 未遮擋生成L0 | 遮擋生成L18 | 遮擋生成L40 | 狀態讀出比較 |
|---|---|---|---|---|---|
| Rigid T | [GT＋三個L並排](media/examples_v1/rigid_native_comparison.mp4) | [L0](media/examples_v1/rigid_native_L0.mp4) | [L18](media/examples_v1/rigid_native_L18.mp4) | [L40](media/examples_v1/rigid_native_L40.mp4) | [Native／FF／GRU／slots，L18](media/examples_v1/rigid_state_readouts_L18.mp4) |
| Rope | [GT＋三個L並排](media/examples_v1/rope_native_comparison.mp4) | [L0](media/examples_v1/rope_native_L0.mp4) | [L18](media/examples_v1/rope_native_L18.mp4) | [L40](media/examples_v1/rope_native_L40.mp4) | [Native／FF／GRU／slots，L18](media/examples_v1/rope_state_readouts_L18.mp4) |

**Rigid關鍵幀：**第一列是GT，以下三列分別為L0／L18／L40。可以直接對照取消遮擋條件的frame50與72。

![Rigid的GT與L0／L18／L40關鍵幀](media/examples_v1/rigid_frames.png)

**Rope關鍵幀：**這個例子的GT在31→50平均只移動約6.6mm，last-seen很強是合理的；rigid同區間平均移動約34.7mm。

![Rope的GT與L0／L18／L40關鍵幀](media/examples_v1/rope_frames.png)

**這兩個例子中的影像觀察：**未遮擋生成仍可見物體，但部分pusher／形狀已有偏差；取消遮擋條件時會出現斑塊或物體未正確回來。
這是特定case的質性觀察，尚不能區分memory、一般dynamics、decoder／表示分布問題。Rope的低運動量也使「保持原位置」成為很強的控制。

以下曲線以同一case的8個固定ID計算每幀normalized clipped3D EPE。灰色區是occluder bit開啟期間；前三圖為native bank probe，最後一圖比較L18的狀態讀出。
虛線`GT31 held fixed`只在評分時使用frame31 GT，表示「完美初始位置＋假設不動」；它不是未來GT oracle，也不保證在移動物體上表現好。

![Rigid單一source的每幀3D誤差](media/examples_v1/rigid_errors.png)

![Rope單一source的每幀3D誤差](media/examples_v1/rope_errors.png)

狀態影片中，圓環是GT投影、實心點是預測，顏色固定對應同一ID；不因predicted visibility而隱藏位置錯誤。
2D投影方便看錯在哪裡，3D分數仍由原始XYZ計算。即使畫面看起來合理，也不保證材料點位置正確；反之state head較好，也不保證生成影像同步改善。
這些例子只有一個source與一個training seed，**不能據此宣布某個memory方法整體勝出**。

生成／畫圖程式：[visual_review.py：`make_explanatory_videos`](../../../scripts/world_memory/visual_review.py)。
來源、checkpoint/probe間接hash、case completion hashes、FFmpeg版本、每支影片hash及逐幀解碼驗證見[media manifest](media/examples_v1/manifest.json)。
H264是方便播放的有損preview；所有定量結果使用原始保存的arrays。
影片來源是E3以後的自建simulator，不是E0–E2的官方真實攝影機episodes。其固定相機、平面rigid與有限形變也限制了真實世界3D泛化的主張。

## 3. E0：Headless replay與工程可信度

**假說／目的：**若adapter、actions或timeline有錯，後續記憶結論無效。E0先驗證研究工具本身。

**設計與設定：**PushT/Rope各1個released mini episode，同seed重跑2次，各64個新steps。
固定官方checkpoint與IWS commit；FP32、TF32關閉、完整math SDPA。真實資料conditioning由官方轉換函式與URDF FK重建，
明確標示為measured-pose conditioning，不能當成真實部署的command-only實驗。

**結果：**兩個任務的repeat與官方forward最大差異皆為0；未來RGB／actions不改變較早預測。
每64步執行64次dynamics、704次tracked attention，沒有略過attention。
另通過crop對照與32組隨機姿態的獨立MuJoCo FK檢查。

**可以主張：**在已測輸入上，replay、RNG與時間對齊可信；有效直接history為9。

**不能主張：**RGB MSE低就代表材料點3D正確、模型有長期物理記憶，或能改善manipulation。

證據：[E0_RESULTS](E0_RESULTS.md)。

## 4. E1：Context長度與舊slot是否影響預測

**假說：**較長context可能改善預測；若舊slot提供有效歷史資訊，固定其他條件後改動舊slot應影響輸出。

**設計與設定：**

| 分支 | 設定 | 規模 |
|---|---|---|
| E1a | History=1/2/5/9；同生成prefix、source、sampling noise，預測32–95 | 2tasks×5sources×3sampling seeds×4histories=120 |
| E1b | 最新latent、actions、slot數、位置indices與noise固定；只改最舊4格 | 2tasks×2sources×3seeds×3conditions=36 |

E1b包含sham、用最新latent重複替換舊格、matched perturbation；評分單步frame32。

**已完成結果：**

| History | PushT RGB MSE | Rope RGB MSE |
|---:|---:|---:|
| 1 | 0.011455 | 0.009888 |
| 2 | 0.005862 | 0.007988 |
| 5 | 0.003759 | 0.005172 |
| 9 | 0.002479 | 0.003198 |

Sham完全重現baseline。舊格重複替換使PushT變差，但Rope略好，沒有一致方向。

**Insight／可主張：**本設定下較長temporal context改善觀測預測；部分歷史介入會影響輸出。

從程式看，E1a在共同generated prefix之後，只保留最後`h`個latent，actions也取對應的`h+1`格。
E1b則保留9格與完整actions，只替換最舊4格，讓「減少context」和「固定slot位置後擾動內容」成為兩個不同控制。
入口在[campaign.py：`prefix`、`apply_read_intervention`、`execute`](../../../scripts/world_memory/campaign.py)。

**限制：**縮短history同時縮短action context，且可能離開訓練分布；不是公平的memory-capacity架構比較。
單步舊slot敏感度不能證明持續保存了正確物理狀態。不同任務也不能直接推導rigid/deformable差異。

證據：[E1_RESULTS](E1_RESULTS.md)、[E1_ANALYSIS](E1_ANALYSIS.json)。

## 5. E2：區分輸出遮擋、觀測介入與物理記憶

**假說：**遮擋位置、介入層級與資訊寫回方式，可能比「遮擋多久」更能解釋預測變差。

**設計與設定：**2tasks×2sources×3sampling seeds×7conditions=84分支。
每個t先預測，再把當前觀測encode寫回history；比較clean injection、object mask、等面積background mask，L=4/9/18。
另以實際replay檢查output-only遮擋。

**已完成結果：**

| 任務 | Clean object-ROI MSE | Object mask L18 | Background mask L18 |
|---|---:|---:|---:|
| PushT | 0.000518 | 0.006273 | 0.000533 |
| Rope | 0.000888 | 0.006435 | 0.000895 |

只遮顯示影片，latent軌跡最大差異為0。各遮擋條件frame32的第一個預測一致，沒有當前觀測提前洩漏。
把不同歷史的9格全部覆寫成相同observation encodings後，後續輸出也相同。

**Insight／可主張：**Object-region corruption會影響物體ROI預測；whole-frame MSE可以被背景變化主導。
Output-only遮擋沒有測到world model接收不到觀測的情況。

**不能主張：**Repeated overwrite造成的資訊抹除就是模型自然忘記；更長遮擋的整段MSE更高就是memory horizon更短。
因此另評分相同時間點、第一次未遮擋觀測注入之前的預測。

例如frame50剛取消遮擋時，程式先用截至49的bank預測50，再寫入真實觀測50。
所以50的預測還不能利用這張新影像，51才可能受其影響。這個順序防止把當前答案先給模型，再聲稱模型恢復了。
另外，「把9格全部換成相同encoding後，兩個world的結果相同」是我們主動令完整可讀狀態相同的控制，不是模型自發遺忘的證明。

證據：[E2_RESULTS](E2_RESULTS.md)、[E2_ANALYSIS](E2_ANALYSIS.json)。

## 6. E3：有獨立物理GT的共同場景與配對基線

**假說／目的：**只有在物理GT、觀測codec與基本dynamics可用時，才有機會把遮擋差值解釋成物理記憶問題。

**設計與設定：**

| 項目 | 設定 |
|---|---|
| 主場景 | 同MuJoCo renderer、相機與128×128 RGB；rigid T / articulated rope |
| 運動strata | Static、moving、contact，各自報告 |
| Source split | 每類600train／100val／100test |
| 物理reference | 固定geometry/local-surface IDs、3D位置、投影、visibility、qpos/qvel、commands與hash |
| Shared codec | Released rope AE warm-start，500updates，64train sources/kind，batch8，FP32 |
| Dynamics | Clean/occlusion×3training seeds/kind；3000updates、batch4、horizon10、lr1e-4 |
| Precision | Dynamics訓練BF16 mixed＋實際Flash forward/backward；評估FP32 math SDPA、TF32關閉 |

配對模型共用AE、資料source、抽樣schedule與noise draws；遮擋訓練的L從4/5/9/10/18/20/36/40抽取。
GT不進入world-model inference；只用於評分或明確標示的train supervision。

**結果與失敗：**

- Released AE直接轉到新renderer時，開發子集object IoU為0；這是domain transfer失敗，不能當成memory失敗。
- Shared AE訓練後，100validation sources/kind的object IoU：Rope0.826；最終Rigid V3再校準為0.883。
- Rigid V1少數contact軌跡出現數十至數百公尺的狀態；原finite/rigidity audit不足，相關六模型已排除。
- Cylindrical free-rigid V2的800-seed預檢仍有6個失敗，未進入訓練。
- Rigid V3改為平面XY/yaw與較短接觸路徑；800/800sources通過物理範圍與solver檢查。
- 最終採用的12/12dynamics模型皆完成3000steps，保存參數更新、checkpoint hash及實際操作紀錄。

**Insight／可主張：**Codec、物理資料與模型操作需要分層驗收。有限值與合理影片都不能單獨保證資料有效。

**限制：**Rigid V3不涵蓋自由6-DoF；兩類物體接觸路徑與動態難度仍不同。

這裡的rope是MuJoCo elastic cable近似，8個點按element拓樸採樣，local surface offset在初始化時選定、其後不再重選。
這保持每個episode內的材料身分，但不是dense cloth tracker。`static`／`moving`／`contact`也是場景設計名稱，必須再看量到的位移與接觸數，不能只憑名稱假定難度匹配。
生成與檢查分別在[sim.py：`generate`、`tool_command`](../../../scripts/world_memory/sim.py)、[sim_audit.py：`audit_sim`](../../../scripts/world_memory/sim_audit.py)、[physics_preflight.py](../../../scripts/world_memory/physics_preflight.py)。

Shared AE沿用早期sim訓練影像微調的checkpoint；Rigid換成V3後另做完整validation重建檢查，而不是重新訓練另一個codec再把結果混用。
12個正式dynamics模型則分別使用有效的Rope V1／Rigid V3資料。這個區分使「codec能重建」與「dynamics能預測」維持獨立驗收。
還要檢查全可見moving序列是否勝過last-seen／velocity；若未通過，不把遮擋失敗單獨歸因於memory capacity。
圖像codec校準成功也不代表材料點或dynamics已通過。

證據：[E3_SETUP](E3_SETUP.md)、固定設定`configs/world_memory/dynamics_rigid_v3.json`及各run的status/specification。

## 7. E4：Frozen state probes與強baseline

**H1：**生成狀態中存在可讀取的hidden physical-state資訊，且在遮擋期間優於validation預先選定的強基線。

**設計與設定：**分開訓練reference-image與generated-state讀出器，避免把兩者的分布落差混成「忘記」。
Generated probes使用64train sources/model、100val；current latent或9格ordered bank先空間pool到8×8。
Ridge與兩層256-wide MLP（2000updates）由validation選擇；test不調參。

控制包括action-only、matched64-source action-only、current observation、estimated-last-seen、estimated velocity及source-shuffled labels。
GT-last-seen是privileged oracle，不列入一般baseline勝負。
Primary為occlusion-trained model、L18、masked window；每個model seed在validation選最強控制，再固定到test。

| 讀出／控制 | 實際可用資訊 | 為什麼需要它？ |
|---|---|---|
| Generated-current probe | 目前generated latent；先由32×32 pool成8×8，得到256維 | 問物理狀態是否能從目前生成表示讀出 |
| Generated-bank probe | 預測後bank中的9格ordered pooled latents，共2304維 | 問完整可讀history是否比只讀目前latent更有用；不是把9格平均後當成一格 |
| Action-only | Commands、累積平均commands、時間與遮擋flag | 排除由固定控制腳本／時間直接猜狀態的可能；另列64-source matched版本 |
| Estimated last-seen | 只把frame31的影像讀出位置固定到95 | 排除「物體幾乎不動」造成的表面成功；初始化不是GT位置 |
| Estimated velocity | 用frame30／31兩次影像讀出差，按固定速度外推 | 排除簡單動態外推；也顯示小讀出噪聲被長期外推放大的風險 |
| Source-shuffled probe | 相同訓練budget，把整條source label在regime內打亂 | 檢查模型是否只學到資料先驗／平均形狀；不是更強的tracking方法 |
| GT last-seen | 評分器知道真實frame31位置，之後假定不動 | Privileged控制，用來理解初始化誤差；不是提供未來GT、也不是移動場景下的誤差下界 |
| Current-observation readout | 評分器直接encode當前實際影像（按條件遮擋） | Codec／readout診斷；比native forecast多了當前RGB，不能放進主H1的同資訊baseline排名 |

歷史輸出檔的`privileged`布林欄只標記`oracle_`命名的方法；判斷資訊預算時應以上表與實際reader為準，尤其不能把`current_observation`誤當成native-only預測。
正式H1的candidate清單已明確排除current-observation readout。

Ridge／MLP的選擇只看validation。Generated probe使用64個獨立train sources，各取L0／L18和固定frame stride；重複的時間點不增加獨立source數。
即使完整latent裡有資訊，8×8 pooling、有限readout類別或64-source訓練仍可能使它讀不出來。因此negative probe結果不能推成「任何讀出器都不可能成功」。
程式：[probes.py：`pooled`、`ordered_bank_features`、`action_features`](../../../scripts/world_memory/probes.py)、[generated_probes.py：`fit_generated_probes`](../../../scripts/world_memory/generated_probes.py)、[state_evaluate.py](../../../scripts/world_memory/state_evaluate.py)。

**Rope暫定test結果：**100個獨立sources，3training seeds先在source內平均；normalized clipped3D EPE，越低越好。

| 方法 | L18遮擋期間EPE |
|---|---:|
| Estimated last-seen | **0.01849** |
| Action-only | 0.05173 |
| Estimated velocity | 0.05796 |
| Generated-current probe | 0.10334 |
| Generated-bank probe | 0.21671 |

三個seed的validation皆選last-seen。Bank減去所選控制為+0.19822，source-bootstrap95%CI[+0.19536,+0.20118]。
這是表現較差的方向；跨兩物體的family校正與最終raw-artifact audit尚未完成。

**目前可主張：**這個Rope集合中last-seen很強；目前的固定讀出器尚未建立H1。
只勝過action-only不足以支持有用物理記憶。
平均結果也可能被低運動量案例主導，因此保留全部sources並分strata報告，不挑掉不利或容易的case。

**不能主張：**Latent完全沒有資訊。Probe可能受空間pooling、函式類別或生成分布影響；需要E5及可見狀態校準一起判讀。
目前也不能由Rope單類結果推導H2。

證據：[E4_ROPE_INTERIM](E4_ROPE_INTERIM.json)。進度：Rope與Rigid皆3/3test cohorts完成。

**Rigid暫定test結果：**同樣為100個sources、3個training seeds、occlusion-trained模型、L18 masked window。

| 方法 | Normalized 3D EPE |
|---|---:|
| Constant-velocity estimated | 0.10190 |
| Last-seen estimated | 0.13106 |
| Action-only，600train sources | 0.30608 |
| Generated-current trained probe | 0.32198 |
| Generated-bank trained probe | 0.52610 |
| Generated shuffled-label control | 0.61345 |

Rigid目前的bank readout也未優於簡單運動控制。Bank優於shuffled-label probe，與「優於strong baseline」是不同檢驗，不能互相替代。
證據：[E4_RIGID_INTERIM](E4_RIGID_INTERIM.json)。後續獨立重算已完成，正式H1結果見下表與[完整稽核結果](H1_AUDITED_RESULTS_zh_TW.md)。

| H1：bank減validation選定控制，normalized clipped3D EPE | 平均差 | source-level 95% CI | Holm p |
|---|---:|---|---:|
| Rigid | +0.424192 | [+0.407310, +0.440533] | 0.000200 |
| Rope | +0.198218 | [+0.195325, +0.201193] | 0.000200 |

正值代表bank較差。各100個獨立test sources，3training seeds先在source內平均；10,000次bootstrap／sign-permutation，跨兩個主檢驗作Holm校正。這是固定readout與budget下不利於H1的證據，不證明latent完全沒有資訊，也不識別失敗原因。所有主E4／E5保存的分數已獨立重算，共8,310,048個scalar checks，最大差7.30e−12；[JSON與來源](H1_AUDITED_RESULTS.json)、[原始差值表](H1_AUDITED_EFFECTS.csv)、[發布檔轉換紀錄](H1_PROMOTION_PROVENANCE.json)。

### 7.1 乾淨動態能力的validation檢查

為避免把一般預測失準當成記憶失敗，另檢查L0、32–95全視窗：每個regime先在validation選擇last-seen或constant-velocity中較強者，
比較generated-state讀出誤差，三個training seeds先在source內平均。以下是occlusion-trained模型在**無外部遮擋L0**的結果；負值表示probe較好。

| 類別／regime | 獨立validation sources | Current probe減控制 | Bank probe減控制 |
|---|---:|---:|---:|
| Rigid moving | 33 | −0.21469 | −0.16144 |
| Rigid contact | 33 | −0.11194 | −0.07929 |
| Rope moving | 33 | +0.05405 | +0.06564 |
| Rope contact | 33 | +0.05103 | +0.06634 |

**Insight：**Rigid在這些非靜止validation條件具有超過簡單運動控制的讀出能力；Rope尚未建立同等證據。
因此Rope的遮擋失準可能混合一般動態預測與讀出品質問題，不能單獨歸因於memory capacity。
這是validation診斷；控制選擇也使用同一validation set，CI不是新的confirmatory test，不據此修改已凍結的主模型或test規則。
完整clean／occlusion-trained模型與static／moving／contact分層見[CLEAN_VALIDATION_COMPETENCE.csv](CLEAN_VALIDATION_COMPETENCE.csv)，
輸入hash與計算記錄見[CLEAN_VALIDATION_COMPETENCE.json](CLEAN_VALIDATION_COMPETENCE.json)。

另一份已完成的3-seed validation診斷也顯示，額外監督後的Rope FF／GRU在L0仍未優於所選last-seen／velocity控制：

| Regime | FF減控制 | GRU減控制 |
|---|---:|---:|
| Moving，33sources | +0.02415 | +0.04369 |
| Contact，33sources | +0.04076 | +0.05468 |
| Static，34sources | +0.03692 | +0.06230 |

這是validation上的能力檢查，正值表示較差；slots當時尚無完整3-seed validation，所以不拿不完整組合比較。
它進一步說明目前Rope問題不只發生在長遮擋時；仍不能把這個診斷當成最終test或純memory-capacity結論。
來源與不完整group標記見[CLEAN_VALIDATION_WITH_MEMORY_INTERIM](CLEAN_VALIDATION_WITH_MEMORY_INTERIM.json)。

## 8. E5：Matched hidden worlds與因果介入

**假說：**若歷史中保存了有用的物理狀態，改變特定歷史應改變後續物理預測；正確歷史應優於matched錯誤歷史。

**設計與設定：**每類40組不重疊A/B source pairs，使用新seeds21000–21079，static/moving各20pairs。
遮擋期間外部RGB與conditioning必須bitwise相同；主native模型不接收後續真實RGB。
目前凍結執行L40，另有L0 codec control；在frame50介入，評分50–71與取消遮擋條件後72–95。

| 介入 | 固定／改變什麼 | 能檢查什麼 |
|---|---|---|
| Sham | 複製相同bank，其他全同 | Replay與noise控制是否精確 |
| Swap-old8 | 最新latent、actions、slot數與noise固定，只換前8格 | 較舊歷史是否有因果作用 |
| Swap-all9 | 完整bank換成donor | 完整state交換是否重現donor；也改變current latent |
| Roundtrip | Decode→uint8→encode全部9格 | 影像重編碼對表示及預測的影響；L0控制一般codec損傷 |
| Right/wrong anchor | 放回各自／另一world的已觀測frame31 | 改善是否依賴「正確」過去，而非放入任意舊影像 |

`_resume`先複製frame49之後的bank，再從50往後生成；recipient與donor的actions和sampling noise配對。
Right/wrong anchor都放到同一個最舊slot，所以是額外保留舊影像的策略，而不是證明原生IWS原本就保有這份記憶。
隨機符號控制保留donor差值的element magnitude與support，只打亂方向；不能聲稱已排除所有可能的donor資訊。
新增的「只換最新latent」及「相同舊slot擾動量、獨立隨機符號的matched擾動」補充控制尚未執行；它們用來進一步區分current-state改變、較舊歷史作用與一般representation perturbation。

**已完成的Rope局部結果：**3training seeds皆完成40pairs；同一40pairs重用，不能當120個獨立pairs。
Sham逐值重現recipient，完整交換逐值重現donor。Frame50的真實A/B材料點平均差約4.85cm。

Occlusion-trained模型A/B bank平均絕對差由frame31的0.00433降至frame71的0.0000120。
三個seed的40pairs均未出現精確零距離。**差異收縮不等於全部資訊消失，也不等於仍有可用物理記憶。**

固定generated-current讀出器在72–95的暫定EPE：

| 介入 | EPE |
|---|---:|
| Native | 0.276978 |
| Swap-all9 | 0.276983 |
| Roundtrip | 0.269422 |
| Right anchor31 | 0.267925 |
| Wrong anchor31 | 0.267926 |

**目前insight：**正確與錯誤anchor的改善幾乎相同，不能稱為成功的特定記憶rescue。
Swap的物理讀出差值很小；roundtrip也可能改善這個讀出器。一般分布／表示擾動仍是可行解釋，不能把任何介入敏感度都解釋成物理記憶機制。

**Rigid主批次的新結果：**兩個training條件、3seeds均完成40pairs，sampling seed0、L40；以下為occlusion-trained模型72–95讀出。

| 介入 | EPE |
|---|---:|
| Native／Sham | 0.607424 |
| Swap-old8 | 0.607430 |
| Swap-all9 | 0.607432 |
| Roundtrip | 0.602044 |
| Right anchor31 | 0.606299 |
| Wrong anchor31 | 0.606299 |

Frame50的A/B真實材料點平均差為6.18cm。Bank平均絕對差由frame31的0.00537降至frame71的0.00000592。
與Rope一致，正確／錯誤anchor效果幾乎相同；目前沒有支持特定物理記憶rescue的證據。
原始量值、clean條件及輸入hash見[E5_RIGID_INTERIM](E5_RIGID_INTERIM.json)。

**限制與待補項：**兩類的絕對readout誤差偏大，限制機制主張。
目前sampling seed固定0。原規劃的L18首次重現與多sampling-seed補充尚未完成，不能視為已涵蓋。
局部數字仍待整體獨立audit，沒有由這些test結果調整已執行模型或primary設定。
量值與來源hash見[E5_ROPE_INTERIM](E5_ROPE_INTERIM.json)。

## 9. E6：Persistent memory是否帶來超越容量／supervision的收益

**H3：**在同資料、supervision與相近運算量下，持續記憶改善hidden-state與取消遮擋後的預測。
**H2：**在可比較的動態條件下，deformable的occlusion penalty可能較大；不預設成立。

**設計與設定：**

| 方法 | 記憶形式 |
|---|---|
| FF | Stateless額外容量與auxiliary-supervision控制 |
| GRU | 持續global recurrent state |
| Slots | 8個固定材料點slots，持續更新其狀態 |

共同設定：Frozen occlusion-trained IWS backbone、64train sources、2000updates、batch4、96-frame unroll、L0/L18。
輸入混合50%observed sequences與50%cached native forecasts；各方法使用相同seeded抽樣。
Loss為latent/.1 MSE＋XYZ/scale MSE＋0.1 visibility BCE；3D／visibility標籤僅作train target，不初始化memory。
三者皆處理0–31的相同RGB burn-in；32起的residual latent會真正進入下一步IWS bank，不只是額外顯示點。

更具體地說，每一步先把current latent pool成256維，再接上7維controls，共263維。三個模組的差別是：

| 方法 | 狀態與head | 保留／改變什麼？ |
|---|---|---|
| FF | 263→288的MLP；沒有跨步state | 提供額外容量、相同3D／visibility supervision與latent修正能力，但不維持獨立recurrent state |
| GRU | 224維global hidden state | 把prefix與歷次預測資訊壓入單一持續向量 |
| Slots | 8個32維state、固定ID embedding、共享GRUCell；每slot輸出XYZ＋visibility logit | 以8個已定義材料ID組織狀態，不是無監督發現任意物體，也不是推論時用GT初始化slots |

三者都把hidden features轉成`4×32×32` residual，加到原IWS的下一步latent，修正後的latent再進入下一次dynamics。
Head輸出的XYZ只是同一模組的另一個輸出；「state head估對」與「decoder真的生成對」需要分開檢查。
FF控制仍使用IWS原有的history bank；stateless指的是沒有**額外**跨步state，不是整個FF＋IWS系統完全沒有歷史。
程式：[memory.py：`ResidualMemory`／`fit_memory`](../../../scripts/world_memory/memory.py)、[memory_evaluate.py：`memory_forecast`](../../../scripts/world_memory/memory_evaluate.py)。

參數約1.25M，最大比值1.01283；主要linear/recurrent MAC最大比值1.04891。
MAC不包含所有nonlinearity、memory traffic與kernel latency，實測時間另外報告。
Base IWS訓練看過較長遮擋；memory module只訓練到L18，因此L40是module的duration extrapolation。

**結果狀態：**18/18個正式模組皆完成2000steps；checkpoint／stage與64train sources的輸入紀錄SHA核對通過。完整訓練驗收見[E6_TRAINING_COMPLETION](E6_TRAINING_COMPLETION.json)。
截至三組增量稽核時，完整test完成10/18組：Rope seed0及seed1的FF／GRU／slots、seed2的FF／GRU，另有Rigid seed0的FF／GRU，各900cases。Rigid seed0 FF／GRU與Rope seed2 GRU的全部val＋test各1100cases已獨立重算所有保存的position／coverage／PCK／visibility／RGB／IoU視窗，最大scalar差<3e−17；增量證據見[E6_RECOVERY_AUDITS](E6_RECOVERY_AUDITS.json)。其餘仍分批恢復，不能把訓練完成當成評估完成。
尚無18模型完整cohort的勝負結論，也尚未執行最終獨立位置重算與統計。

尤其Rope的native clean-condition能力校準偏弱，E4/E5也未建立純memory bottleneck。
因此這一輪E6先作固定budget、額外監督條件下的受控方法比較；不能用「加模組後變好」反推原問題一定是memory capacity。

**能支持H3的條件：**GRU／slots須勝過相同額外標籤與容量的FF，並檢查position、visibility及生成影像。
只優於原IWS可能來自額外supervision或history access。只學會保留最後位置，也不能被寫成已學會複雜物理推理。
若只有state head改善，主張限於狀態估計；不能直接說decoded世界或下游操作已更正確。

**H2的限制：**使用每個source相對L0的penalty，分開static/moving/contact，另在共同motion／visibility／contact strata比較。
Rigid平面限制、不同幾何與接觸路徑仍存在，不能把物體類別平均差直接稱為deformability的因果效應。

### 9.1 已完成：同一H200上的推論成本

原排隊成本作業6628192／6628193在開始前取消，改用已配置且確認無compute process的H200，依序執行Slurm steps **6626706.4／6626706.5**，皆COMPLETED、exit0:0。IDE allocation保留。使用原凍結`cost_diagnostics_code_v1`，兩類均固定validation moving seed10001、training seed0、L18、sampling0；每方法1次完整warmup＋3次固定噪聲測量。

下表每列是**生成64幀**的3次平均；GPU皆為NVIDIA H200、FP32 math attention、TF32關閉。不是完整作業從啟動到結束的wall time，沒有把Python／模型載入與檔案I/O混進推論速度。

| 類別 | 方法 | Core＋prefix/burn-in秒 | Decoder秒 | 總推論秒 | Torch peak allocated GiB |
|---|---|---:|---:|---:|---:|
| rigid | native_bank | 0.970 | 3.013 | 3.986 | 0.6104 |
| rigid | ff | 1.013 | 3.083 | 4.096 | 0.6160 |
| rigid | gru | 1.016 | 2.985 | 4.002 | 0.6155 |
| rigid | slots | 1.024 | 3.032 | 4.057 | 0.6165 |
| rope | native_bank | 0.970 | 2.992 | 3.964 | 0.6104 |
| rope | ff | 1.013 | 3.091 | 4.104 | 0.6160 |
| rope | gru | 1.033 | 3.110 | 4.144 | 0.6155 |
| rope | slots | 1.041 | 3.112 | 4.153 | 0.6165 |

![E6 H200成本分解](E6_COST.png)

**量測帶來的insight：**在這兩個固定案例，總推論約4秒，RGB decoder約佔四分之三；額外memory主要增加core／burn-in部分。三個memory方法的Torch peakallocated約0.615–0.616GiB，原生約0.610GiB。這是已測設定的工程成本，尚不足以把方法作一般速度排名，也不能證明accuracy變好。

Native使用9張prefix encodes，memory使用32張burn-in encodes；CPU bank probe和GPU memory heads的路徑也不同。Memory heads的成本已在core內，另列CPU readout接近零不代表head免費。Torch allocated不包含全部CUDA context／driver／外部配置，所以不是nvidia-smi的整張卡總使用量；reserved另存於CSV。圖中誤差棒為3次repeat SD，不是獨立source uncertainty或95% CI。

每次實際執行64次dynamics、704次attention及192次decoder；encoder為9或32，memory更新96次。同方法的三次prediction hashes完全一致。原始checkpoint／readout／source hashes另行重算通過。完整計時、模型載入秒數、source與code provenance見[E6_COST_PROFILES](E6_COST_PROFILES.json)，彙總見[E6_COST_SUMMARY.csv](E6_COST_SUMMARY.csv)。

## 10. 原始想法的延伸實驗

執行前補充協定、控制與資訊預算見[EXTENSION_PROTOCOL_v2](EXTENSION_PROTOCOL_v2.md)；它是在主E4／E5結果已知後制定，與最初凍結的primary統計協定分開。

這些正式工作排在主cohort獨立驗收後。先前因50-job上限取消的jobs沒有執行結果。
先前CPU dispatcher也在quota中斷後失敗，未提交延伸實驗。恢復前須重新檢查儲存budget與依賴；每次提交都保存Slurm IDs，主驗收通過才啟動延伸。

| 延伸 | 設計與設定 | 驗證內容與目前證據 |
|---|---|---|
| 遮擋比例 | 每類20預先選定test sources；clean/occlusion模型seed0；workspace fractions25/50/75/100%，L5/10/20/40；先預測再注入觀測 | 分開比例與長度效應。名義workspace比例不等於真實物體遮擋率，必須另報GT object-pixel coverage；正式結果尚無 |
| WM→tracker | 每類20sources、8conditions×2trackers=320cases；CoTracker3 online-window與BootsTAPIR offline；相同frame31初始2D queries，比較actual RGB、actual-RGB output mask、WM_L0、WM_L0 output mask、WM_L18與FF/GRU/slots生成影片 | 測生成錯誤如何傳到2D追蹤；實際RGB control有真實future access，WM arms只有生成future，不能混為相同資訊；正式結果尚無 |
| Released task/camera sensitivity | Rope cam1、Single Grasp cam0、Bimanual Sweep cam0；5sources×3sampling seeds×4conditions/model | 比較native H1/H9與clean/masked observation injection；下載完成、正式測量尚無。Rope兩camera共用source身分，不能倍增n |
| Cloth/self-occlusion | 同renderer的不可伸長三角sheet；128train/40val/40test；固定8個非角點vertices（5邊緣＋3內部）；獨立AE、native models與matched memories | 第二版backend3pilot通過，fold cases開發點集合約17–18%時間self-occluded；正式資料尚未生成。零bending模型不代表已校準真實布料 |

Cloth第一版在fold時出現solver instability，已保存失敗。第二版改為constraint-based sheet並通過pilot。
Cloth query metadata的舊interior描述已在正式生成前更正，物理程式AST（除文字）、點ID與208個sources全部不變；舊manifest保留，新manifest獨立命名。對照hash與AST驗證見[CLOTH_QUERY_METADATA_CORRECTION](CLOTH_QUERY_METADATA_CORRECTION.json)。
Query集合在開發pilot後、正式test生成前全域固定；實際IDs為18/22/26/36/40/54/58/62，包含邊緣與內部點，並非全部嚴格位於網格內部；不按每個test未來可見性挑點。
Cloth是獨立延伸cohort，不把不同codec／資料設定混成H2主效應。Released-task sensitivity使用各任務自己的模型與mini-val，不能稱為未訓練任務的zero-shot transfer成功。

## 11. 證據目前支持到哪裡

| 主張 | 目前判定 |
|---|---|
| Adapter確實執行原IWS，時間／RNG／操作正確 | 已建立，限已驗收設定 |
| 更多context改善這些released-task RGB預測 | 已建立，不能拆解成純視覺memory效應 |
| 觀測介入與背景變化能影響影像分數 | 已建立；不能直接推導物理狀態 |
| 新renderer需要codec/data calibration | 有直接失敗與修正證據 |
| Rope hidden physical state能被目前probe讀得比強baseline好 | 尚未建立；暫定結果不利於H1 |
| Latent完全沒有歷史資訊 | 未建立；目前甚至沒有精確bank碰撞 |
| 正確anchor特別有效 | 目前未建立；Rope錯誤anchor改善幾乎相同 |
| Persistent memory有公平比較下的收益 | 等E6完整test與audit |
| Deformable普遍比rigid更需要記憶 | 目前不能主張 |
| 2D tracking改善代表3D或manipulation改善 | 不能由本套2D下游控制單獨主張 |

## 12. 尚未完成的驗收

1. 完成所有Rigid/Rope E4–E6 cohorts，核對planned/completed/failed與所有輸出hash。
2. 對E6保存的固定ID位置重算誤差、coverage與timeline；完成source-level統計與預定校正。
3. 補列Rigid translation/yaw指標；原始材料點EPE不以pose fitting取代。
4. 補足原規劃的E5 L18／多sampling-seed控制，保留目前L40單sampling-seed結果。
5. 本次已提供固定source的10支影片／4張圖；其餘預定regime的GT/prediction overlays與failure videos仍待完整批次產生。
6. 分批執行ratio、tracker、transfer與cloth延伸；所有失敗與負結果保留。
7. 全可見dynamics與readout未達標時，結論標為一般預測／表示問題或識別不足，不強行寫成memory-capacity failure。

**完成標準是實驗與證據完整，而不是H1/H2/H3必須得到正面結果。**

## 13. 從一列結果追到程式與原始輸出

以本文件的Rope影片為例，原生L18的本地forecast folder是：

```text
results/world_memory/formal_pipeline_v1/
  e4/test_forecasts/rope/occlusion/trainseed0/sampling0/test/contact/seed20002/L18/
    predictions.npz   # generated latents、RGB、source_frame_ids32..95
    banks.npz         # 預先指定時點的完整history bank
    reference.npz     # evaluator-only物理reference
    run.json          # source、模型、precision、操作計數與時間
    completion.json   # 完成狀態與各檔SHA-256
```

`occlusion`在這個路徑代表**模型訓練條件**，`L18`代表**本次測試occluder schedule**；兩者不是同一個欄位。
原生`predictions.npz`沒有原生3D head。文件中的native state曲線，是拿這裡的generated latents，經E4已訓練且凍結的generated-bank probe讀出，然後和GT比較。
E4的legacy `points/`便利輸出只保存reference-domain的`generated_current_latent`，不能把那份檔案誤當成主要的generated-bank-trained probe輸出。

對照E6，保存的`e6/forecasts/<kind>/seed<model_seed>/<method>/<split>/.../predictions.npz`另有`xyz`、`visible_probability`與固定`point_ids`。
這些是額外memory模組直接輸出的head，並且其residual已參與後續IWS dynamics，不是事後把GT點畫回影片。

| 想查的問題 | 程式入口 |
|---|---|
| 模型真的執行attention嗎？FP32／RNG怎麼處理？ | [iws.py：`IWSAdapter`／`random_stream`](../../../scripts/world_memory/iws.py) |
| Future RGB／GT會不會混進forecast inputs？ | [forecast.py：`ForecastInputs`／`read_forecast_inputs`](../../../scripts/world_memory/forecast.py)、[輸入隔離測試](../../../tests/world_memory/test_forecast_inputs.py) |
| 灰幕和occluder bit如何在訓練時套用？ | [training.py：`SimulationInputs.__iter__`](../../../scripts/world_memory/training.py) |
| Probe如何訓練，history如何pool？ | [generated_probes.py](../../../scripts/world_memory/generated_probes.py)、[probes.py](../../../scripts/world_memory/probes.py) |
| 物理位置／visibility／影像分數怎麼算？ | [state_evaluate.py](../../../scripts/world_memory/state_evaluate.py)、[memory_evaluate.py](../../../scripts/world_memory/memory_evaluate.py) |
| E5究竟交換哪一格、固定什麼？ | [counterfactual.py：`_resume`](../../../scripts/world_memory/counterfactual.py) |
| E6的state、residual與head在哪裡？ | [memory.py](../../../scripts/world_memory/memory.py)、[memory_evaluate.py：`memory_forecast`](../../../scripts/world_memory/memory_evaluate.py) |
| 最終source-level平均、CI、Holm與H2分層？ | [final_report.py](../../../scripts/world_memory/final_report.py)、[cohort_audit.py](../../../scripts/world_memory/cohort_audit.py) |
| 本文影片／圖怎麼重做？ | [visual_review.py：`make_explanatory_videos`](../../../scripts/world_memory/visual_review.py) |

程式連結指向目前worktree，方便理解；**真正已執行的數值版本以每筆artifact的snapshot／SHA為準**。
主config凍結在`results/world_memory/formal_pipeline_code_v4/formal_pipeline.json`；原monolithic Rope seed2使用該code，既有forecast恢復使用`phased_pipeline_code_v1`。最後3個缺失memory fits使用`training_only_code_v1`，只執行訓練並寫正式stage，不啟動forecast。其memory source selector曾因cloth支援改為first64numeric seeds；AST核對除了selector外訓練算術相同，且主資料實際選出的128個檔案、順序與舊版本完全相同，見[E6_TRAINING_COMPLETION](E6_TRAINING_COMPLETION.json)。
本次配額中斷後的恢復會保留既有完成cache與失敗紀錄，不把重新提交當成結果。

本地`results/`、`data/`、checkpoint大檔不隨Git發布；本文、summary tables及這次選定的10支短影片／4張圖是可分享入口。
影片來源和checksum列在[manifest](media/examples_v1/manifest.json)。這使讀者能從一個畫面追到source、模型／probe與程式版本，而不只看到沒有來源的截圖。

## 14. 執行狀態與歷史快照

截至本次更新：18/18個memory fits已完成並驗證，12/18組test輸出完成；原三組加Rigid1 FF與Rigid0 slots，共五組各1100case的完整數值重算已通過。先前已驗證快照加上這些組別新增cases，累計13,855/19,800cases通過artifact核對；五組另通過全部保存視窗的獨立數值重算。獨立E4／E5重算作業6628592／6628593與collector6628594均COMPLETED0:0，H1 family結果已發布；其餘E6／H2／H3仍待完成。Rigid seed1 FF與Rigid seed0 slots已完成數值驗證，H100上Rigid1 GRU仍恢復中。這些數字的核對不表示兩類visual baseline已合格。

目前仍執行的forecast恢復為6628182（Rigid0 slots）、6628326（Rigid1 FF），6628327（Rigid1 GRU）尚待排程；quota guard6628361只監控固定允許清單中的本研究恢復作業。

以下是先前發布的13:29快照，保留其時間與驗證範圍；不是把所有caches都宣稱已完成科學驗收。

更新：2026-10-27。這是一份持續更新的研究紀錄，**E0–E6 尚未全部驗收完成**。
最新狀態：Rigid與Rope的E4、E5主批次皆已完成；2026-10-27 11:35 EDT左右，scratch達到300GiB個人配額，剩餘E6及監控／彙整工作中斷。
清理快取後正進行恢復；截至13:29 EDT的已驗證快照，E6有15/18個模組完成訓練，7/18個完整test shards完成；10,556/19,800個validation＋test cases通過完成檔與artifact hash核對，其餘9,244個尚待完成。這個快照不包含後續恢復作業正在新增的cases。
這是cache完整性檢查，**不等於最終位置重算、統計及整體驗收已完成**。E4／E5的數字仍明列為暫定；E5補充控制及原始想法的延伸也尚未全部執行。
中斷、已回收空間與恢復驗收見[儲存恢復紀錄](STORAGE_RECOVERY_zh_TW.md)；Rope seed1 slots恢復作業6627977已成功完成，全部1,100個val＋test cases重新核對artifact hashes；目前依原凍結設定分批恢復rigid seed0 FF／GRU／slots（6628109／6628181／6628182，H200）、rope seed2 GRU（6628110，L40S）及rigid seed1 FF／GRU（6628326／6628327，H100）；提交與完成仍分開計。
