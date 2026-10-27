# World-model memory：實驗設計、設定、結果與證據解讀

更新：2026-10-27。這是一份持續更新的研究紀錄，**E0–E6 尚未全部驗收完成**。
本次進度查核時間為2026-10-27 11:06 EDT；Rigid與Rope的E4、E5主批次皆已完成，E5補充控制及E6尚未完成。
E4／E5的局部結果明列為暫定，仍須通過整體獨立audit。

本文回答四件事：每個實驗如何比較、驗證什麼假說、實際量到什麼，以及目前可以提出什麼主張。
原始執行前規劃見[PLAN](PLAN_zh_TW.md)，目前工作清單見[EXECUTION](EXECUTION.md)，
主test評分前凍結的統計規則見[STATISTICAL_PROTOCOL](STATISTICAL_PROTOCOL.md)。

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

## 2. 共通設定與公平比較原則

### 2.1 資料與時間

主物理benchmark為同一MuJoCo renderer下的rigid T與rope：每類600train、100validation、100test sources。
Scene／physical seed是獨立單位；frames、材料點、遮擋長度及模型種子是重複量測。
每個source有8個預先定義的材料點。這是固定點集合的狀態研究，尚不是任意query的通用tracker。

物理時間解析度10Hz。主forecast使用實際RGB歷史0–31，原IWS直接encode最後9幀23–31，預測32–95。
主native rollout之後不再注入真實RGB。遮擋從32開始，L=18代表32–49被遮擋；L=40代表32–71。
取消遮擋條件後仍由模型生成，不能把它描述成模型重新取得真實感測器影像。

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
證據：[E4_RIGID_INTERIM](E4_RIGID_INTERIM.json)。跨物體主假說的正式校正與獨立重算仍由完整cohort collector執行。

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

參數約1.25M，最大比值1.01283；主要linear/recurrent MAC最大比值1.04891。
MAC不包含所有nonlinearity、memory traffic與kernel latency，實測時間另外報告。
Base IWS訓練看過較長遮擋；memory module只訓練到L18，因此L40是module的duration extrapolation。

**結果狀態：**三方法工程gradient與closed-loop smoke通過；正式模型仍在訓練／validation／test。
正式工作正平行執行；18個memory模型尚未全部完成validation／test與獨立驗收，尚無完整方法勝負結論。
Rope seed0的FF／GRU／slots三個test shards已完成，每個900cases；其他training seeds與Rigid仍在執行，不能把單一seed當成完整方法結論。

**能支持H3的條件：**GRU／slots須勝過相同額外標籤與容量的FF，並檢查position、visibility及生成影像。
只優於原IWS可能來自額外supervision或history access。只學會保留最後位置，也不能被寫成已學會複雜物理推理。
若只有state head改善，主張限於狀態估計；不能直接說decoded世界或下游操作已更正確。

**H2的限制：**使用每個source相對L0的penalty，分開static/moving/contact，另在共同motion／visibility／contact strata比較。
Rigid平面限制、不同幾何與接觸路徑仍存在，不能把物體類別平均差直接稱為deformability的因果效應。

## 10. 原始想法的延伸實驗

這些正式工作排在主cohort獨立驗收後。先前因50-job上限取消的jobs沒有執行結果。
已提交等待主驗收的CPU dispatcher，按配額逐筆提交並保存Slurm IDs；只有主驗收通過才會啟動延伸。

| 延伸 | 設計與設定 | 驗證內容與目前證據 |
|---|---|---|
| 遮擋比例 | 每類20預先選定test sources；clean/occlusion模型seed0；workspace fractions25/50/75/100%，L5/10/20/40；先預測再注入觀測 | 分開比例與長度效應。名義workspace比例不等於真實物體遮擋率，必須另報GT object-pixel coverage；正式結果尚無 |
| WM→tracker | 每類20sources；CoTracker3 online-window與BootsTAPIR offline；相同frame31初始2D queries，比較actual RGB、P0mask、native WM與FF/GRU/slots生成影片 | 測生成錯誤如何傳到2D追蹤；實際RGB control有真實future access，WM arms只有生成future，不能混為相同資訊；正式結果尚無 |
| Released task/camera sensitivity | Rope cam1、Single Grasp cam0、Bimanual Sweep cam0；5sources×3sampling seeds×4conditions/model | 比較native H1/H9與clean/masked observation injection；下載完成、正式測量尚無。Rope兩camera共用source身分，不能倍增n |
| Cloth/self-occlusion | 同renderer的不可伸長三角sheet；128train/40val/40test；固定8個interior vertices；獨立AE、native models與matched memories | 第二版backend3pilot通過，fold cases開發點集合約17–18%時間self-occluded；正式資料尚未生成。零bending模型不代表已校準真實布料 |

Cloth第一版在fold時出現solver instability，已保存失敗。第二版改為constraint-based sheet並通過pilot。
Interior query集合在開發pilot後、正式test生成前全域固定；不按每個test未來可見性挑點。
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
5. 產生GT/prediction overlays與有明確挑片規則的failure videos。
6. 分批執行ratio、tracker、transfer與cloth延伸；所有失敗與負結果保留。
7. 全可見dynamics與readout未達標時，結論標為一般預測／表示問題或識別不足，不強行寫成memory-capacity failure。

**完成標準是實驗與證據完整，而不是H1/H2/H3必須得到正面結果。**
