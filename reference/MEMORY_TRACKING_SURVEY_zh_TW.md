# Memory、遮擋恢復與材料點身分：文獻整理

更新：2026-10-13。Deformable Object Tracking 的主題式 survey。
涵蓋18篇核心工作，另列1篇語意追蹤補充；方法、結果與限制以原論文為依據。
本輪沒有新增模型推論。論文報告的分數與[本專案結果](RESEARCH_RESULTS_zh_TW.md)分開。
[來源版本、章節與官方程式入口](../docs/literature/2026-10-13-memory-survey/SOURCES.md)。

## 我們要從文獻回答什麼

研究起點是六部影片的人工觀察：遮擋、翻面或摺疊後，點可能停在舊位置、
持續被判hidden，或重新出現在另一個角／桌面。使用者另在其他影片觀察到
SAM2／SAM3只給第一幀提示，也能把物體追到結束。這提供比較動機；
它尚不是同影片、同提示及同GT的point-versus-object比較。

核心問題是：**位置暫時不確定時，如何保留原材料點的身分；候選重新出現後，
如何避免把合理但錯誤的點接成原點？** Memory是可能機制，尚未證明是失追原因。

每篇依相同問題閱讀：存什麼、保護什麼、何時更新、讀哪些歷史、如何淘汰、
何時重搜，以及如何驗證接回。特別區分三種目標：

| 目標 | 追蹤單位 | 成功例子 | 仍需要另驗證 |
|---|---|---|---|
| Object identity | 一件物體／一個mask／box | 同一件衣服重新出現後分割正確 | 衣服內原腋下點的位置 |
| Point correspondence | 一個初始影像query | 再出現時2D位置與visibility正確 | 相近的不同材料點／層是否混淆 |
| Material identity | 同一物理材料位置 | 摺疊、接觸、翻面後仍對應同一表面位置 | 證據不足時如何保留歧義與拒絕錯誤接回 |

搜尋以point tracking memory／feature drift／occlusion、SAM memory selection、
multiple hypotheses及canonical correspondence為主，沿核心論文追溯引用。
這是有範圍的機制整理，不是窮盡全部tracking文獻的systematic review。
不把各種dataset與指標混成一個排名，也不從2D結果推論下游操作已改善。

## 機制比較：point tracking

