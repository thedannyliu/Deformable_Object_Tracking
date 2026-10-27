# 補充實驗執行前協定 v2

2026-10-27。這份協定在主E4／E5暫定結果已知後整理，但在以下補充實驗正式執行前凍結；它不改寫已凍結的主H1／H2／H3、模型或test選擇。補充family中的Holm校正不使它變成整個研究開始前預註冊的confirmatory實驗。負結果與失敗同樣保留。

## 已提交的主E6工程測量

`profile-cost`固定每類最小numeric validation moving source、training seed0、L18、sampling0；Native-bank／FF／GRU／slots各1次warmup、3次固定噪聲重複。同一作業內使用同一GPU，保留adapter的GPU名稱、checkpoint／readout／source／code hashes。每次prediction hash須完全相同，native與memory operation counts須符合實際完整運算。

報告同步core forecast（包含prefix/burn-in）、decoder、CPU readout、總推論時間與resident／peakallocated／peakreservedVRAM；載入、input preparation、寫檔與GT評分另列。三次時間測量不是三個獨立source。最初排隊6628192／6628193取消後，以凍結`cost_diagnostics_code_v1`在steps6626706.4／.5完成；量測與hash／operation核對已通過，見[E6_COST_PROFILES](E6_COST_PROFILES.json)。

## 固定材料點與重現窗

`trajectory-metrics`只讀已保存的generated-state／memory predictions，不重訓模型。100個test sources/kind、3training seeds、全部9個L；source內先平均training seeds。額外報每個固定ID的EPE、PCK、coverage與pair-distance error。Pair-distance只量geometry，不能代替材料身分。

First-unmasked15是32+L起的15步；L0是從32開始的對照窗，沒有真實重現事件。連續5步正確採3D PCK@0.05，須有15步連續known／clean-visible GT才符合額外event analysis的eligibility；搜索start offset0–10。失敗保留、restricted delay right-censor於10，同報eligibility與成功比例。主位置評分不受這個eligibility限制。Native forecast沒有重新取得真實RGB，所以不是sensor-recovery latency。

## 原始想法的補充控制

- E5：40獨立A/B pairs/kind；兩個worlds、3training seeds及sampling0/1/2在pair內平均。保留主sampling0 L0／L40，新增其餘7個L×sampling cells/model/training-condition。補充family為L18 swap-old8 minus native、first-unmasked5，跨2kind×2training-condition做Holm。另報單步50、介入後5步、72–95、donor-relative margin及right-minus-wrong anchor。
- 新增latest-only swap與old8隨機符號matched perturbation，均不改actions／slots／sampling noise。後者保留donor delta的element magnitudes及support，以獨立CPU RNG隨機翻轉符號，per-slot L2誤差須<0.005；它不是「抹掉所有donor資訊」的證明。這兩個新控制屬secondary mechanism diagnostics。
- Ratio：每類固定前20test sources，2training conditions、L0 baseline及4ratios×4lengths，共680cases/kind。P1先預測當前frame，再注入當前RGB；frame50的未遮擋觀測最早影響51。名義workspace比例與實際GT object-pixel coverage分開報。
- Tracker：每類20sources×2trackers×8conditions=320cases。8條件是actual RGB、output-masked actual RGB、WM_L0、output-masked WM_L0、WM_L18及FF／GRU／slots L18。新增的WM_L0 output mask只改保存影片的32–49，不改world-model latent。每次推論前記錄uint8 RGB C-order SHA並核對推論未改動input。初始query只用frame31的visible／known固定材料點，score32–95。
- Tracker另報frame50起5／15步PCK4、covered-point PCK4、coverage、visibility accuracy與5步連續準確的censored final-track statistic。位置不以predicted visibility篩選。Offline／online-window的future access保留，不能把最終軌跡的閾值時間稱為即時availability。Actual-RGB control與generated-video arms的資訊來源不同。
- Released-task sensitivity：3個任務／相機，各5sources×3sampling seeds×4conditions=60cases，另報50–64的RGB MSE；同一物理source的相機不增加獨立n。每個任務使用自己的released checkpoint，非未見任務zero-shot證據。
- Cloth：128train／40val／40test，3regimes，共208sources。8個固定非角點是5個edge＋3個interior；[metadata correction](CLOTH_QUERY_METADATA_CORRECTION.json)只改文字，AST核對物理／RNG／點ID不變。原planned manifest保留，正式生成使用獨立命名的corrected manifest，尚無formal source已生成。自己的codec／dynamics／memory cohort保持獨立，不混成rigid/rope主H2。

## 驗收與容量

所有saved predictions都核對artifact hashes、source／query／frame identity，並獨立重算位置／影像／visibility與event statistics。一般summary仍要求完整source集合；條件式event summary另列total sources與sources with value，沒有eligible cases時是missing而非零誤差。

主cohort獨立驗收及兩類E6成本測量通過後，才可提交延伸；仍須有足夠儲存預留。現有dispatcher更新為40experiment jobs＋watch／collector，但這是工作定義，沒有重新提交整張graph。保持scratch至少8GiB餘額；不以縮減條件、刪除原始證據或填滿home解決容量。

設定：[secondary.json](../../../configs/world_memory/secondary.json)、[counterfactual_supplement.json](../../../configs/world_memory/counterfactual_supplement.json)、[cloth_pipeline.json](../../../configs/world_memory/cloth_pipeline.json)。程式：[submission.py](../../../scripts/world_memory/submission.py)、[secondary.py](../../../scripts/world_memory/secondary.py)、[secondary_audit.py](../../../scripts/world_memory/secondary_audit.py)、[secondary_report.py](../../../scripts/world_memory/secondary_report.py)。
