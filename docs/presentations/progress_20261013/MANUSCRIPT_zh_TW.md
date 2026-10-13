# Deformable Object Tracking — 逐頁中文報告文稿

英文投影片／中文文稿；2026-10-13。主線19頁，建議約20分鐘，另有12頁備用，不計入主線。每節編號與PPTX及HTML一致。

本版補上tracker與公開dataset的高層次介紹。第3、7、10–13頁先給整合背景的「20分鐘口述版」；其後的背景補充與原有實驗解讀為備查，不需全部逐字念。

最新量化補充：第7與26頁是八模型六片PCK4；第11–13頁備註及第27–29頁是三個benchmark完整metric／CI／n；第30頁是材料四條件，第31頁是配對差值。數字來自sealed完成報表，非新增推論。

所有六片人工觀察為質性 review；計算、oracle與提案另行標示。fresh cue96 在製作期間完成，因此以已完成結果呈現。

影片示範以完整來源分數挑選 best case，不代表平均或困難事件；PPTX內嵌影片，PDF僅靜態版面預覽。

## Slide 01 — Research Progress: Diagnosing Material-Point Tracking Failures

類別：主線；建議時間：53秒。

這幾週我們把研究從文獻整理推進到實際問題診斷。第一，我們逐一細看自己標註的六部影片，將原地停留、錯判不可見，以及追到別的點分開，再補上密集的恢復與後續移動標註。第二，我們擴展到三個有真值的資料來源，總共七十二個來源，其中五十七個預留來源，並比較六個 tracker 系統與一個四教師 verifier。剛完成的材質線索控制還另外使用十二個新 asset、九十六次推論。第三，我們把這些證據連到身分保存、多假設位置表示，以及找回後的驗證。今天的問題不是泛泛地讓布料追蹤更準，而是形變與暫時失去可見性之後，能否找回原來的材料點。報告會依序交代人工觀察、實驗如何改變我們的判斷、還要驗證的假設，最後才談方法提案。

投影片重點：Focus: recover the original material point after deformation and temporary loss.

證據：`reference/RESEARCH_RESULTS_zh_TW.md`。

## Slide 02 — Our Starting Point: Six Videos, 23 Material-Point Queries

類別：主線；建議時間：48秒。

研究的起點是這六部影片，前三部是黃色方塊、格紋籃子，以及魔術方塊；後三部是紙巾放平、黑色衣服摺疊，以及抹布擦桌。總共二十三個人工 query。擦桌的 query 是原始 frame 一百零二，其餘從零開始。這些影片的重要性是讓我們找到問題，而不是提供一個足以泛化的排行榜。它們是單人標註、主要是稀疏二維真值，三個 rigid 和三個 deformable 也不是配對場景。所以我們會保留您人眼逐點觀察的細節，同時清楚區分它們與後面的計算指標。尤其初始落點、翻面後是不是同一表面，以及看不清楚的身分，不能靠模型輸出倒推真值。

投影片重點：Three rigid controls + three deformable cases; all six are development case studies.

證據：`reference/SIX_VIDEO_INSIGHTS_zh_TW.md`。

## Slide 03 — Human Review: Failures Also Occur on Rigid Objects

類別：主線；建議時間：73秒。

### 20分鐘口述版

先用高層次方式介紹原本比較的四個 tracker。VGGT＋TAPIP3D 先估計場景幾何，再到三維特徵空間追點；CoTracker3 把多個點一起放進時間窗口追蹤；BootsTAPIR 先逐幀找候選，再用時間資訊修正，並透過真實影片的自監督訓練補強；AllTracker 則直接估計 query frame 到其他影格的密集對應。它們用的線索不同，所以共同失敗值得查，成功與失敗的差異也能幫我們定位問題。

回到人工觀察，黃色方塊靜止時穩定，一舉起來就有點留在桌面；CoTracker3 是兩点、BootsTAPIR 是三點。格紋籃子有一個全程可見的角跨模型原地停留，但另一角追得好，初始化值得查而不能直接認定標錯。魔術方塊的 CoTracker3 和 BootsTAPIR 明顯較好，讓我們懷疑外觀對比有影響。不過 rigid 也會失敗，因此原地停留不能只歸因於形變；顏色效果仍需 matched control。

### 背景補充（備查，不必逐字念）

