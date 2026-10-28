# IWS 從零訓練：來源查核、資料與執行方案

查核日期：2026-10-28。**本文件是 survey／待確認計畫；尚未啟動本計畫的資料下載、環境安裝、資料收集、模型訓練或 W&B 上傳。**目前優先收尾既有官方 pretrained PushT 的 clean／partial／full 遮擋診斷。

**現有實驗補充（10/28）：**舊decoder-only fit的[獨立收尾](NATURAL_CODEC_VALIDATION_zh_TW.md)發現藍色IoU gate未校準；以可見geometry區域RGB評估則有重建改善。這修正舊負結果的解讀，但沒有完成clean native WM驗收，也不等於本文件的全模型scratch重現。新訓練線仍等待確認。

**GT export 補充：**[自然 visibility／MSAA](NATURAL_VISIBILITY_CALIBRATION_zh_TW.md)與[legacy geometry phase](LEGACY_REFERENCE_ALIGNMENT_zh_TW.md)核對顯示，raster confidence 不可代替精確材料 visibility，且舊 exporter 的 render geometry 比保存 qpos 早 5 ms。未來自建 reference 必須在 physics step 後明確 forward，再於同一 phase 記錄 RGB／geometry／state，並分開 ray visibility、pixel confidence 與 object coverage；這是待確認計畫的資料驗收要求，尚未開始新收集或訓練。官方公開資料若不提供同相位 material GT，也不能假設這些欄位已存在。

## 1. 這次究竟想重現什麼？

建議先重現 **官方 IWS 架構在官方 MuJoCo ALOHA T-pushing 資料上的訓練**，回答「完全不載入現成的 encoder、decoder、dynamics 權重，能否學到品質足夠的 action-conditioned RGB world model？」先把無遮擋生成品質做好，再加入遮擋與 memory。先前少量自建繩索資料、短時間 adaptation 的模糊結果，不能當成完整 IWS 重現的品質上限。

需要區分三種不同工作：

| 工作 | 權重來源 | 環境／資料 | 能回答什麼？ |
|---|---|---|---|
| 現有 pretrained PushT 診斷 | 官方發布權重，凍結 | 官方**實拍** camera1 影片 | 官方模型對合成遮擋輸入的反應 |
| 本計畫：官方模擬資料從零訓練 | E／D／dynamics 全部 random init；Stage2 只讀**本計畫自己訓練的** AE | 官方 MuJoCo ALOHA PushT | 是否能在明確資料域學出高品質 WM |
| 後續：有橋的新場景訓練 | 另列 scratch 與 fine-tuning，不能混稱 | 通過環境驗證後的橋／遮擋版場景 | 見過遮擋分布後，歷史資訊是否改善預測 |

官方實拍 `pusht_cam1` checkpoint 不能當作模擬 `top_pov` 的同域權重。能安裝 MuJoCo，也不等於相機、場景與官方資料已經對齊。

## 2. 候選方法 survey：為什麼先選官方 IWS？

以下是服務本次問題的比較，不是全面 world-model 排名；沒有在這個專案上重新實測下列方法。

| 方法 | 核心表示／目的 | 與本次需求的關係 | 本次順位 |
|---|---|---|---|
| IWS | CNN encoder＋consistency decoder＋action-conditioned latent dynamics | 有 manipulation RGB 生成、官方訓練程式及 MuJoCo 資料；最直接檢查先前品質疑慮 | 主線 |
| DIAMOND | diffusion RGB world model＋RL agent | 可作另一種生成式 WM，但官方主線以遊戲 RL 為主；robot action/data adapter 仍需額外實作 | 品質基線穩定後再議 |
| Diffusion Forcing | 對序列不同 token 噪聲等級建模 | 適合研究序列預測；需指定 recurrent 原版或 temporal-attention 版本，兩者歷史機制不同 | memory 研究候選 |
| DINO-WM | 在 pretrained visual features 上學 dynamics／規劃 | 有 manipulation 相關資料與任務；使用 pretrained visual representation，因此不能與全模型 scratch 混稱 | 後續表示基線 |
| DreamerV3 | recurrent latent world model＋imagined control | 有成熟的控制／學習目標，但控制表現與 photorealistic RGB 品質是不同驗收目標 | recurrent 機制參考 |
| TD-MPC2 | 面向連續控制的 latent model／規劃 | 研究目標偏控制；不可用控制成功直接替代 RGB 視覺品質驗收 | 本輪不納入 |