| 工作 | 身分／歷史表示 | 更新與讀取 | 遮擋後恢復 | 時間與限制 |
|---|---|---|---|---|
| [TAPTRv3](https://arxiv.org/html/2411.18671v2) | 原始query content＋歷史point features／visibility＋初始patch context | 每幀保留初始content；歷史attention按visibility加權 | scene cut觸發global matching | Online；scene-cut trigger不能泛稱所有失追都重搜 |
| [Track-On2](https://arxiv.org/html/2509.19115v2) | 初始query＋可擴張point memory | memory attention；原設定FIFO；新版另比較固定容量、不同更新週期 | patch classification→candidate re-ranking→sub-patch定位 | Frame-causal；長memory不保證更好 |
| [SPOT](https://arxiv.org/html/2503.06471v2) | 初始frame features在後續位置的表示＋GRU motion state | visibility-guided splatting寫value；近期image features作key；短FIFO | 經memory增強當前特徵，再估初始至當前flow | Streaming dense tracking；長遮擋可能退化成pairwise matching |
| [ReTracker](https://openaccess.thecvf.com/content/ICCV2025/papers/Tan_ReTracker_Exploring_Image_Matching_for_Robust_Online_Any_Point_Tracking_ICCV_2025_paper.pdf) | 初始query＋歷史feature patches | 推論只存高confidence patches；temporal attention | 前幀local confidence低→下一幀global re-tracking | Online；弱紋理與錯誤高confidence仍有風險 |
| [MFTIQ](https://arxiv.org/html/2411.09551v1) | 原始template＋不同時間跨度的flow-chain候選 | IQ直接看原始／當前影像和chained flow，重新估品質與遮擋 | 從候選chain中挑品質較佳者 | Online候選選擇；最後仍選一條，不是材料身分posterior |
| [TAPNext++](https://arxiv.org/html/2604.10582v1) | recurrent tracking state | 長序列訓練、roll augmentation、hidden位置監督 | 訓練re-entry能力；以AJ_RD評估 | Frame-causal；訓練分布與memory policy須分開 |
| [GenPT](https://arxiv.org/html/2510.20951v1) | 同query的多模態軌跡分布 | flow matching產生多條window trajectories | confidence或GT oracle選樣本 | Sliding-window設定；GT best-of-N非部署結果 |
| [Verifier／Track-On-R](https://arxiv.org/html/2603.12217v1) | 初始query與多tracker候選的局部／時間特徵 | Candidate Transformer估各候選可靠度 | 選可信候選，並產pseudo-labels訓練Track-On-R | Verifier是offline；蒸餾後Track-On-R是causal單模型 |

## 機制比較：SAM與video object tracking

| 工作 | 存什麼 | 選擇／保護方式 | 對我們的借鏡 | 主要邊界 |
|---|---|---|---|---|
| [SAM2](https://arxiv.org/html/2408.00714v1) | mask-conditioned spatial features＋object pointers | prompted-frame參考＋近期unprompted memory | 穩定參考與近期狀態分工 | First-frame VOS與多次互動prompt設定分開 |
| [SAM3](https://arxiv.org/html/2511.16719v1) | appearance／conditioning memory；concept模式另有detector | confident-presence memory；高confidence detection mask週期性re-prompt | 引入比自身追蹤輸出更獨立的恢復證據 | 不泛化到所有visual-prompt API；額外detector線索須計入 |
| [XMem](https://www.ecva.net/papers/eccv_2022/papers_ECCV/papers/136880633.pdf) | sensory／working／long-term prototype memory | 不同更新速度；working滿時consolidation；長期容量有界 | 有效歷史可跨過近期buffer淘汰 | Prototype聚合可能不適合直接保存精確材料座標 |
| [Cutie](https://arxiv.org/html/2310.12982v2) | pixel memory＋object memory／queries | object transformer修正pixel readout；foreground/background attention | 局部匹配加物體與背景上下文 | Object語意不能取代內部材料correspondence |
| [SAMURAI](https://arxiv.org/html/2411.11922v1) | 選出的可靠object memories | mask affinity、object occurrence、Kalman motion三項篩選 | 寫入／讀取可靠度應納入運動證據 | Object box運動不等於布料各點的非剛體運動 |
| [SAM2Long](https://arxiv.org/html/2410.16268v3) | 每個假設有自己的memory bank與累積score | constrained tree保留多路徑；不確定時增加mask多樣性 | 錯誤觀測不立即鎖死唯一memory演化 | 樹展開到當前；最終最佳整條path的輸出是否回改須釘實作 |
| [DAM4SAM](https://openaccess.thecvf.com/content/CVPR2025/papers/Videnovic_A_Distractor-Aware_Memory_for_Visual_Object_Tracking_with_SAM2_CVPR_2025_paper.pdf) | Recent Appearance Memory＋Distractor Resolving Memory | 保存可靠且含干擾物的anchor；target absent時避免更新RAM | 記住「如何區分錯點」，也記住目標外觀 | 原文也提internal distractors；尚需材料尺度與GT的直接對照 |
| [Rethinking Memory Design](https://arxiv.org/html/2512.22624v1) | 將SAM2-era policies轉到SAM3；RAM＋DRM hybrid | 凍結backbone，比較memory規則與組合 | 同backbone、同prompt、同預算比較策略 | 預印本部分表格未完成；不採為完整驗證／排名 |

上表的SAM／VOS方法一般可從初始提示逐幀propagate；「只給第一幀」仍須明確
記錄給的是point、box或完整mask。互動式補prompt與SAM3自動detector refresh
帶來不同資訊，不能混成相同的prompt budget。

## 逐篇重點與可以借用的部分

### 1. TAPTRv3：保護原始content，再讀可靠歷史

§3.1–3.2將位置更新與初始content分開；用visibility-weighted long-temporal
attention讀history。初始patch context也參與匹配。§3.4 global matching明確
只在scene cut啟動。[方法與消融](https://arxiv.org/html/2411.18671v2)。

**啟發：**把initial anchor與可更新history拆開；visibility權重可以減少不可靠
觀測的影響。它已有spatial context，不能把「加鄰域」本身說成新方法；
我們需要測材料鄰接在self-contact時能否提供image patch以外的證據。

### 2. Track-On2：容量、時間跨度與訓練時長是三個變數

新版§IV-E3–7同時分析memory移除、IME與update schedules；固定總容量的
短／長期不同更新週期已有實驗。§IV-F指出uniform／repetitive regions仍漂移。
[v2全文](https://arxiv.org/html/2509.19115v2)。

**啟發：**我們本地adapter已有immutable `q_init`，不能稱為新增identity anchor。
目前本地FIFO每幀寫入是程式事實；論文已試的分區schedule仍應列比較對照。
訓練時長的消融不等於推論時多留幾個slot。

### 3. SPOT：將初始特徵傳到當前，並用visibility保護傳遞

§3.2–3.4用memory reading增強當前feature；將初始feature依預測flow做
visibility-guided splatting，寫入近期memory value。另有GRU sensory state。
§4.4明說極長遮擋可能耗盡可用的近期傳遞，退化到pairwise。
[方法與限制](https://arxiv.org/html/2503.06471v2)。

**啟發：**這是物體memory與point correspondence之間直接的橋接工作。
但錯誤flow會把初始證據傳到錯處；仍需區分「保留原descriptor」與
「descriptor被送到正確材料位置」。長遮擋的保護參考值得與近期傳遞比較。

### 4. ReTracker：可靠歷史與主動重搜一起做

global matching、temporal attention與local refinement處理大位移。
補充§1.4：上一幀local confidence低時下一幀重搜；§1.5：推論只存高confidence
history patches。[正文](https://openaccess.thecvf.com/content/ICCV2025/papers/Tan_ReTracker_Exploring_Image_Matching_for_Robust_Online_Any_Point_Tracking_ICCV_2025_paper.pdf)、
[補充](https://openaccess.thecvf.com/content/ICCV2025/supplemental/Tan_ReTracker_Exploring_Image_ICCV_2025_supplemental.pdf)。

**啟發：**confidence可同時控制搜尋與memory更新，兩個效果要拆開。
高confidence接錯材料點仍可能污染history。本專案尚無成功ReTracker推論分數，
這裡是文獻證據。

### 5. MFTIQ：候選品質回到原始reference重新檢查

§3.1–3.2從不同跨度的flow chains產生候選；IQ用template、當前影像與候選flow
直接估品質／遮擋，減少單靠沿途confidence累積的問題。
[方法](https://arxiv.org/html/2411.09551v1)。

**啟發：**candidate generation與acceptance分工。驗證應回到原始query的
證據；它最後選一個chain，不等同保留多個材料身分假設。

### 6. TAPNext++：長遮擋失追也可能來自訓練分布

§3使用長至1024幀訓練、periodic roll及occluded-point supervision；
§4.1定義AJ_RD：只取刷新消失時長紀錄的再出現事件，對重現至片尾計AJ，
再跨消失門檻匯總。[方法與評估](https://arxiv.org/html/2604.10582v1)。

**啟發：**不要把所有re-detection失敗歸因memory結構。AJ_RD可搭配事件恢復
延遲與持續成功；稀疏GT不能量精確延遲。Roll不等於真實cloth翻面／自接觸。

### 7. GenPT：保留多條軌跡，也要能選對

Flow matching建模同query的多模態trajectories。§5.2與Tables1–2比較模型
confidence selection與GT best-of-N，仍有差距。
[全文](https://arxiv.org/html/2510.20951v1)。

**啟發：**區分candidate recall、GT oracle、可部署selection及coverage。
它不是把所有可能位置平均成一個點；但多樣候選不會自動完成材料身分驗證。
Flow matching本身已有point tracking先例。

### 8. Verifier／Track-On-R：learned verification已有直接baseline

§4.2–4.3以初始query、候選局部特徵與時間／候選attention估可靠度；
無temporal mask的verifier可用未來幀。其pseudo-labels另用於fine-tune
causal Track-On-R。[全文](https://arxiv.org/html/2603.12217v1)。

**啟發：**我們的Custom4池要與同池oracle比較。若所有候選都錯，選擇器
不能修出新正解；若多個相似材料點都合理，才測材料關係能否改善排序。
Teacher ensemble成本與單模型部署成本分開。

### 9. SAM2：initial prompt、spatial memory與object pointers

§4以prompted／近期unprompted frames的mask-conditioned spatial features
和object pointers條件化當前分割；first-frame VOS保留初始化參考。
§8.2.3比較pointers與GRU memory。[原論文](https://arxiv.org/html/2408.00714v1)。

**啟發：**mask提供物體範圍，pointer提供物體層級摘要，兩者與精確材料點
不是相同表示。從first-frame-only設定借用穩定參考，再獨立評估內部query。

### 10. SAM3：篩選history，並加入detector的新參考

§3的concept-video系統分開detector與memory tracker；推論memory保留confidently
present frames，並週期性用高confidence detection mask re-prompt。
[原論文](https://arxiv.org/html/2511.16719v1)。

**啟發：**恢復可能來自memory與獨立detection兩者。應分開比較visual-prompt
propagation與concept detector模式；不能僅因SAM3追得好就歸因memory。
使用者之前的API模式仍未固定。

### 11. XMem：長期資訊不必等於存所有影格

§3分sensory、working與long-term memories；定期把使用中的working資訊
consolidate成compact prototypes，限制容量。§4也保留快動作／motion blur失敗。
[ECCV正文](https://www.ecva.net/papers/eccv_2022/papers_ECCV/papers/136880633.pdf)。

**啟發：**可將最近運動與跨遮擋的參考分工。Material memory若做prototype
合併，需確保不同角／層的identity沒有被平均掉；本論文的VOS成功不替這點背書。

### 12. Cutie：物體上下文修正局部匹配噪聲

§3將pixel readout與object queries／memory交互，分foreground/background
attention；保留高解析pixel features。§4.2消融object transformer與masked
attention。[全文](https://arxiv.org/html/2310.12982v2)。

**啟發：**物體上下文與局部correspondence應並用。只靠object token可能知道
「這件衣服」，卻不知道「哪個材料點」；只靠局部patch也容易接到桌面或相似角。

### 13. SAMURAI：讓歷史符合外觀、存在性與運動

§4用Kalman box motion輔助mask selection；讀memory時篩選mask affinity、
object occurrence與motion score皆達門檻的歷史。Table3分拆motion和memory。
[原論文](https://arxiv.org/html/2411.11922v1)。

**啟發：**visibility之外還可檢查motion consistency。對布料需允許各點不同
運動，不能把object box的單一Kalman prior直接當材料運動GT。

### 14. SAM2Long：歧義會影響後續memory，不只當前輸出

§3.2各path有獨立bank；由每path的mask候選展開，再保留固定數量的較佳path。
不確定時保留多樣mask，避免所有path過早收斂。§3.3另選可靠memory frames。
[v3方法](https://arxiv.org/html/2410.16268v3)。

**啟發：**多假設要保留不同history演化，不能只畫幾個候選然後沿用同一已污染
state。Causal實驗需固定當時可得的輸出，不把片尾最佳整條path回填當online結果。

### 15. DAM4SAM：保存目標與干擾物的區別

§3.2 RAM保存近期appearance，DRM保存能分辨distractors的anchor；target absent
時避免更新RAM。DRM以mask proposal分歧找候選，再要求tracking可靠才寫入。
[CVPR正文](https://openaccess.thecvf.com/content/CVPR2025/papers/Videnovic_A_Distractor-Aware_Memory_for_Visual_Object_Tracking_with_SAM2_CVPR_2025_paper.pdf)。

**啟發：**材料memory也許要保存「原角與相似角的區別」。這是轉移假設；
原論文已提internal distractors，不能宣稱物體內干擾是全新問題。
Self-contact的兩層若視覺相同，仍需要更具體的可辨識證據。

### 16. Rethinking Memory Design：已有memory policy的跨backbone survey

§3把SAM2-era trackers的規則轉到凍結SAM3，並用DAM4SAM的RAM／DRM分工
組合policies。v1明示部分結果未完成，Tables1–3有缺值；code舊連結目前轉到
SAM3-TrackBench。[預印本](https://arxiv.org/html/2512.22624v1)。

**啟發：**借用同backbone、同prompt比較規則的實驗思路。本文不把abstract的
全面改善主張視為所有hybrid已完整驗證，也不把它當我們的reproduction。

### 17. GarmentTracking：材料位置可以依附canonical coordinates

§4.1.3以前幀NOCS位置資訊建立inter-frame correspondence；§5.3.2移除該
embedding會再現正／反面symmetry ambiguity。§5.2區分correspondence與Chamfer
distance。[v2全文](https://arxiv.org/html/2303.13913v2)。

**啟發：**representation要區分材料位置與當前形狀。此方法是point-cloud garment
pose tracking，需要canonical初始化與類別先驗，與我們任意RGB query輸入不同。
不能直接移植其分數作RGB材料點恢復benchmark。

### 18. OmniMotion：跨時間共享canonical index

§4使用quasi-3D canonical volume與可逆local↔canonical mappings，canonical
index不隨時間改變。方法以整段video的test-time optimization建立correspondence。
[ICCV版本的arXiv全文](https://arxiv.org/html/2306.05422v2)。

**啟發：**當前位置與持續identity可分開表示。Cycle consistency是映射一致性；
仍可能有自洽但錯誤的材料對應，也不等於物理正確的metric 3D重建。

### 補充：QueST的semantic identity與我們的material identity不同

§2–3 query指定handle／joint等semantic entity；以persistent queries與depth-based
kinematic constraints減少漂移。它不是任意初始pixel的相同任務。正文對全時空
attention與逐幀attention有不同層次描述，causal access須再核對實作。
[原文](https://arxiv.org/html/2605.09513v1)。

可借鏡監測representation drift；不以其semantic結果證明cloth材料辨認，也不
沿用「現有tracker都沒有persistent identity」的概括，前述query-anchor方法已存在。

## 原論文的量化證據：用來判斷機制，不作跨任務排名

以下是**作者報告值，未在本專案重跑**。AJ、J&F、AUC通常以0–100表示，
DiDi Q為0–1，EPE越低越好。不同表的模型、訓練、資料與prompt不可互換。

| 文獻／來源位置 | 對照與作者報告值 | 支持的解讀與邊界 |
|---|---|---|
| [TAPTRv3 v2 Table2 rows2–3](https://arxiv.org/html/2411.18671v2) | LTA AJ47.8；加visibility weighting48.8 | 此消融設定有增益；使用簡化架構與半量資料，不能當主benchmark分數 |
| [Track-On2 v2 TableV](https://arxiv.org/html/2509.19115v2) | Full／no-memory：DAVIS AJ66.2／56.2；RoboTAP66.6／61.9 | Memory在該訓練設定有用；不是我們對已訓練bank作單幀mask的相同干預 |
| [Track-On2 v2 TableVIII rows i／vi](https://arxiv.org/html/2509.19115v2) | 固定容量FIFO／2:1短長分區、長期每4幀更新：PO Survival57.7／59.6；DAVIS AJ67.0／66.3 | 時間跨度收益有dataset trade-off；分區更新已有先例 |
| [SPOT v2 Table4](https://arxiv.org/html/2503.06471v2) | Memory長度1／3／6：CVO Extended全點EPE5.00／4.77／5.06 | 更多slot不是單調更好；不是cloth材料GT結果 |
| [SAM2 v1 Table12](https://arxiv.org/html/2408.00714v1) | 無pointers／有pointers：LVOSv2 val J&F67.0／71.6；9 zero-shot70.9／70.7 | Pointer收益依場景；不能說所有資料都提升 |
| [Cutie v2 Table6](https://arxiv.org/html/2310.12982v2) | f.g.-b.g.／no-masked-attention：MOSE val J&F67.3±0.36／63.8±1.06 | 支持結構化readout；±為訓練seed標準差，非scene-level CI |
| [SAMURAI v1 Table3](https://arxiv.org/html/2411.11922v1) | 無motion/memory／memory-only／兩者：LaSOT AUC68.32／72.67／74.23 | 篩選history具有收益；box/mask成績不量材料identity |
| [SAM2Long v3 Table6](https://arxiv.org/html/2410.16268v3) | P1／P3：SA-V val J&F76.3／80.8；LVOSv2 val83.0／85.4；FPS22／19 | 多路徑可改善但有成本；FPS來自RTX3090，不是本地H100計時 |
| [DAM4SAM CVPR Table1](https://openaccess.thecvf.com/content/CVPR2025/papers/Videnovic_A_Distractor-Aware_Memory_for_Visual_Object_Tracking_with_SAM2_CVPR_2025_paper.pdf) | DiDi Q：SAM2.1 .649；presence-only .665；每5幀 .667；distractor-only DRM2 .644；完整 .694 | 只見歧義就更新可能變差；reliability與distractor證據需共同考慮 |
| [ReTracker Table3](https://openaccess.thecvf.com/content/ICCV2025/papers/Tan_ReTracker_Exploring_Image_Matching_for_Robust_Online_Any_Point_Tracking_ICCV_2025_paper.pdf) | Ego-ReTrack AJ：full44.3；no-global31.6；no-temporal39.3 | 搜尋與歷史都有作用；不能把二者效果全歸為memory |

除明示的seed標準差外，上表沒有補造CI；沒有報不等於作者沒有做。
原始表格可用來設計配對控制，但不能把相近數字當成相同設定的獨立reproduction。

## 綜合判斷：memory問題至少有四種

這是根據文獻與本專案觀察提出的分析框架，尚非已量到的本地因果結論。

| 可能機制 | 文獻給的做法 | 我們需要的可區分證據 |
|---|---|---|
| 原query被後續錯觀測覆蓋 | initial anchor、可靠history權重／篩選 | q_init保持不變仍失追，則另查history與當前匹配；別直接稱anchor被污染 |
| 遮擋後有效參考已被淘汰 | 長期參考、不同更新速度、consolidation | 量memory age／可靠slot存活；固定容量比較，而非同時增加全部context |
| 歧義時過早鎖定錯history | multi-path memory、trajectory distribution | 同預算candidate recall與selection risk；查看正解是否存於候選 |
| 記住的是錯角／錯層但confidence高 | independent quality、verifier、distractor context、canonical表示 | 固定候選池測material identity；2D PCK與物體mask不足時使用材料GT |

本專案晚期GT＋fresh-state重啟能改善，只能支持「可用資訊／state改變可能
有價值」，不能單獨定位memory原因。先前history/support zero admission也不能
解讀為有效memory干預的負結果。細節見[memory設計紀錄](MEMORY_AND_OBJECT_TRACKING_zh_TW.md)。

**較值得追的問題：**可靠歷史如何攜帶可區分相似材料位置的證據，並在證據不足時
維持原query、延後接受對應。候選資訊可以是外觀、材料鄰接、可見面／層與
物體上下文；目前只是候選表示，尚不能宣稱新穎或保證可辨識。

**已存在的做法：**固定query、visibility gating、短／長期memory、multi-hypothesis、
learned verifier與generative flow matching。研究貢獻需要在固定輸入／候選／
預算下，證明新增材料證據降低錯誤接回，同時維持有效coverage。

## 建議閱讀順序與survey後的實驗選擇

1. **TAPTRv3 §3.1–3.2**：先理解原身分anchor與可靠history的分工。
2. **Track-On2 v2 §IV-E3–7、§IV-F**：對齊我們已跑的模型；特別讀update schedules。
3. **SPOT §3.2–3.4、§4.4**：看初始特徵如何傳遞，以及長遮擋時的明示限制。
4. **DAM4SAM §3.2、§5.1**：理解為何要記住distractor，以及不可靠更新的負結果。
5. **SAM2Long §3.2–3.3**：把多候選提升到多memory演化。
6. **MFTIQ §3.1–3.2＋Verifier §4.2–4.3**：候選存在後，如何回到原query驗證。

SAM2／SAM3與Cutie用來理解object-level上下文；GarmentTracking、OmniMotion、
GenPT則用來比較identity表示與uncertainty，避免只從memory slot管理找方法。

Survey之後再選有清楚因果問題的對照，沿用[實驗選項](NEXT_EXPERIMENT_OPTIONS_zh_TW.md)
與[暫定memory方案](MEMORY_AND_OBJECT_TRACKING_zh_TW.md)：

- **可靠history是否有潛在價值？** 同state單幀read counterfactual與GT品質oracle，
  配slot數／年齡控制；這只診斷當下readout，不能當完整tracking policy。
- **有效參考是否被近期history擠掉？** 固定總容量，比原FIFO、論文已有分區
  schedule與可靠度選擇；驗證temporal embeddings／actual attention，報成本。
- **object恢復是否幫材料點？** 相同影片、first-frame提示；先量object與material
  兩層，再檢查mask context能否提供新候選／減少接錯。沒有mask GT不報完整IoU。
- **候選有正解但接受錯？** 同候選池比較現有verifier、獨立query匹配與材料
  evidence；報wrong reattachment、confidence calibration與coverage–risk。

本文件沒有啟動上述對照。正式確認需事前凍結方案、來源為獨立單位、保留新
sources；後query GT只做診斷或明示privileged oracle，不作可部署初始化。

## 整理工具與出處

使用本專案tracking-research與scientific-critical-thinking指引區分觀察、作者結果、
程式事實及提案。依skill規則列工具來源；此來源不作tracking有效性的證據：
Kassis, T., Agarwal, V., He, Y., Patel, D., & Brueckner, A. M. (2026).
[Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents](https://doi.org/10.48550/arXiv.2609.00065)。
2026-10-13核對arXiv目前為v2，未列journal reference；引用連結指向目前版本。