**VGGT＋TAPIP3D continuous：幾何估計 → 三維特徵 → 軌跡。** VGGT 從影像估計相機、深度等幾何；TAPIP3D 把影像特徵依幾何提升到共享三維座標中，讓追蹤能利用幾何鄰近關係，減少相機運動對匹配的影響。這不是材料身分保證，幾何估錯、遮擋或相似外觀仍可能造成錯誤。本專案六片使用的是 VGGT 幾何接 TAPIP3D 的 continuous 設定；我們量二維投影，沒有因此驗證其三維正確性，也不把估計深度當感測器 GT。[VGGT 官方實作](https://github.com/facebookresearch/vggt)、[TAPIP3D 官方介紹](https://tapip3d.github.io/)。

**CoTracker3 online：多點共同追蹤。** 它利用影像特徵與相關性，以 transformer 共同更新多個點的軌跡和可見性，讓其他點的運動提供上下文；訓練也利用教師在真實影片上產生的 pseudo-labels。本專案使用 online/window 版本，窗口內的時空推理與更新不應描述成「每幀只有一個獨立回歸器」，也不能直接等同 Track-On2 那種逐幀、無未來影格的 causal 模式。[CoTracker 官方實作](https://github.com/facebookresearch/co-tracker)、[CoTracker3 原作者介紹](https://cotracker3.github.io/)。

**BootsTAPIR：TAPIR 的搜尋與修正，加上真實資料訓練。** TAPIR 先用 query 特徵在各影格找匹配，再用局部相關性和時間資訊修正軌跡與特徵。BootsTAP 的主要增強是 student–teacher 自監督：讓真實影片及其變換下的預測維持一致。本專案這個版本是 full-sequence offline。它能在別的模型失敗時追到紙巾下角，但仍可能把另一個相似位置當原點。[TAPIR 原作者介紹](https://deepmind-tapir.github.io/)、[BootsTAP 原作者介紹](https://bootstap.github.io/)。

**AllTracker：從固定 anchor 找密集長距離對應。** 它估計 query frame 到許多後續影格的 dense correspondence field，而非只估相鄰两幀 optical flow。任意 query 可以從密集場取出相應軌跡。本專案使用官方 sliding 推論與固定 anchor；密集輸出不等於材料 topology，sliding-window extraction 也不能直接標成嚴格逐幀 causal。[AllTracker 原作者介紹](https://alltracker.github.io/)、[官方程式](https://github.com/aharley/alltracker)。

### 原有實驗解讀（備查）

先看 rigid 對照。黃色方塊在靜止時各模型都穩定，手臂下降時也似乎能判斷遮擋，但是一舉起來就開始失敗。您看到 CoTracker3 有兩點留在桌面、BootsTAPIR 有三點；VGGT 的可見點會被判不可見，還有點滑向方塊中間。格紋籃子更有診斷價值：同一片中有一角追得好，另一個全程可見的角卻一移動就停在原位，多個模型都類似，因此初始化或邊界混合像素值得查，但不能直接認定標錯。魔術方塊則是反例，CoTracker3 和 BootsTAPIR 看起來相當好，VGGT 還有可見點被判 hidden。彩色物體與白背景的對比可能有幫助，但這三片動作、大小和背景都不同，不能直接歸因顏色。這一頁最重要的是：原地停留並不是只有形變才會發生。

投影片重點：Observation: motion onset and low-contrast matching matter; deformation alone cannot explain failure.

證據：`reference/SIX_VIDEO_INSIGHTS_zh_TW.md`。

## Slide 04 — Human Review: Deformation Reveals Identity-Specific Failures

類別：主線；建議時間：88秒。

這是您人工細看最關鍵的三組觀察。紙巾下方兩角，BootsTAPIR 可以跟到，但 VGGT 和 CoTracker3 留在桌面，因此不能把共同失敗直接當成標註錯誤。上方角離開畫面再回來，多個模型還是一直 hidden；VGGT 後來甚至接到手臂上，AllTracker 有短暫找回後又丟掉的情況。黑衣摺疊則讓我們看到層次和身分問題：原面翻到下面時，判 hidden 可能合理；但回到原位置，或把原腋下點接到另一個腰部折點，就不是成功恢復。擦桌最極端，VGGT 原地不動，CoTracker3 和 BootsTAPIR 偶爾在桌面舊位置重新顯示，AllTracker 一度對到包邊，但不是原角。這些案例把問題從追蹤平滑度推進到材料身分：預測在布上、看起來合理，仍然可能接錯。每片四模型的完整原始觀察也保留在後面的備用頁和文稿。

投影片重點：A point on the cloth—or a visible point—is not necessarily the original material point.

證據：`reference/SIX_VIDEO_INSIGHTS_zh_TW.md`。

## Slide 05 — The Small Problem Inside Deformable Object Tracking

類別：主線；建議時間：58秒。

我們現在把大問題縮成三個可分開驗證的部分。第一是 identity persistence：位置暫時不確定時，還要知道原本要找哪一個材料點，不要拿遮擋或錯誤匹配去改壞 query 身分。第二是 location recovery：點再出現之後，要能搜尋候選，必要時保留多個位置，而不是沿著最後一個座標硬接。第三是 verified reattachment：重新找到候選，不代表已經找回原點，要分辨另一個角、另一層、手臂或背景。現有真值能做的事情也不同：稀疏 RGB 標註可以指出一些明確錯點，卻無法認證所有不可見時刻的材料身分；合成 material vertex 可以保留材料索引，但我們的雙面薄殼定義也不等於正反面表面身分。我們會把這些邊界寫進評估，而不是只用二維距離宣稱物理身分已解決。

投影片重點：Location may be uncertain; material identity should persist, and reattachment must be verified.

證據：`reference/PROBLEM_STATEMENT_zh_TW.md`。

## Slide 06 — Denser Labels: Judge Recovery After the Cloth Moves Again

類別：主線；建議時間：63秒。

您提醒我們要把後續移動考慮進去，這直接改變了實驗設計。原本重新標幾幀的短區間可能幾乎不動，固定座標也能拿很高分，所以我們延長觀察並補密集標註。擦桌的兩個已確認區間，前段有三十七個可見位置樣本，後段有二十五個，八個 baseline 的 PCK4 都是零。這個結果比 overlay 上看不到點更有資訊：我們把 hidden 的座標也拿來評估，不讓 visibility 頭替錯誤位置遮掩。後段部分模型甚至把點判 visible，但仍在錯位置，因此單純調低可見性的閾值不足以恢復追蹤。這裡是人眼確認過的密集區間；其他不可判身分的時刻仍然保持 unknown，不插值真值，也不從稀疏標註推精確恢復延遲。

投影片重點：Visibility recovery alone does not repair the correspondence.

證據：`docs/experiments/2026-10-12-identity-pilot/LATE_REQUERY_RESULTS_zh_TW.md`。

## Slide 07 — Eight Trackers: Gains on Paper, Persistent Wiping Failure

類別：主線；建議時間：63秒。

### 20分鐘口述版

這輪新增的模型各自補強不同部分。TAPNext++ 是逐幀的 recurrent tracker，重點是在長序列與重新出現情境訓練。Track-On2 是逐幀 online：讀取 DINO 特徵與歷史 memory，先選候選 patch，再重新排序並細化座標；DINOv2、DINOv3 是它的視覺 backbone 版本。Track-On-R 則用 verifier 選出的真實影片 pseudo-labels 再訓練 Track-On2，部署時是單一 tracker。

這裡比較完整已發布系統，並非只換 encoder。Track-On-R 在紙巾的稀疏 PCK4 到65.82%，魔術方塊也很好，但四個新模型在擦桌都是2.04%，密集窗口更是零。更強的訓練或特徵改善部分案例，沒有自動解決我們的恢復問題。

### 背景補充（備查，不必逐字念）

**TAPNext++：逐幀 recurrent 模型，加強 re-detection 的訓練。** 它循序處理 video/query tokens，以保留的 recurrent state 預測位置與可見性，不需要未來影格。改進主要是1024幀序列訓練、模擬出界重入的 periodic roll，以及在有可信真值時監督遮擋位置。這些是原作者已完成的訓練設計，我們只是跑發布 checkpoint，沒有重訓。它處理一般 re-detection，不等於已認證摺疊後原材料點。[TAPNext++ 原論文](https://arxiv.org/html/2604.10582v1)。

**Track-On2：memory → patch classification → re-ranking → sub-patch refinement。** DINO backbone 為影像 patch 產生特徵；query decoder 結合當前影像和歷史資訊，先分類可能的 patch，讓候選重新排序，再回歸 patch 內的精確偏移。它是無未來影格的逐幀 causal tracker。DINO 提供視覺描述，不會單獨產生完整軌跡；我們的兩版本還有訓練 checkpoint 差異，因此不是 encoder-only 對照。[Track-On2 原論文](https://arxiv.org/html/2509.19115v1)、[官方模型實作](https://github.com/gorkaydemir/track_on)。

**Track-On-R：先提高 pseudo-label 品質，再訓練單模型。** 原作者讓多個 tracker 提出候選，用 learned verifier 判斷可靠度，以較乾淨的真實影片軌跡 fine-tune Track-On2。得到的 Track-On-R 本身是 online 單模型，部署時不用每幀同時跑所有教師。本專案用發布模型，沒有在這些 benchmark 上重新訓練。[Track-On-R 原論文](https://arxiv.org/html/2603.12217v1)。

**Custom4 verifier：推論時直接選已有候選。** 它不是 Track-On-R student，也不是本專案新訓練的方法。我們把 AllTracker、CoTracker3 online、TAPNext++、DINOv2 Track-On2 四條候選交給發布 verifier，根據 query／候選外觀和時間上下文排序。這個設定讀取整段時間資訊，是 offline；成本須包含四個教師。若四個位置全錯，它不能僅靠選擇產生正確位置。[Verifier 原論文](https://arxiv.org/html/2603.12217v1)、[本專案 verifier 設定](../../experiments/2026-10-13-public-gt/VERIFIER_RESULTS.md)。

### 原有實驗解讀（備查）

接著我們換更強的現成模型，看原問題是否只是 baseline 太弱。這張表只放四個代表案例，完整六片數字在備用表。所有數字都是同一份原始稀疏真值的 PCK4，不能和前頁密集區間的分母混用。Track-On-R 在紙巾明顯比較好，魔術方塊也很好；但四個新系統在擦桌都只有百分之二點零四，密集窗口更都是零。DINOv3 的 Track-On2 在紙巾甚至比較差，這說明預訓練特徵更強並不保證找回材料點。我們比較的是完整已訓練系統，Track-On-R 與 Track-On2 還有訓練方法差異，因此不能把所有效果說成 encoder 因果。這六片也都已用於診斷，沒有獨立測試排名的意義。

量化補充：原四模型與新四模型現在同表。紙巾BootsTAPIR 55.70%，Track-On-R 65.82%；擦桌最好的原baseline也僅2/49=4.08%。這是同片可見樣本micro，不能作跨場景顯著性推論。

投影片重點：A stronger feature backbone is not a universal recovery mechanism.

證據：`reference/RESEARCH_RESULTS_zh_TW.md`。

## Slide 08 — Oracle Re-query: The Late Point Is Trackable Once Located

類別：主線；建議時間：88秒。

這個 oracle 是我們目前最有用的診斷之一，但需要很小心解讀。在 frame 二百八十二，用人工確認的同一材料點位置重新 query，並從 fresh state 開始，AllTracker 與 CoTracker3 在後面的二百八十三到三百零六，共二十四個可見樣本，都正確且 visible。原始 query 的持续追蹤是零，固定在重啟位置也是零；這段真值移動約二百八十五個工作解析度像素，所以不是只在幾乎靜止的短片段得到成功。關鍵限制是：我們同時改了 anchor 位置、當下 appearance 和模型 state，還用了未來的 GT，因此它不是可部署的自動方法，更不是純 memory 因果證據。模型推論雖然繼續到片尾三百九十二，但我們不能宣稱三百零六之後仍追得準，因為沒有已確認真值。這個結果支持的是在這個局部時刻，定位正確之後可以持續追；接下來要拆開哪一個因素讓原始路徑恢復不了。

投影片重點：A privileged diagnostic, not automatic recovery and not a pure memory ablation.

證據：`docs/experiments/2026-10-12-identity-pilot/LATE_REQUERY_RESULTS_zh_TW.md`。

## Slide 09 — Hypotheses So Far: What Has Been Tested?

類別：主線；建議時間：58秒。

到這裡我們可以把假設整理成可反駁的問題。首先是不是初始化或時間映射錯誤？公開真值的初始 query 與 source frame audit 沒找到粗大的座標或時間偏差；但這不等於所有原六片人工落點和 feature 初始化都已被認證。第二是不是 visibility 閾值而已？把 hidden 座標也評分後仍然很差，說明至少有定位問題。第三是不是翻面後任何模型都不可能追？局部 GT 重新 query 後能追到後續移動，因此這個說法太強。第四是更新次數是否不夠？剛完成的重複同一張影格控制沒有明確平均改善，後面會給配對結果。這些控制讓我們知道下一輪應該拆開 candidate 生成與 candidate 接受，而不是一次把 encoder、memory、visibility 和 reset 全換掉，再給一個總分。

投影片重點：Separate initialization, visibility, candidate generation, and candidate acceptance.

證據：`reference/RESEARCH_RESULTS_zh_TW.md`。

## Slide 10 — Scale with Public GT, While Keeping the Task Honest

類別：主線；建議時間：48秒。

### 20分鐘口述版

接下來用三個互補的公開來源擴展證據。DOT 是真實低紋理形變，用正常光下看不到的螢光標記建立材料對應；RoboTAP 是真實機械手操作影片，提供人工輔助二維點軌跡與遮擋；VR-Folding 是人透過 VR 操作模擬衣物，保留 mesh 和 canonical 材料座標。它們分別補真實低紋理、真實操作、可控材料對應。

我們這次總共72個來源，15個 development、57個 held out。DOT 用30個 motions，RoboTAP 用32個 trial groups，VR 的主 benchmark 用10個 trousers assets。這不是三個官方完整 leaderboard。每個來源固定 query 和 GT，先分開量位置、visibility 與大位移，再按來源平均，不把相鄰影格當獨立樣本。接下來每個資料集會用一部明確標示的 best-case overlay 說明行為。

### 背景補充（備查，不必逐字念）

| 資料 | 原始資料的收集方式 | 原始公開 GT | 我們這輪實際用法 |
|---|---|---|---|
| DOT | 真實物體；多視角、正常光與 UV 分時成像 | UV marker／重建得到的2D、3D對應與mesh | C01–30、normal-light camera1、固定mesh vertex投影；10dev／20heldout |
| RoboTAP | 真實 robot manipulation 影片 | 人工輔助2D軌跡、occlusion標籤 | split0、32個trial groups、每組單camera；3dev／29heldout；frame0可見前8點 |
| VR-Folding | 人類以VR手操作Unity裡的衣物 | 模擬mesh、NOCS、手姿態、抓取vertex及點雲 | 用cloth mesh新渲染固定相機影片；2dev／8heldout；material-ray-v2可見性 |

資料集名称本身不能代表我們覆蓋了所有 modality 或官方 query 協定。DOT 的 GT 有重建誤差，RoboTAP 不是 cloth-only，VR 的主結果也不是原始 RGB benchmark。新的12個紋理控制 assets 與這10個VR benchmark assets分開，不重複增加原 benchmark 的n。

原始資料背景：[DOT 作者介紹](https://fluorescentdot.github.io/)、[RoboTAP 官方發布說明](https://github.com/google-deepmind/tapnet/blob/main/README.md)、[VR-Folding 作者資料卡](https://huggingface.co/datasets/robotflow/vr-folding)。本地子集與GT取法：[固定協定](../../experiments/2026-10-13-public-gt/PROTOCOL.md)、[實際資料adapter](../../../scripts/public_gt_data.py)。

### 原有實驗解讀（備查）

為了知道六片的現象能否擴大，我們跑了三種公開來源，共七十二個 source，其中十五個 development、五十七個 held out。DOT 的重建 mesh 讓我們追固定 vertex，但 visibility 是幾何代理，也未認證 garment 的獨立性。RoboTAP 有 released 二維位置與遮擋標籤，但 query 混有物件與 fixture，不能稱純布料 benchmark。VR 則用材料 vertex 和 continuous ray 的可見性重建，排除不明的接觸情況；這是雙面薄殼材料索引，不是任意正反面表面身分，也没有機械手。所有系統在同來源使用相同 query 和真值，分數先以來源平均，bootstrap 以來源作單位，不能把幾千個相鄰影格當幾千次獨立實驗。接下來影片是按真值分數挑的 best case，適合看行為，但不能當代表性平均表現。

投影片重點：72 sources; 57 held out. These are custom subsets, not full official leaderboards.

證據：`docs/presentations/progress_20261013/ASSETS_AND_EVIDENCE.md`。

## Slide 11 — DOT: Near-Perfect Scores Can Hide an Easy Regime

類別：主線；建議時間：48秒。

### 20分鐘口述版

DOT 的特色是讓材料表面在正常光下保持低紋理，但在 UV 光下能看到螢光標記，再利用多視角建立對應。因此模型只看正常光 RGB，標記用於建立 reference，不是偷偷把辨識答案給 tracker。我們用30個 cloth motions，其中20個 held out；GT 是固定重建 mesh vertex 的二維投影，可見性是幾何代理。

這部示範是 AllTracker／C23，dataset macro 與示範 PCK4 都是100%。但 stationary control 已有98.83%，大位移來源只有一個。所以它能驗證這批輸入的追蹤穩定性，對困難恢復的辨識力有限，不能靠滿分宣稱材料身分問題已解決。

### 背景補充（備查，不必逐字念）

DOT 來自 *Textureless Deformable Object Tracking with Invisible Markers*。作者設計分時多視角成像，正常光記錄原外觀，UV 光顯示標記，利用後者建立低紋理物體的材料對應與三維重建；公開設計涵蓋繩、紙、布和手。本次只取cloth C系列，tracker不讀UV影格。[原作者介紹](https://fluorescentdot.github.io/)、[實際公開資料頁](https://dataverse.orc.gmu.edu/dataset.xhtml?persistentId=doi:10.13021/orc2020/XXLVXM)。

我們保留固定vertex ID，依camera calibration投影；没有直接使用存在場景尺度差異的原始TXT作這輪GT，也沒有靜默縮放修正它。重建reference不等於無誤差真值。幾何self-visibility無法認證外部遮擋；ambiguous depth band不評分；目前也未證明30個motions是30件不同布料。這輪支持motion層級的比較，不支持獨立garment泛化或完整3D身分結論。[本專案協定](../../experiments/2026-10-13-public-gt/PROTOCOL.md)。

### 原有實驗解讀（備查）

DOT 這裡示範的是 AllTracker 的 C23，在已跑的 held-out 来源上它的 macro PCK4 是百分之百，這部 best-case 也是四千二百九十六個樣本全部正確。但我們不把這當作難問題已解決，因為把點完全固定在初始位置的對照就有百分之九十八點八三。而符合大位移條件的來源只有一個，無法估計可信的 moving uncertainty。這就是為什麼平均追蹤分數可能很漂亮，卻不足以回答遮擋或形變之後是否追回同一點。影片播放十五 FPS 只是 review 速度，不是來源時間介入；我們的評分沿用原 source frame IDs。

### 最新完整量化表（備查）

| Model | PCK4 [95% CI] | Correct+visible4 [95% CI] | Moving [95% CI] | AJ_RD [95% CI] |
| --- | --- | --- | --- | --- |
| AllTracker | 100.00 [100.00, 100.00]；n=20 | 100.00 [100.00, 100.00]；n=20 | 100.00; CI N/A；n=1 | N/A |
| CoTracker3 online | 100.00 [100.00, 100.00]；n=20 | 99.99 [99.98, 100.00]；n=20 | 100.00; CI N/A；n=1 | N/A |
| TAPNext++ | 99.98 [99.96, 100.00]；n=20 | 99.97 [99.95, 99.99]；n=20 | 100.00; CI N/A；n=1 | N/A |
| Track-On2 DINOv2 | 99.69 [99.61, 99.76]；n=20 | 99.52 [99.37, 99.64]；n=20 | 100.00; CI N/A；n=1 | N/A |
| Track-On2 DINOv3 | 99.82 [99.77, 99.87]；n=20 | 99.76 [99.70, 99.82]；n=20 | 100.00; CI N/A；n=1 | N/A |
| Track-On-R | 99.96 [99.93, 99.98]；n=20 | 99.88 [99.85, 99.92]；n=20 | 100.00; CI N/A；n=1 | N/A |
| Verifier custom4 | 100.00 [100.00, 100.00]；n=20 | 100.00 [99.99, 100.00]；n=20 | 100.00; CI N/A；n=1 | N/A |

所有CI為source bootstrap的描述區間；PCK與correct+visible使用同一位置分母，moving與AJ_RD的source數另列。

投影片重點：Best-case demo; DOT here has little diagnostic power for difficult motion or re-detection.

證據：`docs/presentations/progress_20261013/overlay_manifest.json`。

## Slide 12 — RoboTAP: Good Candidates Exist, but Selection Still Matters

類別：主線；建議時間：58秒。

### 20分鐘口述版

RoboTAP 的公開 benchmark 有265部真實機械手操作影片，沿用 TAP-Vid 的二維點軌跡和遮擋標註。它讓我們檢查手臂遮擋和真實操作泛化，但不是專用布料資料集。我們只跑split0的32個trial groups，其中29個 held out；每組取單camera與frame0可見的前8個點，這是自訂子集。

示範是 rgb2 的 Custom4 verifier。它先讓四個 tracker 產生候選，再用 query／候選外觀和整段時間資訊選較可信的位置，所以是offline ensemble，和 Track-On-R 單模型不同。這部示範1979個位置全部正確，dataset PCK4是95.16%、moving是88.84%。相對AllTracker的配對區間仍跨零，不能由一部漂亮影片宣稱全面勝出；混合的object／fixture點也不能直接當真實布料結果。

### 背景補充（備查，不必逐字念）

RoboTAP 同時是機器人 imitation 方法與其公開資料集的名稱。原研究用 point tracks 表達示範中與動作相關的物體運動；公開benchmark則包含265部真實操作影片及人工標註，供tracker評估。本專案使用資料集，沒有重現RoboTAP robot policy。這是2D reference，沒有自動提供任意query的材料UV或獨立3D真值。[原作者專案](https://robotap.github.io/)、[官方資料發布說明](https://github.com/google-deepmind/tapnet/blob/main/README.md)。

為避免多camera膨脹樣本數，我們保守地以trial group為單位。不是官方完整first-visible評測；query也未盲審分類成cloth／object／fixture。過去已看過的pilot來源不當新的held-out。這些限制是下一輪真實cloth驗證需要補上的資料角色與材料身分審查。[本專案協定](../../experiments/2026-10-13-public-gt/PROTOCOL.md)。

原作者verifier擷取query與候選附近的局部特徵，以Candidate Transformer結合候選與時間關係，輸出每幀可靠度。我們的四教師pool不含新增DINOv3 Track-On2／Track-On-R；位置採最高rank，visibility另用教師多數決。全序列時間attention沒有causal mask，所以不能標成online，也不保證選中的是原材料點。[Verifier 原論文](https://arxiv.org/html/2603.12217v1)、[本專案推論adapter](../../../scripts/run_public_gt_verifier.py)。

### 原有實驗解讀（備查）

RoboTAP 的示範是 rgb2 的 Custom4 verifier，這部位置分數是一千九百七十九個全部正確，但資料集 macro 是百分之九十五點一六，moving 子集是八十八點八四。一定要標示這是 offline verifier，使用完整序列和四個已快取教師輸出，不能和單一 causal tracker 談相同部署成本。四個教師是 AllTracker、CoTracker3 online、TAPNext++ 和 DINOv2 Track-On2，没有新增的 DINOv3 或 Track-On-R。它相對 AllTracker 的來源配對提升約一點一二個百分點，信賴區間跨零，所以不宣稱整體可靠勝出。不過 moving 候選聯集相當高，這個環境的候選常已存在，選擇與可見性仍有可研究空間。也別把混合 robot 物件與 fixture 的成果直接當真實布料結論。

### 最新完整量化表（備查）

| Model | PCK4 [95% CI] | Correct+visible4 [95% CI] | Moving [95% CI] | AJ_RD [95% CI] |
| --- | --- | --- | --- | --- |
| AllTracker | 94.04 [89.97, 97.40]；n=29 | 92.98 [88.06, 97.05]；n=29 | 86.22 [80.47, 91.32]；n=20 | 59.89 [49.97, 68.90]；n=23 |
| CoTracker3 online | 92.93 [88.47, 96.66]；n=29 | 91.25 [85.71, 95.94]；n=29 | 81.64 [73.56, 89.17]；n=20 | 52.33 [41.13, 62.30]；n=23 |
| TAPNext++ | 86.86 [79.13, 93.11]；n=29 | 86.14 [78.49, 92.58]；n=29 | 55.76 [42.14, 68.86]；n=20 | 41.93 [32.42, 51.83]；n=23 |
| Track-On2 DINOv2 | 88.23 [82.94, 92.74]；n=29 | 86.25 [79.65, 91.79]；n=29 | 75.57 [66.65, 84.46]；n=20 | 40.84 [30.64, 51.95]；n=23 |
| Track-On2 DINOv3 | 87.31 [82.15, 91.68]；n=29 | 85.54 [79.49, 90.61]；n=29 | 65.60 [53.45, 76.40]；n=20 | 32.95 [22.72, 43.39]；n=23 |
| Track-On-R | 92.67 [88.66, 95.99]；n=29 | 91.93 [87.55, 95.47]；n=29 | 78.15 [67.74, 87.73]；n=20 | 48.03 [38.18, 57.52]；n=23 |
| Verifier custom4 | 95.16 [92.05, 97.80]；n=29 | 92.47 [87.46, 96.80]；n=29 | 88.84 [83.20, 93.94]；n=20 | 55.19 [44.45, 64.71]；n=23 |

所有CI為source bootstrap的描述區間；PCK與correct+visible使用同一位置分母，moving與AJ_RD的source數另列。

投影片重點：Best-case demo; paired verifier − AllTracker: +1.12 pp, 95% CI [−0.09, 2.72].

證據：`docs/experiments/2026-10-13-public-gt/VERIFIER_RESULTS.md`。

## Slide 13 — VR Folding: Overall Accuracy Hides Large-Motion Failure

類別：主線；建議時間：63秒。

### 20分鐘口述版

VR-Folding 來自 GarmentTracking：人戴VR裝置，在Unity裡展平和摺疊模擬衣物。它保留完整cloth mesh、材料NOCS座標，以及手與抓取資訊，所以適合材料對應和可控實驗。原始模擬包含人手，但我們這輪取cloth mesh重新做固定相機、無手、uniform顏色的影片，用material-ray-v2建立二維位置和可見性；因此不是原始RGB benchmark。

主benchmark有10個trousers assets，其中8個 held out。Custom4 verifier的overall PCK4是69.18%，moving卻只有3.72%。最佳overall示範是144／193，它的moving仍是0／45。這顯示好看的平均分數可以掩蓋大位移失敗；即使材料vertex可固定，也不能把雙面薄殼真值當成已認證正反面表面身分。

### 背景補充（備查，不必逐字念）

原始VR-Folding不是純自動隨機動作，而是讓人類透過VR手操作模擬衣物，結合人類動作與可取得完整mesh GT的優點。原論文報告5,871段展平和3,896段摺疊序列；這是序列數，不等於獨立garment數。公開zarr包括cloth vertices／faces、canonical NOCS、手姿態、grip vertex IDs及彩色點雲。[GarmentTracking 原論文](https://openaccess.thecvf.com/content/CVPR2023/papers/Xue_GarmentTracking_Category-Level_Garment_Pose_Tracking_CVPR_2023_paper.pdf)、[作者資料卡](https://huggingface.co/datasets/robotflow/vr-folding)。

NOCS可理解為材料在canonical衣物形狀中的歸一化座標：當下位置變了，仍可透過固定材料索引建立對應。但我們取得的mesh exports不能直接當成已知原始RGB相機，因此新建cloth-only固定相機渲染。GT由固定vertex投影與continuous ray／triangle可見性建立，非incident的歧義接觸保留unknown；這是雙面薄殼材料位置reference，不認證surface-side identity。模型只讀RGB及初始query，後续mesh／GT僅用於評分。[實際渲染與reference](../../../scripts/prepare_vr_ray_v2.py)。

主表用10個trousers assets；後來的紋理×重複更新控制另取12個新assets：6件T-shirt、6件trousers。它們的geometry、motion、camera、GT和query匹配，只改人工材料紋理或相同影格的更新次數。原始VR系統有手部資料，不代表我們這輪影片也含手。[已完成控制協定](../../experiments/2026-10-13-material-cues/PROTOCOL.md)。

### 原有實驗解讀（備查）

VR 這頁最值得注意的是整體與 moving 分數的反差。Custom4 verifier 的整體 macro PCK4 是六十九點一八，但大位移只有三點七二。按最高 PCK4 挑出的這部 Trousers 最佳示範，整體一百四十四除以一百九十三，但它的大位移樣本是零除以四十五。這不是挑一個最差的片段來證明失敗，而是連最佳整體示範也不能反映大位移能力。原四個候選的 moving 聯集也不高，所以在這個 uniform cloth、無手、固定相機的合成條件下，不能只靠 verifier 或 visibility 調整期待全面恢復。另一方面，我們使用的是雙面薄殼材料位置真值，不能把它說成解決真實 self-contact 後的表面層身分。這些結果先定位搜尋與外觀線索的限制，再用真實資料驗證外部有效性。

### 最新完整量化表（備查）

| Model | PCK4 [95% CI] | Correct+visible4 [95% CI] | Moving [95% CI] | AJ_RD [95% CI] |
| --- | --- | --- | --- | --- |
| AllTracker | 64.28 [59.44, 68.44]；n=8 | 56.29 [51.72, 60.57]；n=8 | 1.71 [0.66, 2.99]；n=8 | 2.81 [0.63, 5.81]；n=8 |
| CoTracker3 online | 65.51 [60.02, 70.53]；n=8 | 63.78 [57.71, 69.38]；n=8 | 0.49 [0.00, 1.16]；n=8 | 11.66 [4.62, 19.11]；n=8 |
| TAPNext++ | 65.52 [60.84, 69.71]；n=8 | 55.19 [51.33, 58.98]；n=8 | 4.47 [1.52, 7.32]；n=8 | 4.75 [0.45, 12.27]；n=8 |
| Track-On2 DINOv2 | 64.21 [61.47, 66.89]；n=8 | 51.85 [46.43, 57.20]；n=8 | 5.31 [1.43, 10.63]；n=8 | 4.13 [0.74, 9.66]；n=8 |
| Track-On2 DINOv3 | 62.30 [58.52, 65.68]；n=8 | 52.04 [49.21, 54.90]；n=8 | 4.13 [1.08, 8.02]；n=8 | 2.11 [0.43, 4.33]；n=8 |
| Track-On-R | 66.19 [61.06, 70.78]；n=8 | 60.77 [56.50, 64.82]；n=8 | 1.43 [0.39, 2.52]；n=8 | 8.51 [1.04, 17.76]；n=8 |
| Verifier custom4 | 69.18 [65.74, 72.11]；n=8 | 55.87 [51.98, 59.67]；n=8 | 3.72 [1.67, 5.93]；n=8 | 1.42 [0.39, 2.65]；n=8 |

所有CI為source bootstrap的描述區間；PCK與correct+visible使用同一位置分母，moving與AJ_RD的source數另列。

投影片重點：Even the best selected demo fails on its moving points; two-sided material GT is not surface-side GT.

證據：`docs/experiments/2026-10-13-public-gt/VERIFIER_RESULTS.md`。

## Slide 14 — Candidate Availability and Verification Are Different Bottlenecks

類別：主線；建議時間：58秒。

我們用候選聯集把兩個問題分開。如果知道真值，每幀在四個候選中挑任何正確的位置，RoboTAP 的 moving score 可以到九十五點一四，而實際 verifier 是八十八點八四，因此同池選擇還有差距。VR 則只有十點八八的聯集，這表示現有四候選大多根本沒有正確位置，不能全怪 verifier。但是這個聯集不是一條可部署、連續的軌跡，只是事後知道真值的上限診斷，也還沒有包含新跑完的 DINOv3 和 Track-On-R。所以接下來第一優先是用同一批已保存的六個輸出重算候選覆蓋，避免拿舊四模型上限當最新六模型上限。只有在同一候選池内確定有正確答案，我們才能更乾淨地研究候選身分驗證。

投影片重點：First ask whether a correct candidate exists; only then quantify same-pool selection failures.

證據：`docs/experiments/2026-10-13-public-gt/VERIFIER_RESULTS.md`。

## Slide 15 — Just Completed: Material Texture × Repeated Updates

類別：主線；建議時間：78秒。

這個批次在製作投影片時剛完成，所以把之前正在跑的實驗更新成已完成結果。它使用十二個新的 asset，六件 T-shirt、六件 trousers，每個做 uniform 和人工程序紋理，再交叉一張影格更新一次或同張更新三次，兩個 causal tracker，共九十六次推論。材料 ID、初始 query、真值、camera、motion 和光線都保持相同。事先指定的主要指標是大位移位置的兩候選真值聯集，配對 bootstrap 以 asset-motion 為單位，兩個 primary contrast 用百分之九十七點五的 family-adjusted 區間。紋理效果增加十點九七個百分點，區間完全正向；重複更新是負零點九四，區間跨零。這支持人工材質線索能提高這個候選池的覆盖，但不證明真實布料身分已解決。重複影格也没有增加新的物理觀察，而且會同時改變 compute 和 memory 的時間跨度，所以不能簡化成純 FPS 實驗。

四條件量化補充：两候選聯集uniform1 13.50%、texture1 24.47%、uniform3 12.56%、texture3 13.65%。TAPNext++在uniform重複時5.60→0.74%，R則9.53→12.10%；這是個別模型次要描述，primary union差值與family-adjusted CI仍以封存contrast為準，不能從這張表隔離memory機制。

投影片重點：Controlled texture improves candidate coverage; repeats alone show no clear mean benefit.

證據：`docs/experiments/2026-10-13-material-cues/RESULTS.md`。

## Slide 16 — Next Experiments I: Locate the Bottleneck Before a New Method

類別：主線；建議時間：58秒。

現在 public matching、verifier 和 fresh cue 九十六都已完成，持續的是 CPU 文件更新，没有把新 GPU 實驗說成已啟動。接下來第一個假設是：加上 DINOv3 與 Track-On-R 之後，正確候選其實已經存在。驗證只需要讀已保存的六個輸出，在同一個 point、同一個時間、同一個真值上重算 four versus six union，並分出候選全錯、同池選錯，以及位置對但判 hidden。若正確候選仍少，第二個實驗拆 coarse patch recall 與 refinement，固定 matcher 與解析度計畫，避免把 patch 量化誤差誤認特徵失敗。第三個實驗才是真正不同觀察間隔，用 stride 一、二、四，在共同原始時間点评分，並另設 memory 時間跨度對照。它和剛才重複同張影格互補，不能互相替代。這三個是下一輪提案，會先用 development 凍結設定，再指定新來源作確認。

投影片重點：Correct candidates absent → improve generation. Present but rejected / mischosen → investigate verification.

證據：`reference/NEXT_EXPERIMENT_OPTIONS_zh_TW.md`。

## Slide 17 — Next Experiments II: Test State, Identity Evidence, and Transfer

類別：主線；建議時間：63秒。

再來是更接近機制與新方法的三個假設。第一，原 state 或 template 是否污染身分？在同一個 oracle anchor 位置，比較持续 state、只改位置、fresh state，以及初始或當前 template，query 數與後續窗口都一致。若 adapter 没办法獨立干預，就如實說耦合，不把位置與外觀一起改的 reset 稱純 memory 結果。第二，材料鄰接能否驗證候選？保持候選池固定，比無鄰接、影像鄰居、RGB 估計材料鄰居，以及明確標 privileged 的真值 topology。主要看相同 coverage 下錯身分接回是否減少，不能只看點在布上。第三，人工紋理的提升是否能轉到真實布料？先盲於 prediction 分類 RoboTAP point 是 cloth、object、fixture 還是 unknown，再另收新來源與第二位標註者覆核；必要時就承認公開資料不足。真實來源必須看到再現後继续移動，而不是只在短靜止區間成功。這些結果才會決定我們要訓練什麼表示。

投影片重點：Measure wrong reattachment, recovery survival, accepted coverage, and cost—not smoothness alone.

證據：`reference/NEXT_EXPERIMENT_OPTIONS_zh_TW.md`。

## Slide 18 — Related Work Already Addresses Parts of This Problem

類別：主線；建議時間：63秒。

方法提案前先交代前人已經做過什麼。TAPTRv3 保留 initial feature anchor，並用可見性降低不可靠歷史的影響，這和位置不確定但身分不要被覆寫很接近。GarmentTracking 和 OmniMotion 用 canonical 表示維持對應，但前者輸入和初始化需求不同，後者的一致性也不保證物理材料正確。GenPT 已經用 flow matching 建多條可能軌跡，因此我們不能把生成式、多假設追蹤當全新方向；它的 confidence 選擇與知道真值的最佳候選還有差距，正好提醒候選與選擇是兩個問題。MFTIQ 把 matching quality 獨立驗證，ReTracker 用 global matching 和 memory，TAPNext++ 評估再偵測，Track-On 系列已有 memory 與 learned verifier。這些方法提供非常重要的 baseline。比較值得驗證的差距是，外觀相似且時間合理的布料候選，是否需要額外材料鄰接或層次證據，才能安全接回原點；目前這是研究問題，不是已證明的新穎性。

投影片重點：Possible gap: material-specific evidence for safe reattachment under folds, flips, and self-contact.

證據：`docs/presentations/progress_20261013/LITERATURE_SOURCES.md`。

## Slide 19 — Potential Approach: Identity-Conditioned Hypotheses + Verification

類別：主線；建議時間：73秒。

最後的方法想法是讓身分表示與當下位置分開。第一層保留原 query 和受保護的可靠歷史，嘗試讓表示學到材料鄰接，而不只是影像中近的點。第二層用條件 flow matching 或 diffusion 表達多個可能 correspondence；這裡的 flow 是生成式分布模型，不是 optical flow。第三層用材料證據和校準後的 verifier 決定接受候選，證據不夠時保留原身分與多個位置，不急著硬接。要強調，這個系統尚未實作，GenPT 已經做生成式軌跡，memory 和 re-ranking 也有很多前人；真正要證明的增益是材料條件與安全接受機制。實驗會比較 Gaussian、mixture 或 heatmap 的不確定性表示，以及固定候選池的驗證對照。驗收包含錯誤但高信心的接回、可見後恢復與持续追蹤、coverage-risk 和成本；若 GT 支持再量 UV 或沿布面距離。不能靠把所有點都拒絕來取得低錯誤率。下一步先完成候選與機制分解，再決定是否投入表示學習。

投影片重點：Success: fewer confident wrong reattachments, with useful coverage and sustained recovery.

證據：`reference/NEXT_EXPERIMENT_OPTIONS_zh_TW.md`。

## Slide 20 — Human Review Backup: Yellow Block

類別：備用；建議時間：0秒。

這一頁保存原始人工 review，供討論時逐點對照。

## R1 — Yellow block（rigid_yellow_block）

黃色同材質、同顏色長方塊；標註朝上一面的四角。機械手臂下降拿取，遮住部分
點，再將方塊舉起。靜止期與拿起後形成清楚事件分界。

| 模型 | 觀察過程 | 恢復／失敗 |
|---|---|---|
| VGGT + TAPIP3D continuous | 靜止穩定；手臂下降遮擋時看似合理。舉起後開始不準，仍可見的點被判不可見；兩點似漂至方塊中間 | 開始不準後直到結束皆未恢復；False-hidden + Drift |
| CoTracker3 online | 靜止穩定；下降遮擋看似合理。拿起時兩點漂至旁邊桌面，被留在桌上；另有一點先偏移，之後 hidden | 兩個桌面點後續不再移動；另點失追 |
| BootsTAPIR | 整體與 CoTracker3 相似 | 三個點留在桌面；未提供第四點獨立軌跡描述 |
| AllTracker | 使用者描述與 CoTracker3 很相似 | 未單獨提供逐點差異，不補造點數或細節 |

診斷價值：rigid 也會在 lift onset 失效，不能把 BG-lock 單獨當成 deformation
問題。需比較 lift 前後 raw coordinates、visibility scores 與 source frames。



投影片重點：Initialization, color effects, and surface-side identity remain hypotheses / definitions, not measured causes.

證據：`reference/SIX_VIDEO_INSIGHTS_zh_TW.md`。

## Slide 21 — Human Review Backup: Patterned Tray

類別：備用；建議時間：0秒。

這一頁保存原始人工 review，供討論時逐點對照。

## R2 — Patterned tray（rigid_patterned_tray）

橘白格紋長方形籃子，追蹤四角，手臂移動籃子。敘述分為 A：被遮擋的角；
B：後來離開視野的角；C、D：全程清楚可見的兩角。A 的部分 GT 時刻位於
快被擋住但尚未完全擋住的邊界，需盲審。

| 模型 | A 遮擋角 | B 後來出界角 | C、D 全程可見角 |
|---|---|---|---|
| VGGT + TAPIP3D continuous | 初段處理尚可；後續非完美但距離不遠，遮擋增加後失追 | 原敘述僅提到初始點，未完整交代後續表現，待補 | 一點莫名 hidden 並留在原處；另一點追得好 |
| CoTracker3 online | 判不可追，後續對到其他物體／位置 | 追到桌面；尚無遮擋時已一直判 hidden。使用者懷疑角與桌面同白色 | 一點好；另一點一移動就留在原處，可能是初始化問題 |
| BootsTAPIR | 能判遮擋，但遮擋一段時間後停在原處失追 | 正常追蹤直到出界 | 一點精準；另一點移動後停在原處，初始化待查 |
| AllTracker | 正確判遮擋，持續一段時間後原地失追 | 初期追得好，之後過早判遮擋 | 一點尚好但非完全精準；另一點移動後原地不動，初始化待查 |

診斷價值：多模型在同一可見角失敗，優先查 query 是否落在背景、邊界混合
像素或 resize 後位置變化。不可僅因多模型失敗而直接修改 GT。



投影片重點：Initialization, color effects, and surface-side identity remain hypotheses / definitions, not measured causes.

證據：`reference/SIX_VIDEO_INSIGHTS_zh_TW.md`。

## Slide 22 — Human Review Backup: Rubik’s Cube

類別：備用；建議時間：0秒。

這一頁保存原始人工 review，供討論時逐點對照。

## R3 — Rubik’s cube（rigid_rubiks_cube）

機械手臂將魔術方塊從架子第二層搬到第三層。標註中心、右上、右下三點。
手臂接近中心但觀察者認為未實際遮住；右上無遮擋，右下在放上架時遮住。

| 模型 | 觀察過程 | 恢復／限制 |
|---|---|---|
| VGGT + TAPIP3D continuous | 手臂接近時，未被遮的右上被判 hidden；拿起時三點全 hidden | 放上去後中心追回；右下搬運中曾顯示但留在原處。右上後續未細述 |
| CoTracker3 online | 三點基本有追到且滿精準；右上仍有小偏差 | 使用者評價良好，未給事件時間戳 |
| BootsTAPIR | 使用者描述「追到95%，很不錯」 | 這是主觀評價，**不是 PCK、AJ 或 accuracy=95%** |
| AllTracker | 中心追得不錯；右上途中誤判遮擋，之後一直 hidden；其餘兩點表現好 | 「90分」是主觀印象，不是計算分數 |

使用者指出此片原地不動較少，彩色物體與白背景的對比可能有關。
仍需 matched texture control；不能跨這三片直接確立顏色因果。



投影片重點：Initialization, color effects, and surface-side identity remain hypotheses / definitions, not measured causes.

證據：`reference/SIX_VIDEO_INSIGHTS_zh_TW.md`。

## Slide 23 — Human Review Backup: ALOHA Paper Towel

類別：備用；建議時間：0秒。

這一頁保存原始人工 review，供討論時逐點對照。

## D1 — ALOHA paper towel（aloha_high_ep000_5to10）

同色同材質廚房紙巾，追蹤四角；由直立、四角可辨，慢慢放為平躺，無明顯
大摺疊。機械手臂過程會擋到除左下以外的點。

| 模型 | 下方兩角 | 上方兩角與再現 |
|---|---|---|
| VGGT + TAPIP3D continuous | 兩點直接留在桌面；不能排除 query 初始未落在材料上 | 上方一點在往後倒時判 hidden／出界，GT 回來後仍 hidden，之後顯示卻追到手臂；右上對手臂遮擋判斷正確 |
| CoTracker3 online | 兩點直接留在桌面；初始化待查 | 兩個上角在向後倒時判 hidden／出界，持續至結束 |
| BootsTAPIR | 兩點皆成功追蹤 | 左上在真正出界前提早 hidden，之後持續；右上起初手臂遮擋造成些許偏移但仍在紙巾上，後續再次遮擋後失追 |
| AllTracker | 左下成功；右下無明顯原因判 hidden，並留在初始位置 | 左上在 GT 出界前提早 hidden，回來後仍有一段 hidden 且未追回；右上起初尚可、遮擋後漂至旁邊，後續正確 hidden，再現瞬間短暫追回後又失追 |

診斷價值：BootsTAPIR 下方成功、其他模型下方失敗，不支持「一定是標錯」；
需查每個 adapter 的有效 query（含 pixel-center、resize 與採樣 footprint）。



投影片重點：Initialization, color effects, and surface-side identity remain hypotheses / definitions, not measured causes.

證據：`reference/SIX_VIDEO_INSIGHTS_zh_TW.md`。

## Slide 24 — Human Review Backup: Shirt Folding

類別：備用；建議時間：0秒。

這一頁保存原始人工 review，供討論時逐點對照。

## D2 — Shirt folding（youtube_cloth）

第三人稱觀看雙手折純黑 T-shirt。六點為領口兩點、肩袖連接兩點、腋下兩點。
先平攤，從無圖案背面開始，後續露出有圖案面；未標註任何圖案點。
先兩側向中間折，再上下對折。翻面後原表面 query 是否 hidden 是定義問題，
不是光看同一投影位置就能決定。

| 模型 | 左右向中間折 | 上下折／結尾 |
|---|---|---|
| VGGT + TAPIP3D continuous | 初期平坦小移動跟得上，手拉遮擋也有反應。右肩折過去後若原面朝下，hidden 合理；右腋下仍判原位置則錯。右領口因手遮擋偏到旁邊；左側類似但左領口沒問題。肩與腋下點先 hidden 再回到原位置 | 強形變的上下對折沒跟上，停在原處 |
| CoTracker3 online | 對折後肩與腋下持續 hidden | 上下折開始移動仍追得上；形變時左領口 hidden，但人眼也難確認；右領口尚未明顯形變時仍有跟到。較快速對折後全 hidden 至尾端；最後原右腋下卻重新出現在未標註的腰部折點 |
| BootsTAPIR | 類似 CoTracker3，但左右對折後已六點全 hidden | 一直到結束皆 hidden |
| AllTracker | 使用者認為與 CoTracker3 相同 | 區別是沒有結尾錯點重新出現 |

診斷價值：先確認追的是具 sidedness 的表面點、厚度忽略的材料點或語意角點。
不能把背面同位置視為正面重現，也不能強迫人眼不可辨識的時刻提供精確 GT。
對錯誤重現另記 identity-switch，不與 visibility recall 混成「恢复」。



投影片重點：Initialization, color effects, and surface-side identity remain hypotheses / definitions, not measured causes.

證據：`reference/SIX_VIDEO_INSIGHTS_zh_TW.md`。

## Slide 25 — Human Review Backup: Table Wiping

類別：備用；建議時間：0秒。

這一頁保存原始人工 review，供討論時逐點對照。

## D3 — Table wiping（youtube_wipe_table）

灰藍素色抹布，四周較粗包邊；初始已略摺，標註右邊兩點。擦拭中出現快速
翻面、摺疊與混亂形變。這裡「一開始」指 query frame 102 之後的追蹤片段。

| 模型 | 翻過來開始擦拭 | 後續 |
|---|---|---|
| VGGT + TAPIP3D continuous | 原地停住、失追 | 預測座標一直原地到結束 |
| CoTracker3 online | 判 hidden | 一點在抹布再次經過附近、但明顯未碰到該位置時，出现在桌面上（遮擋前最後座標），之後固定；另一點持續 hidden |
| BootsTAPIR | 與 CoTracker3 相同 | 同樣的桌面錯誤重現／持續 hidden 描述 |
| AllTracker | 幾乎全程 hidden | 中途一幀顯示在某個包邊但不是所標角，之後再 hidden |

診斷價值：包邊可辨識不等於角點身分可辨識。兩個 queries、少量可見 GT
不足以建立一般性的 occlusion-recovery 排名。



投影片重點：Initialization, color effects, and surface-side identity remain hypotheses / definitions, not measured causes.

證據：`reference/SIX_VIDEO_INSIGHTS_zh_TW.md`。

## Slide 26 — Full Six-Clip Results: All Eight Trackers

類別：備用；建議時間：0秒。

這是六片新 baseline 的完整數字表，全部是原始稀疏真值的 PCK4。每片分母不同且都是 development case，所以不把它們直接池化或宣稱模型排名。原始四個模型的完整人工觀察保留在前六張備用頁，正式歷史指標仍在原六片結果文件；不混用 delta average、主觀評分與 PCK4。

| Model | Paper | Shirt | Wipe | Block | Tray | Cube |
| --- | --- | --- | --- | --- | --- | --- |
| VGGT + TAPIP3D | 5.06 | 54.21 | 2.04 | 61.47 | 50.38 | 67.03 |
| CoTracker3 online | 13.92 | 66.67 | 4.08 | 62.39 | 50.38 | 85.71 |
| BootsTAPIR | 55.70 | 54.98 | 2.04 | 60.55 | 64.12 | 93.41 |
| AllTracker | 32.91 | 65.42 | 4.08 | 62.39 | 45.80 | 79.12 |
| TAPNext++ | 32.91 | 64.33 | 2.04 | 91.74 | 55.73 | 81.32 |
| Track-On2 DINOv2 | 34.18 | 65.11 | 2.04 | 58.72 | 48.85 | 94.51 |
| Track-On2 DINOv3 | 2.53 | 70.87 | 2.04 | 67.89 | 51.91 | 98.90 |
| Track-On-R | 65.82 | 69.16 | 2.04 | 77.98 | 66.41 | 98.90 |

投影片重點：Original human observations and computed scores answer different questions.

證據：`docs/presentations/progress_20261013/QUANTITATIVE_RESULTS_zh_TW.md`。

## Slide 27 — Quantitative Backup: DOT

類別：備用；建議時間：0秒。

| Model | PCK4 [95% CI] | Correct+visible4 [95% CI] | Moving [95% CI] | AJ_RD [95% CI] |
| --- | --- | --- | --- | --- |
| AllTracker | 100.00 [100.00, 100.00]；n=20 | 100.00 [100.00, 100.00]；n=20 | 100.00; CI N/A；n=1 | N/A |
| CoTracker3 online | 100.00 [100.00, 100.00]；n=20 | 99.99 [99.98, 100.00]；n=20 | 100.00; CI N/A；n=1 | N/A |
| TAPNext++ | 99.98 [99.96, 100.00]；n=20 | 99.97 [99.95, 99.99]；n=20 | 100.00; CI N/A；n=1 | N/A |
| Track-On2 DINOv2 | 99.69 [99.61, 99.76]；n=20 | 99.52 [99.37, 99.64]；n=20 | 100.00; CI N/A；n=1 | N/A |
| Track-On2 DINOv3 | 99.82 [99.77, 99.87]；n=20 | 99.76 [99.70, 99.82]；n=20 | 100.00; CI N/A；n=1 | N/A |
| Track-On-R | 99.96 [99.93, 99.98]；n=20 | 99.88 [99.85, 99.92]；n=20 | 100.00; CI N/A；n=1 | N/A |
| Verifier custom4 | 100.00 [100.00, 100.00]；n=20 | 100.00 [99.99, 100.00]；n=20 | 100.00; CI N/A；n=1 | N/A |

不同metric的source數不同，N/A不能填0。這不是完整官方leaderboard；原始six-video micro不可與source macro混池。

投影片重點：Source-macro, custom held-out subsets. Custom4 is offline; missing / hidden positions remain scored.

證據：`docs/presentations/progress_20261013/QUANTITATIVE_RESULTS_zh_TW.md`。

## Slide 28 — Quantitative Backup: RoboTAP

類別：備用；建議時間：0秒。

| Model | PCK4 [95% CI] | Correct+visible4 [95% CI] | Moving [95% CI] | AJ_RD [95% CI] |
| --- | --- | --- | --- | --- |
| AllTracker | 94.04 [89.97, 97.40]；n=29 | 92.98 [88.06, 97.05]；n=29 | 86.22 [80.47, 91.32]；n=20 | 59.89 [49.97, 68.90]；n=23 |
| CoTracker3 online | 92.93 [88.47, 96.66]；n=29 | 91.25 [85.71, 95.94]；n=29 | 81.64 [73.56, 89.17]；n=20 | 52.33 [41.13, 62.30]；n=23 |
| TAPNext++ | 86.86 [79.13, 93.11]；n=29 | 86.14 [78.49, 92.58]；n=29 | 55.76 [42.14, 68.86]；n=20 | 41.93 [32.42, 51.83]；n=23 |
| Track-On2 DINOv2 | 88.23 [82.94, 92.74]；n=29 | 86.25 [79.65, 91.79]；n=29 | 75.57 [66.65, 84.46]；n=20 | 40.84 [30.64, 51.95]；n=23 |
| Track-On2 DINOv3 | 87.31 [82.15, 91.68]；n=29 | 85.54 [79.49, 90.61]；n=29 | 65.60 [53.45, 76.40]；n=20 | 32.95 [22.72, 43.39]；n=23 |
| Track-On-R | 92.67 [88.66, 95.99]；n=29 | 91.93 [87.55, 95.47]；n=29 | 78.15 [67.74, 87.73]；n=20 | 48.03 [38.18, 57.52]；n=23 |
| Verifier custom4 | 95.16 [92.05, 97.80]；n=29 | 92.47 [87.46, 96.80]；n=29 | 88.84 [83.20, 93.94]；n=20 | 55.19 [44.45, 64.71]；n=23 |

不同metric的source數不同，N/A不能填0。這不是完整官方leaderboard；原始six-video micro不可與source macro混池。

投影片重點：Source-macro, custom held-out subsets. Custom4 is offline; missing / hidden positions remain scored.

證據：`docs/presentations/progress_20261013/QUANTITATIVE_RESULTS_zh_TW.md`。

## Slide 29 — Quantitative Backup: VR material-ray-v2

類別：備用；建議時間：0秒。

| Model | PCK4 [95% CI] | Correct+visible4 [95% CI] | Moving [95% CI] | AJ_RD [95% CI] |
| --- | --- | --- | --- | --- |
| AllTracker | 64.28 [59.44, 68.44]；n=8 | 56.29 [51.72, 60.57]；n=8 | 1.71 [0.66, 2.99]；n=8 | 2.81 [0.63, 5.81]；n=8 |
| CoTracker3 online | 65.51 [60.02, 70.53]；n=8 | 63.78 [57.71, 69.38]；n=8 | 0.49 [0.00, 1.16]；n=8 | 11.66 [4.62, 19.11]；n=8 |
| TAPNext++ | 65.52 [60.84, 69.71]；n=8 | 55.19 [51.33, 58.98]；n=8 | 4.47 [1.52, 7.32]；n=8 | 4.75 [0.45, 12.27]；n=8 |
| Track-On2 DINOv2 | 64.21 [61.47, 66.89]；n=8 | 51.85 [46.43, 57.20]；n=8 | 5.31 [1.43, 10.63]；n=8 | 4.13 [0.74, 9.66]；n=8 |
| Track-On2 DINOv3 | 62.30 [58.52, 65.68]；n=8 | 52.04 [49.21, 54.90]；n=8 | 4.13 [1.08, 8.02]；n=8 | 2.11 [0.43, 4.33]；n=8 |
| Track-On-R | 66.19 [61.06, 70.78]；n=8 | 60.77 [56.50, 64.82]；n=8 | 1.43 [0.39, 2.52]；n=8 | 8.51 [1.04, 17.76]；n=8 |
| Verifier custom4 | 69.18 [65.74, 72.11]；n=8 | 55.87 [51.98, 59.67]；n=8 | 3.72 [1.67, 5.93]；n=8 | 1.42 [0.39, 2.65]；n=8 |

不同metric的source數不同，N/A不能填0。這不是完整官方leaderboard；原始six-video micro不可與source macro混池。

投影片重點：Source-macro, custom held-out subsets. Custom4 is offline; missing / hidden positions remain scored.

證據：`docs/presentations/progress_20261013/QUANTITATIVE_RESULTS_zh_TW.md`。

## Slide 30 — Quantitative Backup: Four Material-Cue Conditions

類別：備用；建議時間：0秒。

| Condition | TAPNext++ moving PCK4 | Track-On-R moving PCK4 | Two-candidate union |
| --- | --- | --- | --- |
| uniform | 5.60 | 9.53 | 13.50 |
| texture | 13.18 | 16.68 | 24.47 |
| uniform_hold3 | 0.74 | 12.10 | 12.56 |
| texture_hold3 | 1.68 | 12.95 | 13.65 |

12個新asset source-macro，不能按repeat複製數擴充分母。Primary兩contrast才使用family-adjusted97.5%區間；單條件平均是描述性補充。

投影片重點：Texture changes synthetic appearance cues; repeats add updates, not physical observations.

證據：`docs/presentations/progress_20261013/QUANTITATIVE_RESULTS_zh_TW.md`。

## Slide 31 — Quantitative Backup: Paired Effects and Uncertainty

類別：備用；建議時間：0秒。

| Dataset | Comparison | Difference pp [95% CI] |
| --- | --- | --- |
| RoboTAP | Track-On-R minus DINOv3-2 | +5.36 [+2.98, +8.24] |
| RoboTAP | DINOv3-2 minus DINOv2-2 | -0.92 [-2.86, +1.21] |
| VR | Track-On-R minus DINOv3-2 | +3.88 [+1.68, +6.03] |
| VR | DINOv3-2 minus DINOv2-2 | -1.90 [-5.28, +1.63] |
| RoboTAP | Custom4 − AllTracker | +1.12 [-0.09, +2.72] |
| VR | Custom4 − AllTracker | +4.91 [+2.84, +7.26] |

探索性配對比較，不將全部contrast當確認性familywise結果，不隔離encoder、memory或特定訓練因素。

投影片重點：A CI crossing zero does not establish a consistent average improvement.

證據：`docs/presentations/progress_20261013/QUANTITATIVE_RESULTS_zh_TW.md`。
