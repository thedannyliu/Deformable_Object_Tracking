# IWS 遮擋記憶實驗規劃

日期：2026-10-27。狀態：**規劃完成，尚未實作 adapter、安裝 IWS、下載模型／資料、提交 GPU job 或訓練。**

本計畫回應 [idea_20261027.md](../../idea_20261027.md)，遵守 [研究協定](../../../reference/RESEARCH_PROTOCOL.md) 與 [程式邊界](../../CODEBASE.md)。第一輪先確認 IWS replay 正確，再測歷史依賴；主要研究證據來自有獨立物理 GT 的記憶讀取與介入。Rigid／deformable 比較與新 memory architecture 是後續分支。

## 1. 要回答的問題與證據層級

核心問題：**當原本可見的物體資訊已離開直接可讀的歷史視窗，模型是否仍保留該物體的狀態，而且這些資訊是否影響後續預測？**

| 問題 | 所需實驗 | 可以支持的結論 | 不能單獨支持的結論 |
|---|---|---|---|
| 歷史是否有用？ | 相同 replay 的 history intervention | 預測依賴哪些歷史輸入 | 模型記住了正確的物理狀態 |
| 隱藏狀態是否可讀？ | Frozen probe、物理 GT、無歷史對照 | 某個表示含有可解碼的狀態資訊 | 模型生成時使用了這些資訊 |
| 資訊是否被使用？ | 相同當前觀測與 actions、配對歷史交換 | 在介入假設成立的範圍內，歷史影響狀態預測 | 任意 latent 擾動都代表特定 memory mechanism |
| 形變是否增加困難？ | 同 simulator／renderer／actions／模型族的配對遮擋代價 | 指定控制條件下的差異 | Deformable 普遍較難或必然需要更大 memory |
| Explicit memory 是否改善？ | 同資料、訓練與容量／成本對照 | 特定介面與預算下的增益 | Tracking 或 manipulation 已因此改善 |

本地已完成的 tracker、oracle requery 與材料紋理結果是研究動機。它們沒有測試 IWS，也不是 world-model memory 的實驗結果。新實驗可得到支持、反駁或資訊不足三種結果；不以看到 failure 為成功條件。

原始想法中的 H1/H2/H3 在不同段落有不同定義；新資料與報告統一使用本文件 E0–E6 的實驗 ID。

## 2. 官方程式查核改變了哪些實作決定

查核版本為 IWS commit `3ba69b41d070d7a56e79c287da5b24a7d90742aa`。下列是**靜態程式／metadata 查核**，還沒有本地推論驗證。