來源：[IWS](https://github.com/WangYixuan12/interactive_world_sim)、[DIAMOND](https://github.com/eloialonso/diamond)、[Diffusion Forcing](https://github.com/buoyancy99/diffusion-forcing)、[DINO-WM](https://github.com/gaoyuezhou/dino_wm)、[DreamerV3](https://danijar.com/project/dreamerv3/)、[TD-MPC2](https://github.com/nicklashansen/tdmpc2)。這是方法選擇理由，沒有宣稱 IWS 必定在新環境勝出。

## 3. 資料從哪裡來？

### 優先：官方已公開的 MuJoCo PushT

2026-10-28 透過 [Hugging Face API](https://huggingface.co/api/datasets/yixuan1999/interactive-world-sim-mujoco-data) 查到：

| 項目 | 查核內容 |
|---|---|
| 公開資料庫 | [interactive-world-sim-mujoco-data](https://huggingface.co/datasets/yixuan1999/interactive-world-sim-mujoco-data) |
| 固定 revision | `3597fbcd63b6a4dd36a7a580279bfc31f5491352` |
| train | 10,000 個 HDF5 episode 檔 |
| val | 100 個 HDF5 episode 檔 |
| 存取 | public、non-gated |
| API `usedStorage` | 148,746,106,177 bytes ≈138.53 GiB |
| 本次已下載資料檔 | **0**；僅查詢 metadata |

`usedStorage` 是資料庫儲存計量，不等於已量測的本地 cache 大小，也可能包含儲存歷史。正式下載前要以 pinned revision 的檔案清單、大小、LFS hash 重算當版總量。網站 viewer 約 235 萬 rows 只能當規模估計；不能把 row 數直接當成 episodes。

官方論文說模擬資料有 10,000 episodes；實拍則每個任務約 600 episodes、每段 200 steps。**不能把「200 steps」直接套到每個模擬 episode**。[論文資料規模與訓練描述](https://www.yixuanwang.me/interactive_world_sim/texts/main.pdf)

先維持官方 train／val 邊界。建議預先固定 val 中 50 個作 development、另外 50 個作 final test；具體 ID 在讀模型結果前凍結，鄰近影片、衍生相機與相同 episode 不跨 split。資料量診斷採巢狀 1,000／3,000／10,000 train episodes，ID 由固定 seed 的清單決定，不能挑比較容易生成的片段。

### 為什麼不先自己大量收資料？

先用官方資料能減少物理參數、控制器與相機的差異。若重現仍失敗，較容易定位在資料讀取、訓練、架構或 budget；若一開始同時換環境、換資料及改模型，就無法知道是哪一項造成品質差。

後續若需要新橋／完整物理 GT，再用官方 collector 與固定環境版本收新資料。程式註解列出 linear／rotation／random-contact／no-contact 混合意圖，**CLI 預設卻是 `random_no_contact`**，而且只儲存通過 success check 的 episodes。必須真的統計動作、接觸、速度、位移與失敗分布，不能假定執行預設指令就得到平衡的資料。其簡化 keypoints 也不能直接當成精確 material-point GT。[collector 原始碼](../../../external/interactive_world_sim/scripts/data_collection/sim_aloha_dataset_collection_scripted.py)

## 4. 環境與資料驗證要做到哪裡？

目前本地官方 source 固定在 `3ba69b41d070d7a56e79c287da5b24a7d90742aa`。`.venv-iws` 已有 PyTorch 2.7.1+cu126、MuJoCo 3.3.0，但官方 `gym-aloha` submodule 尚未完整建立；不能寫成「官方模擬環境已 ready」。預定 submodule commit 是 `c6b30e9251050941914dad39bd2db76ed290906a`，核對它的資產、license、相依版本後才建立隔離環境。[官方 submodule 定義](../../../external/interactive_world_sim/.gitmodules)

通過以下檢查才可以開始長訓練：

1. **資料讀取**：RGB 來源為 `top_pov`，128×128；先核對 crop、resize、dtype、range 與時間採樣。官方 sim config 預設目錄仍叫 `transfer_cube`，horizon=16、skip_idx=4，必須顯式覆寫並記錄有效值，不能只改輸出名稱為 PushT。
2. **動作**：4D 左右手平面座標；核對資料內 `action` 與 observation time 的實際語義、normalizer、delta/absolute、single/multi-step shift。與實拍 FK adapter 分開，不能因兩者都是 4D 就假定語義相同。
3. **場景**：環境預設 task 可能是 transfer_cube，必須顯式選 PushT。相機、mesh、碰撞形狀、控制頻率、timestep、光照與初始分布逐項記錄。
4. **重播**：如果要從 HDF5 `env_state` 還原物理軌跡，先證明 qpos／qvel／act／控制器 state 的完整性及對齊。還原失敗時，資料仍可用於離線 RGB 訓練，但不能冒稱已取得可靠 counterfactual GT。
5. **基本圖像**：保留原始 RGB／loader tensor 還原 RGB／環境重播 RGB 的並排影片，以及 action、timestamp trace。黑畫面、錯誤相機、T 不動、全是 no-contact 等直接判失敗。

這些是計畫中的驗收，不是已完成結果。[官方 sim dataset config](../../../external/interactive_world_sim/configurations/dataset/sim_aloha_dataset.yaml)

## 5. 訓練怎麼做？先重現，再改 memory

```mermaid
flowchart LR
  D[Official MuJoCo RGB + actions] --> A[Stage 1: learn encoder + decoder]
  A --> G{AE quality gate}
  G -->|pass| B[Stage 2: freeze AE; learn latent dynamics]
  G -->|fail| X[Stop and diagnose]
  B --> C[Stage 3: decoder robustness tuning]
  C --> E[Native action-conditioned rollout]
  E --> M[Only then: occlusion / memory ablations]
```

| 階段 | 訓練哪些參數？ | 主要設定／檢查 |
|---|---|---|
| S1 codec | encoder＋consistency decoder | 隨機初始化，單幀重建；固定 train 資料及 normalization；val 不做梯度更新 |
| S2 dynamics | dynamics；AE 固定 | AE 只能來自本輪 S1；sequence horizon=10，最多 9 個 past latents；action conditioning；native rollout 驗收 |
| S3 robustness | decoder；encoder／dynamics 固定 | 依官方 Stage3 加 latent noise=0.02、decoder LR=base×0.1；單獨保留 S2 與 S3 checkpoint 的結果 |

官方碼的 Stage1／2／3 實作與 optimizer 見 [latent_world_model.py](../../../external/interactive_world_sim/interactive_world_sim/algorithms/latent_dynamics/latent_world_model.py)。官方示例的 `max_steps=1000005` 是上限，不能直接推論每項實驗都一定跑到這個數字；官方 base config 與示例也有差異。實際 resolved config、global_step、samples seen、early termination、最佳 checkpoint 的選擇規則要逐一保存。

**現有自建訓練 helper 不直接沿用作正式重現。**[training.py](../../../scripts/world_memory/training.py) 的 `build_model` 預設 `warm_start=True`，且設定 action_dim=7、camera0；直接呼叫會違反這次「全模型 scratch、官方 sim 4D/top_pov」的定義。預定使用固定官方 training entrypoint＋新增獨立 config/launcher，外部 checkout 保持原樣。若需要 adapter，明列每個差異，不覆蓋歷史 CLI。

每次建立模型都保存初始化 manifest：各模組 state digest、是否讀取 checkpoint、允許的 checkpoint hash、參數數量、precision、attention backend。S1 的 E/D 不得來自 released weights；S2 dynamics 必須 fresh，僅允許讀本輪 S1 E/D；驗證實際 encoder/dynamics/decoder/attention 都執行，禁止以空輸出／跳過 attention 充當成功。

先採單 GPU、官方相近 batch/sequence 做正確性與 throughput benchmark；再決定是否使用 DDP。多 GPU 優先分配獨立 seeds／資料量，而非同時改 global batch、LR 與模型容量。Stage 間有依賴，不應平行啟動尚無通過門檻 AE 的 dynamics。

## 6. 品質如何驗收？

**先訂門檻，未通過就保留失敗並停止推進 memory claim。**下面是待確認的預設規則，不是論文原作者的成功門檻：

| 層次 | 量測／建議門檻 | 原因 |
|---|---|---|
| Codec | 固定 dev episode macro PSNR≥30 dB；T mask IoU≥0.90；工具 mask 另報；同時看固定影片 | 若連當前 RGB 都重建不好，長期失敗難歸因於 dynamics |
| Dynamics 短期 | 1／8／32-step RGB 與 T pose／輪廓誤差，比 RGB persistence、action-shuffled baseline | 排除只複製背景、忽略動作 |
| Native 長期 | **只給真實 frame0**，後續用自身 latent＋原始 actions，評估 64／128／192 steps；所有來源均保留 | 避免 P1 真實影像更新掩蓋自回歸漂移 |
| 物體品質 | presence／輪廓、平移／角度、接觸事件、出界／消失率、identity 分開 | 視覺看起來像不等於物理軌跡正確 |
| 泛化 | untouched episode test；最終配置建議 3 個 training seeds | 幀不是獨立樣本；不能只展示最好片段 |

PSNR=`10 log10(1/MSE)`，RGB range `[0,1]`；SSIM 評估局部結構，LPIPS 評估感知差異，但兩者均不等於材料身分。每幀 MSE／PSNR 要先逐 episode 彙總，再做 source macro，避免長片支配總分。FVD 是影片分布指標，少量 clips 不適合做主驗收；其外部 feature weights、樣本數與計算版本另外記錄。全圖背景占比大，必須另外看 object ROI／T mask，而不能只看全圖 PSNR。

若公開 HDF5 無可驗證精確 segmentation/pose，先建立與預測無關的 reference；color segmentation 只能標成 proxy。缺失預測視為失敗，不能用僅 finite 或「可辨識片段」的子集報漂亮分數。物理 GT 僅進 scorer，不進模型；AE current-image、teacher forcing、oracle state 都另列 privileged controls。

初版資料量與 gate 在 dev 上做診斷；看過後調整就記錄修訂，不能再稱原門檻 preregistered。final test 只在確定模型後評估，失敗也完整報告。

## 7. 未來 memory 實驗如何接上？

只有 codec 與 clean native rollout 通過後，才測：

- 相同起始 state／actions／seed 的 full history、short history、corrupted history、persistent pre-occlusion memory；計算／參數量對照另列。
- **物理遮擋**與合成影像黑塊分開；partial／full 以物體 segmentation＋depth visibility 定義，保留清楚前史、hidden interval、reappearance。
- 同一可見當下、不同 hidden state 的 counterfactual histories；交換 memory，檢查結果是否跟隨正確 hidden GT，而不是只看影片不同。
- recurrent／object-centric memory 比較，控制 training data、capacity、history admission 與 inference compute。未經新分布訓練的模型在黑塊輸入失敗，仍可能是 OOD。

第一階段 clean 訓練與第二階段 occlusion-aware 訓練要分成不同 campaign；明列哪些模型曾看過遮擋，不能將 unseen-occluder 測試和 memory 容量混為一談。

## 8. W&B 如何記錄？

官方 [main.py](../../../external/interactive_world_sim/main.py) 已接 W&B logger，可沿用 logging 能力；登入／entity／project 在開始前確認，credentials 不進 Git／runbook。只使用記錄需要的功能，不啟動 `wandb-osh` 背景同步程序；如 compute node 無網路則先 local offline，之後依核准方式同步。

| 類別 | 內容 |
|---|---|
| Run 身分 | campaign、stage、training seed、Slurm ID、Git/source snapshot、resolved config、dataset revision／episode manifest hashes |
| 初始化 | scratch／self-trained AE／pretrained 的明確標記、所有實際讀取的 checkpoint hashes |
| 訓練曲線 | global step、samples/frames seen、loss、LR、gradient norm、finite checks、steps/s、GPU memory、wall time |
| 品質 | 固定 dev IDs 的 GT／AE／native rollout 影片；同一時間範圍與 seed；分開 train/dev/test |
| 分層指標 | object/background、可見/partial/full/reappearance；若尚無有效 GT 則標 unavailable |
| 保存／恢復 | best＋last，optimizer/scheduler/RNG/data-order、W&B run ID；Slurm preemption 和 quota stop 原因 |

影片使用固定樣本與固定頻率；checkpoint 以有限 retention 保存，避免每幾千步永久複製數百 MB。W&B 不是本地數據的唯一副本，manifest、分數與失敗紀錄仍在本地可重現。這份 survey 沒有建立 run 或上傳檔案。

## 9. 現在空間夠嗎？

2026-10-28 [安全清理後的 quota 快照](STORAGE_CLOSURE_20261028_zh_TW.md)：scratch 已用約 **281.04 GiB／300 GiB，剩18.96 GiB**；home 約10.8 GiB／30 GiB。保留 scratch 8 GiB 操作底線後可支配約 **10.96 GiB**，home 不作實驗溢位區。較早的8.06 GiB餘額已由本次清理更新；目前仍**不適合完整從零訓練**，沒有因此啟動下載或訓練。

| 路線 | 預估額外容量 | 性質／限制 |
|---|---:|---|
| 完整官方 HDF5＋第二份原始 uint8 RGB cache＋模型/log | 約 250–300 GiB | HDF5 約138.5 GiB；235萬幀×128×128×3 約107.6 GiB，再加其他；這是量級估計 |
| 逐 episode 下載轉換，保留唯一 lossless 壓縮 RGB cache／必要低維資料 | 暫估 30–60 GiB，再加安全餘裕 | 必須先經核准的100episode pilot 實測壓縮率、decode throughput、實際schema；目前**沒有測過** |
| 1,000episode learning-curve pilot | 待100episode實測後推估，另留checkpoint/optimizer空間 | 不是10,000episode完整重現；不能用pilot結果冒稱paper reproduction |

建議完整計畫至少先取得 **60–80 GiB 可支配空間**供壓縮路線試驗；如果保留完整原始 HDF5，需約 **160–180 GiB**的額外空間且避免雙份 cache。這些是容量規劃，實際准入依 per-file manifest＋pilot 資料決定，不保證壓縮一定達標。純串流也不能消除隨機取序列、重啟可重現性、Slurm 網路與 cache 上限問題。

既有 exact-byte hardlink dedup 保留所有歷史路徑／bytes，已做的安全清理不會提供上百 GiB。不能為新計畫擅刪未核對的原始結果、failed attempts、checkpoints 或把 home 填滿。

## 10. 建議實際執行順序與工期

以下全是**確認後**才啟動的工作，不是已提交的 jobs。

| 階段 | 交付物 | 開始下一步的條件 |
|---|---|---|
| P0 資源與版本 | 儲存預算、環境/來源版本清單、GPU hours 上限、W&B 設定 | 你確認路線與容量 |
| P1 100episode 資料／環境 pilot | source/loader/replay 影片、實際bytes、episode lengths、action/coverage audit | camera/actions/time 正確；確定完整資料可容納 |
| P2 codec scratch | train curves、固定 dev AE 影片、參數初始化證明 | codec gate 通過 |
| P3 dynamics scratch | 1/8/32/64/128/192-step native 影片、persistence/action controls | 不靠每幀真實RGB更新，T與工具品質可接受 |
| P4 S3＋完整量測 | S2 vs S3；held-out source-level metrics；預定3seeds | 資料、compute與品質門檻均滿足 |
| P5 新橋／memory | physics/visibility GT、occlusion-aware training、A/B/C memory comparisons | clean品質先成立、獨立批准後續budget |

官方論文提供 Stage1 約6 H200 GPU-hours、Stage2 約12 H200 GPU-hours 的典型經驗；**不是對本次10k資料、設定或從零初始化的工期保證**。先量500–1,000步的速度與記憶體，再依實際樣本曝光、收斂與 gate 更新預算。排隊、資料轉換、Stage3與三seeds另計；不能把先前3,000 updates的短fit預算直接當成正式從零重現所需訓練量。

第一個可供你確認的建議是：**官方 MuJoCo PushT＋全模型 scratch＋先100episode只做資料/環境驗證，取得容量後再訓練，W&B完整記錄；先把 clean native RGB品質驗收，再研究橋與memory。**在你確認之前，這整條訓練線保持未啟動。

## 11. 重現與查核入口

- [官方 IWS repository／訓練示例](https://github.com/WangYixuan12/interactive_world_sim#-training)
- [官方 paper](https://www.yixuanwang.me/interactive_world_sim/texts/main.pdf)
- [官方 MuJoCo dataset](https://huggingface.co/datasets/yixuan1999/interactive-world-sim-mujoco-data)
- [本次 API 查核快照](IWS_FROM_SCRATCH_DATA_METADATA.json)
- [現有 PushT pretrained partial 實驗](PUSHT_PARTIAL_OCCLUSION_zh_TW.md)
- [現有 masked codec／persistence 對照](PUSHT_CODEC_CONTROLS_zh_TW.md)

本文件的「官方／論文記載」、「本地程式查核」、「容量估算」與「待執行方案」分別標示；未將文獻結果或計畫當成我們的新訓練結果。
