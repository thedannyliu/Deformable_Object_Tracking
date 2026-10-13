# Tracker 與公開資料集：對應投影片的背景講稿

每頁先給可直接念的口述版，再給備查背景。20分鐘報告使用口述版；備查不用逐字念。
方法介紹是原作者的設計，我們的實作、資料子集與測量結果另外標明。

## Slide 03 — 原始四個 tracker 與 rigid 觀察

### 20分鐘口述版

先用高層次方式介紹原本比較的四個 tracker。VGGT＋TAPIP3D 先估計場景幾何，再到三維特徵空間追點；CoTracker3 把多個點一起放進時間窗口追蹤；BootsTAPIR 先逐幀找候選，再用時間資訊修正，並透過真實影片的自監督訓練補強；AllTracker 則直接估計 query frame 到其他影格的密集對應。它們用的線索不同，所以共同失敗值得查，成功與失敗的差異也能幫我們定位問題。

回到人工觀察，黃色方塊靜止時穩定，一舉起來就有點留在桌面；CoTracker3 是兩点、BootsTAPIR 是三點。格紋籃子有一個全程可見的角跨模型原地停留，但另一角追得好，初始化值得查而不能直接認定標錯。魔術方塊的 CoTracker3 和 BootsTAPIR 明顯較好，讓我們懷疑外觀對比有影響。不過 rigid 也會失敗，因此原地停留不能只歸因於形變；顏色效果仍需 matched control。

### 背景補充（備查，不必逐字念）