| 查核發現 | 實驗上的處理 |
|---|---|
| 官方 keyboard loader 設 `n_frames=10`，外層 buffer 也是 10；`dynamics_forward` 的 10-token slice 包含一個待生成 token | 單步最多直接使用 **9 個歷史 latent**。第一輪 H 用 1、2、5、9；遮擋長度含 4、9、18。E0 必須 trace 實際 indices，不能只讀 buffer 變數。[loader](https://github.com/WangYixuan12/interactive_world_sim/blob/3ba69b41d070d7a56e79c287da5b24a7d90742aa/scripts/inference/teleoperate_keyboard.py#L39)、[dynamics](https://github.com/WangYixuan12/interactive_world_sim/blob/3ba69b41d070d7a56e79c287da5b24a7d90742aa/interactive_world_sim/algorithms/latent_dynamics/latent_world_model.py#L263) |
| Dynamics 由 action 長度減 latent history 長度決定預測幀數 | 單步必須滿足 `T_action=T_history+1`；初始化就檢查非空輸出、目標 frame ID 與 action slot。不能把 keyboard 影片長度當作時間對齊驗收。 |
| RealAloha loader 由 joint positions、robot bases 與 forward kinematics 產生 action features | 保存 raw command 與 model conditioning 兩種欄位，對照官方 loader。不可直接把原始 HDF5 `action` normalize 後稱為 parity；也要標記 conditioning 是命令還是已量測的 robot pose。[資料 loader](https://github.com/WangYixuan12/interactive_world_sim/blob/3ba69b41d070d7a56e79c287da5b24a7d90742aa/interactive_world_sim/datasets/latent_dynamics/real_aloha_dataset.py#L95) |
| Rope checkpoint 為 8D action，PushT 為 4D；PushT 附帶 config 的 horizon=1、action_mode=single_ee，與推論 override／README 範例不完全一致 | 凍結「有效設定」與所有 override，從 loader、checkpoint metadata 及 tensors 驗證 action 維度與語義。不能以資料夾名稱推定配置。[PushT config](https://huggingface.co/yixuan1999/interactive-world-sim-checkpoints/blob/6705a00b8366d2399e41154c60bf6bb5c1e42a60/pusht_cam1/.hydra/config.yaml)、[Rope config](https://huggingface.co/yixuan1999/interactive-world-sim-checkpoints/blob/6705a00b8366d2399e41154c60bf6bb5c1e42a60/bimanual_rope_cam0/.hydra/config.yaml) |
| Keyboard 的 dataset action 轉換未涵蓋 rope scene；import 也帶入 joystick／kinematics 等依賴 | 建立 headless adapter，重用 model 與必要的資料轉換，不直接 import 整個互動操作 script。[轉換函式](https://github.com/WangYixuan12/interactive_world_sim/blob/3ba69b41d070d7a56e79c287da5b24a7d90742aa/scripts/inference/teleoperate_keyboard.py#L293) |
| Encoder 是逐張影像的 CNN，latent 有 channel normalization；沒有由這個 encoder 自行維護的 recurrent state | 必須區分當前影像編碼、模型生成 latent 與整個 history bank。完全相同影像的 encoder output 本來就不應包含不同過去。[encoder](https://github.com/WangYixuan12/interactive_world_sim/blob/3ba69b41d070d7a56e79c287da5b24a7d90742aa/interactive_world_sim/algorithms/latent_dynamics/latent_world_model.py#L194) |
| 官方環境指定 Python 3.11、PyTorch 2.7.1/cu126；本 repo 文件環境是 Python 3.10、PyTorch 2.6/cu124 | IWS 使用獨立環境，既有 tracking `.venv` 保持原依賴。[IWS environment](https://github.com/WangYixuan12/interactive_world_sim/blob/3ba69b41d070d7a56e79c287da5b24a7d90742aa/conda_env.yaml)、[requirements](https://github.com/WangYixuan12/interactive_world_sim/blob/3ba69b41d070d7a56e79c287da5b24a7d90742aa/requirements.txt) |
| MuJoCo collector 有 pose GT，但以 wall-clock seed reset，且只保存通過 success_fn 的 episode | 研究 collector 必須顯式 seed、保存所有 attempts 與排除原因；不得把現有成功篩選資料當無偏測試樣本。[collector](https://github.com/WangYixuan12/interactive_world_sim/blob/3ba69b41d070d7a56e79c287da5b24a7d90742aa/scripts/data_collection/sim_aloha_dataset_collection_scripted.py#L438) |

最重要的推論限制：如果每步都用 `E(occluded_RGB)` **覆寫**生成 latent，且遮擋期間兩個世界的影像與 action 完全相同，當所有有差異的 slots 被換掉後，模型收到的輸入也相同。同一 RNG 下輸出相同是介入流程造成的資訊消失，不能當作原生 IWS 忘記的發現。

另一個待測假設是：IWS 的 Stage 2 以 frozen image encoder latent 作 supervision；完全相同的遮擋影像對應相同 target latent，這可能限制不可見狀態的保存誘因。這是訓練目標的機制假設，不能僅靠架構閱讀宣告模型必然無法記憶。[Stage 2 實作](https://github.com/WangYixuan12/interactive_world_sim/blob/3ba69b41d070d7a56e79c287da5b24a7d90742aa/interactive_world_sim/algorithms/latent_dynamics/latent_world_model.py#L589)

## 3. 資料與 simulator 的選擇

| 資源 | 第一階段用途 | 限制與界線 |
|---|---|---|
| 本地六片、DOT／RoboTAP／VR-Folding adapters | 沿用評分契約、時間映射與後續 tracker 診斷 | 現有 prepared tracking 格式沒有已驗證的 IWS action timeline；不把它們直接當 action-conditioned WM 訓練／測試集。六片一直是 development。 |
| IWS PushT cam1、Rope cam0 checkpoint + mini val episodes | E0–E2 replay 與輸入敏感度；各 task 個別報告 | Mini 是 debug 資源；檔名叫 val 不足以證明對公開 checkpoint 完全未見。沒有獨立 material-point GT；不得拿兩個 task 的誤差差異驗證 H2。 |
| 官方 MuJoCo PushT collector／資料 | 參考 pose、相機和 actions 的匯出方式 | 不假設 real PushT checkpoint 適用 sim renderer；新 sim WM 需匹配資料訓練。 |
| 新 MuJoCo rigid + cable 小場景 | E3 起共用 renderer、相機、控制器與獨立物理 GT | Cable 是離散、不可伸長的彈性 1D 物件，並非 cloth；必須先過 plugin、contact、穩定 ID、headless rendering 驗收。 |
| SoftGym／cloth | 後續 cloth/self-occlusion 延伸的備案 | 不在第一輪同時整合。若採用，獨立容器與資料介面；跨 simulator 的 rigid／cloth 差異只作描述。 |

MuJoCo 官方提供 `mujoco.elasticity.cable` 與範例，支援固定 element bodies 的彈性 cable；因此優先做同 engine 的剛體／rope pilot，是本計畫對原想法的工程調整。若限定的 simulator spike 未通過，先完成 rigid 物理診斷，再獨立評估 SoftGym；不為趕出比較混用兩個 renderer。[MuJoCo cable 說明](https://mujoco.readthedocs.io/en/stable/modeling.html#composite-objects)、[官方 cable 範例](https://github.com/google-deepmind/mujoco/blob/main/model/plugin/elasticity/cable.xml)、[SoftGym 安裝條件](https://github.com/Xingyu-Lin/softgym#instructions-for-installation)

下載採明確 allowlist，先只取兩個 checkpoint、各自 Hydra config 和兩個 val episode。catalog 顯示兩個權重合計約 **0.615 GB**；四個 HDF5 合計約 **1.063 GB**，總計約 **1.68 GB**，不含環境與 cache。E1 擴至每 task 五個 val episode 時，HDF5 約 2.665 GB，加權重約 3.28 GB。這是遠端檔案大小加總，並未下載驗證內容；不下載整個 12.7 GB mini repo，也不沿用全量七權重下載 script。[checkpoint catalog](https://huggingface.co/yixuan1999/interactive-world-sim-checkpoints/tree/6705a00b8366d2399e41154c60bf6bb5c1e42a60)、[mini catalog](https://huggingface.co/datasets/yixuan1999/interactive-world-sim-min-data/tree/987c175bcc29ddd0f6e6e3096b2c20df300253b0)

## 4. 程式怎麼放，才不繼續增加混亂

目前 `scripts/` 頂層有 138 個 Python 檔，現有入口被歷史 jobs 與報告直接引用。採取**保留既有接口、把新工作集中在單一 package**的做法。下面是將來實作的目標結構；本次只建立此計畫。

```text
scripts/world_memory/                  # 新研究唯一程式區
  __init__.py
  __main__.py                         # 一個 CLI：prepare/replay/intervene/score/report
  data.py                             # source IDs、時間、actions、讀取權限
  iws.py                              # 唯一依賴 upstream IWS 的 adapter
  rollout.py                          # state、RNG、interventions、resume
  evaluate.py                         # WM metrics 與現有 tracking scorer 的橋接
  run.sbatch                          # 一個受 manifest 控制的 Slurm wrapper
  environment.yml                    # IWS 環境；實裝後補精確 lock
configs/world_memory/                 # 各批次資料選擇與條件
tests/world_memory/                   # 介面、因果時序、GT 隔離等有效性測試
docs/experiments/2026-10-27-world-memory/
  PLAN_zh_TW.md                        # 目前唯一正式文件
external/interactive_world_sim/       # 固定 upstream commit，本地忽略
checkpoints/iws/                      # 本地忽略
data/world_memory/<dataset_version>/  # 本地忽略
results/world_memory/<campaign>/<run_id>/
```

E3、E4 啟動時才新增 `sim.py`、`probes.py` 等真正需要的模組，不預先建立空框架。所有新實驗使用同一 CLI 和 manifest；不再建立 `run_idea_v2.py`、日期版 runner 或另一套 presentation pipeline。

| 既有程式 | 沿用方式 |
|---|---|
| `scripts/query_timeline.py` | 相同語義時重用 source-frame／query 恢復函式；WM 額外維護 action transition mapping。 |
| `scripts/metrics.py` | 維持原 `sparse-tapvid-first-v1` 的 visible GT、missing-as-failure 與 256-normalized PCK；它不評 hidden GT，新增 WM metric ID 處理隱藏狀態，不能偷改原分母。 |
| `scripts/public_gt_data.py` | 參照 fixed point IDs、source group、pixel-center 與 provenance 契約；其 mesh renderer 不當 physics simulator，不能由 mesh motion 反推 robot actions。 |
| `scripts/run_memory_campaign.py`、`run_public_gt_campaign.py` | 借鑑 exit code、future-perturbation、query/hash 檢查；不擴充舊 campaign 成 WM runner。 |
| 既有 tracker adapters／score_reference | 後續有需要才以原 CLI +標準 `predictions.npz/run.json` 接入；不把追蹤模型綁進 IWS 環境。 |

模型介面只需要 `encode(rgb)`、`step(history, conditioning, rng)`、`decode(latent, rng)`。ModelInput 不提供 evaluator GT、clean hidden image、未來觀測或 test labels。上游必要相容性修改必須另存 patch 與 hash；不得為了繞過錯誤靜默跳過 attention 或模型操作。

每個 run 保存 resolved config、episode/source IDs、input/checkpoint/code hashes、temporal protocol、prediction frame IDs、actual operation counts、seed/RNG state、硬體、precision、timing scope、exit code。完成標記必須在輸出形狀、hash 與評分均通過後寫入。Resume 比對**全部輸入與設定**，不能只因目錄或 `run.json` 存在就跳過；失敗 attempts 保留在各自目錄。

## 5. 實驗順序與第一批規模

以下樣本數與預算是**計畫上限／目標**。開跑前要產生具體 manifest，資料缺漏則報告實際 source 數，不用重複相同 episode 補 n。

| ID | 要跑什麼 | 初始規模 | 主要產物／往下走的條件 |
|---|---|---|---|
| E0 | Headless replay 與時間／操作驗收 | 2 tasks × 1 episode × 同 seed 重跑 2 次 = 4 runs，每次最多 64 新 steps | Parity report、timeline trace、正常影片、耗時／VRAM。全部工程 gate 通過才 E1。 |
| E1a | 原生 autoregressive rollout 的 history 長度 | 2 tasks × 5 mini val episodes × H={1,2,5,9} × 3 seeds = 120 branches | 每個 source 從相同 frame 0–31 prefix 的 state snapshot 分支，預測 32–95 共 64 steps；比較 RGB prediction 與 latent drift，不聲稱物理 memory。 |
| E1b | 固定 slot 數與 actions 的單步介入 | 2 tasks × 2 episodes × 3 seeds × 3 additional arms = 36 單步 branches | Older-slot replacement、同 slots 的匹配能量 perturbation、sham；baseline 共用 E1 的同 state forward。隔開 action history 變短的影響。 |
| E2 | Clean／遮擋 observation injection 的配對診斷 | 2 tasks × 2 episodes × 3 seeds × [1 clean + 2 mask locations × 3 L] = 84 branches | L={4,9,18}；object-region 與同面積 background control。屬改變推論流程的敏感度實驗。 |
| E3 | 有物理 GT 的共同 simulator 與基線 | 先 2 object types × 3 motion regimes × 2 seeds = 12 source groups 的工程 pilot | 狀態、ID、visibility、動作、paired rendering 全部正確；先 rope clean／occlusion-trained baseline，再擴 rigid。 |
| E4 | Frozen state probes 與無歷史對照 | E3 的 source-disjoint train/val/test；先 linear probe | 回答「資訊在哪裡、L>N 後是否仍可讀」，通過 readout calibration 才解讀負結果。 |
| E5 | 反事實 histories、state 交換與 encode/decode 介入 | 先 12 development pairs；正式從預留 sources 固定 40 pairs/object | 回答「歷史是否因果影響正確狀態」；同觀測、同 actions、同 noise，不能只是生成不同。 |
| E6 | Rigid／deformable 與 explicit-memory 延伸 | E3–E5 完成後另凍結 manifest | 先 matched occlusion penalty；只有發現可定位的瓶頸才實作一種 memory 方法。 |

第一輪重點是 **4 個 E0 replay、120 個 E1a branches、36 個 E1b 單步 branches、84 個 E2 branches**。E0 是工程重跑；E1/E2 共用 sources，不能把執行次數當獨立樣本數。先下載每 task 兩個 episode 完成 smoke，再擴到五個。

E0 固定 sampling seed=0；E1/E2 使用 seeds={0,1,2}，同 source 的條件配對同一 noise stream。Simulation 的 physical seed 與 model sampling/training seed 分開；預定 physical seed ranges 為 train 0–599、val 10000–10099、test 20000–20099，每個 object type 與 motion regime 的映射寫入 manifest。這些 split 驗證新配置／動態，不自動代表未見物體形狀的泛化。

### E0 必須過的驗收

1. **資料與 actions**：逐欄對照官方 dataset output；記錄 crop／resize matrix、RGB normalization、原始 timestamp、action frame 語義與 stride。若用 measured robot pose conditioning，報告為該條件下的 replay；不能冒充僅使用可預先提供的 commands。
2. **單步 parity**：同 model weights、有效 config、輸入 tensors 與 noise 下，薄 adapter 與官方核心 forward 相符。初始建議 FP32 最大誤差 `1e-5`，若 kernel 非決定性必須量測、記錄容差；不追求不同硬體間 bitwise 相等。
3. **時間／coverage**：每個請求的新 step 必須有恰好一個新 latent，不能重複上一影格假裝成功。記錄實際被讀取的歷史索引，驗證 N=9 的推導與初始化例外。
4. **因果性與資訊界線**：修改未來 RGB 不得影響 native replay prefix；修改未來 actions 不得影響其使用前的 prefix。Evaluator GT 改動不得改變推論結果。對 GT-injection protocol 則只允許當下已到達的觀測。
5. **RNG／操作**：dynamics 與 decoder 使用可恢復的分離 RNG streams；開關影片解碼不得改變 latent trajectory。紀錄 attention／dynamics call counts 與 checkpoint missing/unexpected keys；同輸入 sham intervention 必須等價。
6. **成本**：GPU warmup 後同步計時；分開 load、encode、dynamics、decode、寫檔與端到端。記錄 peak VRAM、batch=1、128×128、precision、每秒 model steps；影片播放 FPS 不當成 simulation step rate。

第一輪的 PyTorch／CUDA 容差與實際 context 必須在 development smoke 凍結；未通過時只修正 replay，不擴大到遮擋矩陣。

### E1 歷史依賴怎麼讀

E1a 真正截短 history 也會改變可讀的歷史 action slots，因此結果稱為「joint temporal-context stress test」。H=9 baseline 以實際 model slice 為準，確認與官方外層 10-buffer 路徑等價。H>9 不在 pretrained 直接掃描範圍。

E1b 固定 9 個 latent slots、全部 action slots、當前 latent、positional indices 與 noise，只改最舊四個 latent slots；replacement 用當前 latent 複製，matched perturbation 依 development latent norm 設定後凍結，sham 為自我替換。保存 intervention 前後差值與 normalization 規則。先做同一 state 的 one-step read comparison，再決定是否值得做多步 propagation，避免兩者混成同一機制解釋。

只有 observation-level GT 的 real mini 資料，第一輪報 PSNR、固定 ROI RGB error，環境可用時加 LPIPS；先提供全景與物體 ROI 配對影片。ROI 在介入前影格預先指定，不能根據模型失敗選取。生成圖上的 tracker 座標僅為輔助 readout；沒有獨立對應標註就不報 material accuracy。

### E2 遮擋究竟施加在哪裡

| Protocol | State 更新方式 | 結論範圍 |
|---|---|---|
| Native | 預測 latent 直接加入 history | 原生 open-loop IWS |
| Output-only | Native state；僅在輸出影像遮擋 | 下游感知對照；latent 應與 native 相同，作工程 invariant |
| Observed-clean | 先預測當前 step，再以已到達的 clean observation encoding 更新 history | 有觀測校正的診斷；不是 native IWS |
| Observed-occluded | 同上，但指定區間使用 masked observation | 與 observed-clean 配對的 missing-observation 敏感度 |
| Generated round-trip | `z -> decode -> encode -> history`，可另加 mask | E5 用於檢驗 carry information 是否經 RGB round-trip 消失；不與 observed-injection 混池 |

84 個 E2 branches 的 reference 是 observed-clean，兩種遮擋位置都使用相同 injection schedule。Native 另由 E1 提供背景參考，不能拿它與 observed-occluded 的差值直接稱為遮擋效應。

遮擋採半開區間 `[32,32+L)`，L=4、9、18，首次重現是 frame `32+L`；從共同 frame 0–31 prefix 開始預測 32–95，首批 sources 均須至少有 96 frames。固定矩形與填色在看模型輸出前由 development 影像決定；object/background 面積相同。若物體離開矩形，記錄實際覆蓋情況；這一批不宣稱「100% 物體遮擋」或完整 physical-state evaluation。

在 frame t，先用截至 t−1 的 state 與合法 action conditioning 產生 prediction，再評分，最後注入 frame t 的 observation。**第一次重現影格要在注入該影格前評分**；注入後的後續誤差另報，避免把重新看見答案當記憶成功。

E2 還做完全相同 masked observations/actions 的小型輸入等價檢查：全部 differing slots 被覆寫後，預測分布應一致。這是 protocol 的限制檢查，不能計為 forgetting discovery。公開 README 建議較少遮擋的 play data，故 pretrained stress failure 也需考慮 OOD。[官方 training tips](https://github.com/WangYixuan12/interactive_world_sim#empirical-tips-for-training)

## 6. 主要研究實驗 E3–E6

### E3 建立物理 GT，先排除動態本身不會預測

第一個 simulator 版本只有 rigid object 與 cable，固定相機／128×128 renderer、同一個簡單 gripper／pusher action interface。先驗收靜止、無新增接觸的移動、遮擋期間持續接觸三種情境。Cable 的無新增接觸移動可由遮擋前擾動後的自由運動形成，須實際驗證有足夠位移；不能用「robot moving」代替 object moving。

Rigid 保存 pose 與物體座標系中的固定 landmarks；cable 保存固定 element ID／局部座標或沿 material arc length 定義的採樣位置。中心線點是內部材料位置，不能直接用其深度測試宣告表面可見；2D visibility 必須明定對應的表面 marker，或另報中心線投影的可觀測性。RGB 不加只有 GT 才知道的 identity 色碼；texture cue 作另列條件。

每個物理 rollout 只模擬一次，再對同一串 states 產生 clean／occluded rendering。外部遮擋使用不參與接觸的固定幾何遮擋板或 observation compositor；其位置、開關時程和遮擋長度由事先規定的 schedule 決定，不追蹤物體 GT 移動。Physical-contact occluder 會改變 dynamics，須另立實驗，不能混進 paired occlusion penalty。

Occluder 的出現與移除要對模型可預測：新訓練集包含可見的遮擋板移動／預先宣告的 occluder control，clean/occluded 各條件的歷史／控制資訊預算明列。若直接以 schedule control 增加 action 維度，這是新 sim 設定，所有 matched 模型同樣使用；不能偷偷以外部後製「揭開」一張模型根本沒有生成的隱藏物體影像。GT clean image 僅供 evaluator。

訓練資料的預定起點為每個物件類型 **600 train／100 val／100 test source groups**、約 200 action steps/source；先產生 12-source 工程 pilot，再依 development 的重建／動態品質決定是否採用此規模。這不是經 power analysis 證明足夠的樣本數，也不是承諾用 12 條資料訓練可用 WM。同 source 的 camera、mask、duration、A/B counterfactual 和重新渲染版本全屬同 split；生成 seed ranges 與 source manifest 在模型選擇前固定。

先跑 rope 的兩個同架構基線：M-clean（clean 訓練）與 M-occ（包含遮擋的 matched 訓練）。使用相同來源、actions、樣本曝光數、optimizer updates、有效 context 與固定 AE；AE 的訓練只取 train sources，必須能重建兩種影像分布。Occlusion variants 以每 epoch 抽樣替換，而非單純增加資料量。兩模型是**觀測分布干預**，不作 memory 架構比較。

先 1 training seed 確認可學性；正式比較至少 3 training seeds，列出 seed 差異。Rope pilot 通過後才用相同資料量／schedule 訓練 rigid 版本。若全可見 moving sequences 還無法超過 last-seen／constant-velocity readout，先解決 dynamics 或資料問題，暫不把遮擋差值解釋為 memory bottleneck。

M-clean→clean、M-clean→occluded、M-occ→clean、M-occ→occluded 四格必須一起看：只有 M-clean 在遮擋失敗而 M-occ 正常，更支持分布不足；兩者全可見也失敗，支持一般 dynamics／representation 問題。

### E4 資訊是否仍可解碼

先訓練 linear/ridge probe，再視 development underfitting 決定是否補同一固定小 MLP。World model 全程 frozen，probe tuning／normalization 只用 train/val sources；test 不參與 feature、layer、epoch 或正則化選擇。Train probes 使用 train sources 的 encoded 與 generated features，並分開報 transfer，避免只在 encoded latents 訓練、到 generated latents 失敗就稱為遺忘。

| Readout／baseline | 用途 |
|---|---|
| 當前 occluded RGB 的 encoding | 無歷史影像對照；完全相同輸入不得辨別不同過去 |
| 當前生成 latent | 檢查 carry information 是否已進入最新 latent |
| 整個有效 history bank | 檢查資訊是否分布在多個 slots；報輸入維度／probe 容量，並補相近容量對照 |
| Action-only、time-conditioned prior | 排除固定動作或進度足以推測狀態；不提供 episode ID |
| Last-seen 與 constant velocity | 以同一 frozen visible-state readout 取得遮擋前狀態，作實用對照 |
| Last-seen GT／GT initialized dynamics | 僅作 privileged oracle ceiling，單獨列出 |
| Shuffled-label training control | 檢查記憶 source ID、錯誤 split 或評估 leakage |

Rigid 輸出位置與旋轉（如 sin/cos yaw）；rope 輸出固定 K=8 material locations，identity 與尺度定義全程不變。3D probe 只能在模擬器有獨立 3D GT 的資料上報告。

主要比較是 L>N 時，generated-state probe 相對無歷史基線的 normalized hidden-state error，以及第一次重現的 state error。Visible-state readout 先在未遮擋 validation 上通過校準；probe 陰性只能表示「這些 probe 未能讀出」，不能證明任何非線性資訊都不存在。Probe 陽性也不證明生成有使用資訊，接著需 E5。

### E5 資訊是否影響生成，以及如何傳遞

建立 A/B histories：遮擋前物體 state 不同，遮擋期間 RGB 與 action conditioning 完全相同，揭開後 GT 明確不同。A/B 在同一 source group，所有變體一起分割。先在 static case 完成識別性，再加入 hidden motion/contact；若 contact 造成 robot pose、shadow、exposed ends 洩漏差異，就不能稱為 identical-observation test。

觀測等價以輸入 tensor hash 驗證；需要近似而非完全相同的自然案例另列。兩個正確 history 必須預測各自的 GT；輸出彼此不同卻都錯，不是記憶成功。噪聲配對，同時報多個 sampling seeds 的平均，不用 best-of-N 當 primary。

1. **歷史必要性**：固定 recipient 當前 observation representation、actions、noise，只交換可讀的較舊 slots；以 self-swap 與相同數量／norm 的擾動對照，先做 one-step，再做獨立 propagation。
2. **Carry information**：在原始 visible slots 已退出後，對 generated state 做逐 slot 或最新 latent 的介入。當前 latent 交換與 older-history 交換分開報；前者不能被描述成「固定完整 current state」。所有作用只在具體介入範圍解釋。
3. **Latent 與 RGB 的差異**：native latent propagation 對照 decode→encode round-trip，保持可見畫面與 decoder noise 可比，再加相同 round-trip 的 clean control。若 probe／重現能力只在 round-trip 後下降，可支持資訊沒有被 RGB readout 保留；還需排除一般重建品質劣化。
4. **歷史救援**：保留一個預先指定、確實已觀測過的 pre-occlusion anchor，與同 slot 數的錯 episode anchor 比較。不得用未來 GT 挑選「最有幫助的幀」；這是額外保存策略，不宣稱原生模型具有該記憶。

交換後只產生不自然影像或任意變化、無法朝 donor 的正確 hidden state 改變時，結論是 intervention sensitivity／distribution shift，不能宣稱找到 object-memory module。Attention 圖僅供定位後續介入，不作因果證據。

### E6 何時才比較 rigid／deformable 或做新方法

先使用相同 K、物體尺度正規化、motion/contact/visibility 分層，計算各 type 內的 `ΔE(L)=E_occluded(L)−E_clean(L)`，再比較兩個 Δ。清楚保留 clean dynamics 難度和控制器差異。即使 rope Δ 較大，也先稱為指定場景下的遮擋代價；要聲稱需要更大 memory capacity，還要改變經 matched training 的 memory 容量並檢查交互作用，不能由 E1 pretrained truncation 得出。

只在 E4/E5 顯示資訊保存／使用瓶頸後，選一種最小方法，例如一個 persistent recurrent state。對照原 IWS、相近參數／FLOPs 的非持久模組、相同資料的 occlusion-trained baseline，固定 training updates、資料與 inference budget。若加入物理 state supervision，所有可比較基線都取得相同 supervision，並另列 supervision-only control。

也要檢查訓練的識別性：若兩個 training examples 的全部輸入視窗相同、揭開後 target 卻不同，短視窗 teacher forcing 本身就沒有唯一答案。這時需區分訓練視窗／supervision 的資訊限制與模型容量；persistent-memory 模型的訓練 unroll 必須跨越遮擋及重現，並提供 matched unroll／訓練成本對照。

Cloth self-occlusion、object-centric material memory、真實泛化與 `WM → tracker` 暫列後續。接 tracker 時，先在真實 simulator RGB 測該 frozen tracker 的誤差，再在生成 RGB 測整體管線；兩個 error 不能直接相減當 WM error。Online／offline 的 future access 分開報。

## 7. 資料契約、指標與統計

Simulator 資料分成 inference observation package 與 evaluator-only reference。可以沿用 HDF5 儲存，但 reader 回傳型別必須隔離 GT：

```text
inputs:    rgb_observed, commanded_actions, model_conditioning,
           source_frame_ids, timestamps, action_transition_ids, camera_transform
reference: clean_rgb, material_positions_3d, projected_points_2d,
           point_visibility, object_pose, contact_events, immutable_material_ids
manifest:  source_group, split, renderer/simulator version, physical seed,
           observation schedule, units, query/identity definition, file hashes
```

官方 real episodes 缺少的 reference 欄位標 `unavailable`，不可由 tracker 補成 GT。Simulator clean／occluded rendering 的 physics state hashes 必須相同；counterfactual A/B 則應不同，兩者不能混淆。

主要報告：

- **位置**：物體尺度正規化 EPE；rigid 另列 translation／rotation，rope 保留每個固定 material ID。Simulator hidden GT 與 visible GT 分開；2D 與 3D 不混用。
- **重現**：第一次重現影格及其後 5／15 steps，區分有無重新注入真實觀測。Recovery latency 只在 dense GT、有足夠連續可見區間時定義，例如連續 5 steps 正確；未恢復列 censored／failure。
- **身分**：有可辨識 competing IDs 才評 identity switch；不使用逐幀 nearest-neighbor／Hungarian matching 重新配對去掩蓋交換。Uniform surface 無法確定身分時另列 ambiguous。
- **Visibility／coverage**：位置與可見性各評各的。GT 可見而模型判 hidden 仍須評位置；缺失位置是失敗。IWS 沒有原生 point visibility head，未建立獨立 readout 時標 unavailable，不偽造 tracker visibility metric。
- **Missing**：PCK 缺失算 failure；EPE 同時報有限輸出的值與 coverage，主要 normalized error 可用預先固定的 clipped error（例如截於 1 個物體尺度，missing=1），禁止只報成功輸出的低 EPE。
- **成本**：每 step core time／端到端、VRAM、有效 context、decoder 次數與模型 calls。PSNR／LPIPS 為輔助，不替代 material identity。

Scale 用初始物體尺寸／rope rest length 等固定定義，不能每幀依預測調整。Pixel center、crop、resize、depth source、單位與精度均記錄。Simulator depth/pose 是獨立 reference；從模型估計 depth lift 得到的 3D 不另算 GT。

每個 source 先對 points／frames 平均，再做 source-level macro 與 paired cluster bootstrap；A/B pair、camera、mask variants、seeds 不增加獨立 n。Rigid／rope、real／sim 分開報。開發預設 bootstrap seed=0、2,000 次、95% interval；正式兩個 primary contrasts 若作顯著性主張，預先使用 family-adjusted 97.5% intervals，其餘 exploratory。

E4 primary 是 L=18 的 hidden-state readout 相對預先選定的最佳無歷史 baseline；E5 primary 是 L=18 首次重現的 correct-history 對 matched swapped-history 差值。L=4、9、36 與其他 layers／probes 為次要。預設最小有意義差值為 0.01 object-scale normalized EPE；若 development 校準需調整，必須在 test 開封前修改並留版本。Interval 跨零或未超實用門檻，結果記為未建立效應；不能用某個好看的影片推翻。

對長 L，GT dynamics 自身有不確定性時要保留 stochastic seeds 與分布誤差；相同世界／actions 下多次模型 sampling 不得被算成不同場景。Formal sample size 在 dev 的 source variance 與成本測量後凍結；目前 40 pairs／100 sources 是規劃目標，不是 power 保證。

## 8. 實際開始工作的批次與停止條件

| 工作批次 | 具體工作 | 驗收／停止條件 |
|---|---|---|
| A：建立邊界 | 實作單一 package、manifest validator、IWS 隔離環境、allowlist acquisition | 不動舊 CLI；hash 與有效 config 完整；dry-run 可列出所有 run 和輸出路徑。 |
| B：replay | E0；解析兩個 checkpoint、actions 與 source timeline | Parity／因果性／GT 隔離／operation checks 失敗就停在此層。 |
| C：小診斷 | E1a→E1b→E2；每一批結束才生成表與影片 | 報分布敏感度與失敗，不從 real mini 提出物理或 rigid-vs-rope 因果結論。 |
| D：GT 可行性 | MuJoCo 12-source pilot，固定 IDs、雙 rendering、seed、all-attempt collector | 若 cable plugin／headless／state replay 未通過，只推進已通過的 rigid 部分。 |
| E：研究主線 | E3 matched baseline→E4 probes→E5 counterfactual；先 rope | Clean dynamics／readout 不能用時，停止 memory 解釋；陰性結果也完整保存。 |
| F：擴展 | E6 rigid comparison；按機制證據選一種 memory 方法 | 不在資料與時間對齊尚未成立時擴大架構搜尋。 |

首輪採單 GPU、batch=1、128×128；E0 建議 wall limit 30 分鐘。E1/E2 合計先設 **4 GPU-hours 上限**，這是資源上限，不是已量測耗時預估。E0 後用每 step 實測成本、額外解碼與 I/O，乘 2 倍裕量估算；若超出上限，在批次評分前縮減 manifest 或分批，不根據結果挑 sources。Bootstrap、報告與影片整理盡量用 CPU。大型訓練不包含在此首輪上限。

Simulator 工程 spike 建議限制在 1–2 個工作日的投入，這是投入界線而非完成保證。E3 訓練先做單 seed 的短 development pilot 估算 memory／throughput；不要照論文硬體時數承諾本機訓練成本。正式 training 的資料量、steps、三個 seeds 與 GPU 預算要在 pilot 後另行凍結。

將來 CLI 的驗收範例（**目前尚未實作，不是可以立即執行的命令**）：

```sh
# 僅驗證資料／條件／run IDs，不提交 compute。
.venv-iws/bin/python -m scripts.world_memory prepare --config configs/world_memory/smoke.yaml --dry-run
# 在 Slurm allocation 中執行已凍結的 E0 manifest。
.venv-iws/bin/python -m scripts.world_memory replay --manifest results/world_memory/e0/manifest.json
# 同一個 CLI 執行介入、評分與產生報告。
.venv-iws/bin/python -m scripts.world_memory intervene --manifest results/world_memory/e1/manifest.json
.venv-iws/bin/python -m scripts.world_memory score --campaign results/world_memory/e1
.venv-iws/bin/python -m scripts.world_memory report --campaign results/world_memory/e1
```

必要驗證限於影響有效性的 invariant：action/target off-by-one、future observation isolation、query/material IDs、mask 不改物理 state、pixel transform、missing／hidden 分母、source split、RNG 與 resume hash。實作後在文件記載的 tracking 環境執行 `.venv/bin/python -m pytest -q tests`；IWS integration smoke 在隔離環境與 Slurm 執行，永不 collect `external/` tests。本次只有文件變更，未執行推論或測試 suite。

每批報告固定包含：完整 planned/completed/failed 數、per-source metrics、配對差值／CI、GT 與 prediction overlays、挑片規則、成本與失敗原因。結果留 `results/world_memory`；durable findings 放本 evidence directory，工作 logs 留 runbook。新 stream 必須在下載、安裝、評估或訓練前登記，完成後依 runbook protocol 歸檔。

## 9. 查核版本與目前交付

- 原始想法 SHA256：`d6a5f756880028319eeaaaf2bfc94c9e405b6895fd25f9a59b5a29857bf36173`。
- 本 repo HEAD：`d085690166e58796dda6f138439c1985c17fbda0`；查核時工作樹已有其他未提交改動，這不是乾淨 checkout 的實驗版本。
- IWS source commit：`3ba69b41d070d7a56e79c287da5b24a7d90742aa`。
- HF checkpoint repository revision：`6705a00b8366d2399e41154c60bf6bb5c1e42a60`；實際權重 SHA256 需下載後記錄。
- HF mini-data repository revision：`987c175bcc29ddd0f6e6e3096b2c20df300253b0`；實際 HDF5 SHA256 需下載後記錄。
- PushT config SHA256：`56ed49011460baa9af86f99bb238883774c8f4e39ff592d9b4c30ac0bb09f894`；Rope config SHA256：`d570adc2f4251701cfdd5e4d90616c4571cf937df0b757857ac2bc666c5a6d86`。
- 官方來源：[IWS paper v1](https://arxiv.org/html/2603.08546v1)、[IWS repository](https://github.com/WangYixuan12/interactive_world_sim)、[MuJoCo dataset card](https://huggingface.co/datasets/yixuan1999/interactive-world-sim-mujoco-data)。

本次交付是可執行研究規劃與程式整合邊界。下一個實作目標是 **批次 A/B：隔離的 headless replay、action／context trace、四次 E0 工程推論**。研究主線的第一個決定性結果則是 E4/E5：在有 GT 且資訊可識別的場合，區分「讀得到狀態」與「生成確實使用歷史」。