**VGGT＋TAPIP3D continuous：幾何估計 → 三維特徵 → 軌跡。** VGGT 從影像估計相機、深度等幾何；TAPIP3D 把影像特徵依幾何提升到共享三維座標中，讓追蹤能利用幾何鄰近關係，減少相機運動對匹配的影響。這不是材料身分保證，幾何估錯、遮擋或相似外觀仍可能造成錯誤。本專案六片使用的是 VGGT 幾何接 TAPIP3D 的 continuous 設定；我們量二維投影，沒有因此驗證其三維正確性，也不把估計深度當感測器 GT。[VGGT 官方實作](https://github.com/facebookresearch/vggt)、[TAPIP3D 官方介紹](https://tapip3d.github.io/)。

**CoTracker3 online：多點共同追蹤。** 它利用影像特徵與相關性，以 transformer 共同更新多個點的軌跡和可見性，讓其他點的運動提供上下文；訓練也利用教師在真實影片上產生的 pseudo-labels。本專案使用 online/window 版本，窗口內的時空推理與更新不應描述成「每幀只有一個獨立回歸器」，也不能直接等同 Track-On2 那種逐幀、無未來影格的 causal 模式。[CoTracker 官方實作](https://github.com/facebookresearch/co-tracker)、[CoTracker3 原作者介紹](https://cotracker3.github.io/)。

**BootsTAPIR：TAPIR 的搜尋與修正，加上真實資料訓練。** TAPIR 先用 query 特徵在各影格找匹配，再用局部相關性和時間資訊修正軌跡與特徵。BootsTAP 的主要增強是 student–teacher 自監督：讓真實影片及其變換下的預測維持一致。本專案這個版本是 full-sequence offline。它能在別的模型失敗時追到紙巾下角，但仍可能把另一個相似位置當原點。[TAPIR 原作者介紹](https://deepmind-tapir.github.io/)、[BootsTAP 原作者介紹](https://bootstap.github.io/)。

**AllTracker：從固定 anchor 找密集長距離對應。** 它估計 query frame 到許多後續影格的 dense correspondence field，而非只估相鄰两幀 optical flow。任意 query 可以從密集場取出相應軌跡。本專案使用官方 sliding 推論與固定 anchor；密集輸出不等於材料 topology，sliding-window extraction 也不能直接標成嚴格逐幀 causal。[AllTracker 原作者介紹](https://alltracker.github.io/)、[官方程式](https://github.com/aharley/alltracker)。

## Slide 07 — 新增 tracker 與單模型／ensemble 的差別

### 20分鐘口述版

這輪新增的模型各自補強不同部分。TAPNext++ 是逐幀的 recurrent tracker，重點是在長序列與重新出現情境訓練。Track-On2 是逐幀 online：讀取 DINO 特徵與歷史 memory，先選候選 patch，再重新排序並細化座標；DINOv2、DINOv3 是它的視覺 backbone 版本。Track-On-R 則用 verifier 選出的真實影片 pseudo-labels 再訓練 Track-On2，部署時是單一 tracker。

這裡比較完整已發布系統，並非只換 encoder。Track-On-R 在紙巾的稀疏 PCK4 到65.82%，魔術方塊也很好，但四個新模型在擦桌都是2.04%，密集窗口更是零。更強的訓練或特徵改善部分案例，沒有自動解決我們的恢復問題。

### 背景補充（備查，不必逐字念）

**TAPNext++：逐幀 recurrent 模型，加強 re-detection 的訓練。** 它循序處理 video/query tokens，以保留的 recurrent state 預測位置與可見性，不需要未來影格。改進主要是1024幀序列訓練、模擬出界重入的 periodic roll，以及在有可信真值時監督遮擋位置。這些是原作者已完成的訓練設計，我們只是跑發布 checkpoint，沒有重訓。它處理一般 re-detection，不等於已認證摺疊後原材料點。[TAPNext++ 原論文](https://arxiv.org/html/2604.10582v1)。

**Track-On2：memory → patch classification → re-ranking → sub-patch refinement。** DINO backbone 為影像 patch 產生特徵；query decoder 結合當前影像和歷史資訊，先分類可能的 patch，讓候選重新排序，再回歸 patch 內的精確偏移。它是無未來影格的逐幀 causal tracker。DINO 提供視覺描述，不會單獨產生完整軌跡；我們的兩版本還有訓練 checkpoint 差異，因此不是 encoder-only 對照。[Track-On2 原論文](https://arxiv.org/html/2509.19115v1)、[官方模型實作](https://github.com/gorkaydemir/track_on)。

**Track-On-R：先提高 pseudo-label 品質，再訓練單模型。** 原作者讓多個 tracker 提出候選，用 learned verifier 判斷可靠度，以較乾淨的真實影片軌跡 fine-tune Track-On2。得到的 Track-On-R 本身是 online 單模型，部署時不用每幀同時跑所有教師。本專案用發布模型，沒有在這些 benchmark 上重新訓練。[Track-On-R 原論文](https://arxiv.org/html/2603.12217v1)。

**Custom4 verifier：推論時直接選已有候選。** 它不是 Track-On-R student，也不是本專案新訓練的方法。我們把 AllTracker、CoTracker3 online、TAPNext++、DINOv2 Track-On2 四條候選交給發布 verifier，根據 query／候選外觀和時間上下文排序。這個設定讀取整段時間資訊，是 offline；成本須包含四個教師。若四個位置全錯，它不能僅靠選擇產生正確位置。[Verifier 原論文](https://arxiv.org/html/2603.12217v1)、[本專案 verifier 設定](../../experiments/2026-10-13-public-gt/VERIFIER_RESULTS.md)。

## Slide 10 — 三個公開資料來源為什麼互補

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

## Slide 11 — DOT：真實低紋理材料對應

### 20分鐘口述版

DOT 的特色是讓材料表面在正常光下保持低紋理，但在 UV 光下能看到螢光標記，再利用多視角建立對應。因此模型只看正常光 RGB，標記用於建立 reference，不是偷偷把辨識答案給 tracker。我們用30個 cloth motions，其中20個 held out；GT 是固定重建 mesh vertex 的二維投影，可見性是幾何代理。

這部示範是 AllTracker／C23，dataset macro 與示範 PCK4 都是100%。但 stationary control 已有98.83%，大位移來源只有一個。所以它能驗證這批輸入的追蹤穩定性，對困難恢復的辨識力有限，不能靠滿分宣稱材料身分問題已解決。

### 背景補充（備查，不必逐字念）

DOT 來自 *Textureless Deformable Object Tracking with Invisible Markers*。作者設計分時多視角成像，正常光記錄原外觀，UV 光顯示標記，利用後者建立低紋理物體的材料對應與三維重建；公開設計涵蓋繩、紙、布和手。本次只取cloth C系列，tracker不讀UV影格。[原作者介紹](https://fluorescentdot.github.io/)、[實際公開資料頁](https://dataverse.orc.gmu.edu/dataset.xhtml?persistentId=doi:10.13021/orc2020/XXLVXM)。

我們保留固定vertex ID，依camera calibration投影；没有直接使用存在場景尺度差異的原始TXT作這輪GT，也沒有靜默縮放修正它。重建reference不等於無誤差真值。幾何self-visibility無法認證外部遮擋；ambiguous depth band不評分；目前也未證明30個motions是30件不同布料。這輪支持motion層級的比較，不支持獨立garment泛化或完整3D身分結論。[本專案協定](../../experiments/2026-10-13-public-gt/PROTOCOL.md)。

## Slide 12 — RoboTAP：真實機械手操作与 verifier

### 20分鐘口述版

RoboTAP 的公開 benchmark 有265部真實機械手操作影片，沿用 TAP-Vid 的二維點軌跡和遮擋標註。它讓我們檢查手臂遮擋和真實操作泛化，但不是專用布料資料集。我們只跑split0的32個trial groups，其中29個 held out；每組取單camera與frame0可見的前8個點，這是自訂子集。

示範是 rgb2 的 Custom4 verifier。它先讓四個 tracker 產生候選，再用 query／候選外觀和整段時間資訊選較可信的位置，所以是offline ensemble，和 Track-On-R 單模型不同。這部示範1979個位置全部正確，dataset PCK4是95.16%、moving是88.84%。相對AllTracker的配對區間仍跨零，不能由一部漂亮影片宣稱全面勝出；混合的object／fixture點也不能直接當真實布料結果。

### 背景補充（備查，不必逐字念）

RoboTAP 同時是機器人 imitation 方法與其公開資料集的名稱。原研究用 point tracks 表達示範中與動作相關的物體運動；公開benchmark則包含265部真實操作影片及人工標註，供tracker評估。本專案使用資料集，沒有重現RoboTAP robot policy。這是2D reference，沒有自動提供任意query的材料UV或獨立3D真值。[原作者專案](https://robotap.github.io/)、[官方資料發布說明](https://github.com/google-deepmind/tapnet/blob/main/README.md)。

為避免多camera膨脹樣本數，我們保守地以trial group為單位。不是官方完整first-visible評測；query也未盲審分類成cloth／object／fixture。過去已看過的pilot來源不當新的held-out。這些限制是下一輪真實cloth驗證需要補上的資料角色與材料身分審查。[本專案協定](../../experiments/2026-10-13-public-gt/PROTOCOL.md)。

原作者verifier擷取query與候選附近的局部特徵，以Candidate Transformer結合候選與時間關係，輸出每幀可靠度。我們的四教師pool不含新增DINOv3 Track-On2／Track-On-R；位置採最高rank，visibility另用教師多數決。全序列時間attention沒有causal mask，所以不能標成online，也不保證選中的是原材料點。[Verifier 原論文](https://arxiv.org/html/2603.12217v1)、[本專案推論adapter](../../../scripts/run_public_gt_verifier.py)。

## Slide 13 — VR-Folding：模擬材料GT與我們的新渲染

### 20分鐘口述版

VR-Folding 來自 GarmentTracking：人戴VR裝置，在Unity裡展平和摺疊模擬衣物。它保留完整cloth mesh、材料NOCS座標，以及手與抓取資訊，所以適合材料對應和可控實驗。原始模擬包含人手，但我們這輪取cloth mesh重新做固定相機、無手、uniform顏色的影片，用material-ray-v2建立二維位置和可見性；因此不是原始RGB benchmark。

主benchmark有10個trousers assets，其中8個 held out。Custom4 verifier的overall PCK4是69.18%，moving卻只有3.72%。最佳overall示範是144／193，它的moving仍是0／45。這顯示好看的平均分數可以掩蓋大位移失敗；即使材料vertex可固定，也不能把雙面薄殼真值當成已認證正反面表面身分。

### 背景補充（備查，不必逐字念）

原始VR-Folding不是純自動隨機動作，而是讓人類透過VR手操作模擬衣物，結合人類動作與可取得完整mesh GT的優點。原論文報告5,871段展平和3,896段摺疊序列；這是序列數，不等於獨立garment數。公開zarr包括cloth vertices／faces、canonical NOCS、手姿態、grip vertex IDs及彩色點雲。[GarmentTracking 原論文](https://openaccess.thecvf.com/content/CVPR2023/papers/Xue_GarmentTracking_Category-Level_Garment_Pose_Tracking_CVPR_2023_paper.pdf)、[作者資料卡](https://huggingface.co/datasets/robotflow/vr-folding)。

NOCS可理解為材料在canonical衣物形狀中的歸一化座標：當下位置變了，仍可透過固定材料索引建立對應。但我們取得的mesh exports不能直接當成已知原始RGB相機，因此新建cloth-only固定相機渲染。GT由固定vertex投影與continuous ray／triangle可見性建立，非incident的歧義接觸保留unknown；這是雙面薄殼材料位置reference，不認證surface-side identity。模型只讀RGB及初始query，後续mesh／GT僅用於評分。[實際渲染與reference](../../../scripts/prepare_vr_ray_v2.py)。

主表用10個trousers assets；後來的紋理×重複更新控制另取12個新assets：6件T-shirt、6件trousers。它們的geometry、motion、camera、GT和query匹配，只改人工材料紋理或相同影格的更新次數。原始VR系統有手部資料，不代表我們這輪影片也含手。[已完成控制協定](../../experiments/2026-10-13-material-cues/PROTOCOL.md)。
