# E0–E6／原始想法：逐項驗收清單

2026-10-28。**整體仍未完成。**此清單對照[原計畫](PLAN_zh_TW.md)、[原始idea](../../idea_20261027.md)與[後來的A/B/C重設](REDESIGN_AND_VALID_CLAIMS_zh_TW.md)，區分工程完成、條件式診斷、正式科學驗收與尚未執行；不把新PushT展示或一次job完成替代整個研究。

**最新rope增量：**seed2 slots的1,100-case完整readback與兩個Slurm jobs均通過；55,700 scalar comparisons，最大差異1.12757e-17。全為新cases，累積dated＋incremental驗證為 **17,600／19,800**，尚有2,200未完成；下方先前census／增量敘述是歷史snapshot，未被刪除。[數值證據](e6_recovery_20261028/numeric_increment_v3/PUBLICATION_AUDIT.json)。最後rigid2 GRU／slots僅完成輸入核對，fresh capacity gate仍缺約7.38GiB，**沒有GPU提交**。[capacity receipt](e6_recovery_20261028/wave3/CAPACITY_AFTER_ROPE_AUDIT.json)。仍無合格clean WM／正式H3結果。

**新增完整 numeric readbacks：**rigid seed1 slots／rigid seed2 FF 各1,100 cases，已由 CPU jobs `6653356`／`6650899` 獨立重算通過，共120,400 scalar comparisons；最大差異 `2.7756e-17`，兩個producer／audit均 `COMPLETED 0:0`。只新增851＋947＝1,798個先前缺漏cases，累積 dated＋incremental驗證紀錄為 **16,500／19,800**；沒有重新驗證所有舊arrays，也不是H3或clean-quality admission。下方原census表維持其歷史內容。[Slots完整增量證據](e6_recovery_20261028/numeric_increment_v1/PUBLICATION_AUDIT.json)・[FF完整增量證據](e6_recovery_20261028/numeric_increment_v2/PUBLICATION_AUDIT.json)。Rope seed2 slots已在H200 job `6653695`續跑，CPU `6653696`等待afterok，尚不增加驗證數。

## 1. 本次新增了哪些可靠證據？

- Held-out參考技術QA：[完整200test來源凍結規則驗證](LEGACY_HELDOUT_REFERENCE_QA_zh_TW.md)沿用validation的同一幾何／ray／eligibility公式與門檻，40,000幀／320,000-ray pairs通過，1,800個條件獨立重算；無model predictions讀取或調參。L18有eligible點的rigid來源49→100／100、rope30→41／100，rope contact仍0／33。這補上候選reference在舊test資料域的技術驗證，不是新test模型表現，也尚未正式採用新GT或重新評分。

- 完整validation參考QA：[200來源幾何與eligibility核對](LEGACY_VALIDATION_REFERENCE_QA_zh_TW.md)沿用六來源凍結公式與門檻；40,000幀／320,000-ray pairs通過，全部1,800個source×L分母獨立重算。L18有eligible點的rigid來源45→100／100、rope35→42／100；rope contact仍0／33。未採用新GT／重新評分或訓練，E3 baseline品質、正式H2/H3仍未完成。

- Legacy 參考適用性：[六來源 geometry phase／eligibility](LEGACY_REFERENCE_ALIGNMENT_zh_TW.md)把保存 qpos 與 render geometry 的 5 ms 階段差分開，1,200 幀座標與9,600 rays核對通過；L18部分rigid分母改變，未重新評分或採用新GT。這是既有參考的診斷，不取代正式E4–E6結果。

- 自然 visibility：[30,720-ray 幾何核對與 MSAA 因果控制](NATURAL_VISIBILITY_CALIBRATION_zh_TW.md)定位 rigid confidence gate 的取樣偏差；96 個 4× 重播深度值與原資料完全相同，關閉 MSAA 後 pixel-center residual 降至微米量級。未改 canonical GT／原 FAIL，visibility 分層與 eligibility 尚需校準。

- 官方實拍PushT：clean／partial／full六組完成、所有pretrained參數與buffers不變、八支影片獨立解碼；這是合成P1影像干預，非自然物理橋或memory結論。
- 自然codec：原fit3000steps確實完成；32case分數與影片、2560張encoder latents獨立核對。發現原藍色readout把板子當繩子，GT自己IoU約0.03；因此更正先前品質失敗的解讀。Decoder適配的可見RGB重建有改善，但尚未驗收native dynamics。
- Rigid V7：固定ID／狀態／投影／depth與像素遮擋可重算，但原return gate仍FAIL，只有7／6／8frames。敏感度診斷不能事後變更原判定。
- Legacy E6：重新核對18個fit checkpoint/status/stage hashes與step-loss紀錄；重新盤點forecast completion manifests及scores hashes。**未重新讀取大型prediction arrays的全部hash／數值**，不能把這次盤點稱為新的完整預測驗證。
- Cloth A／B：[來源可辨識性核對](CLOTH_IDENTIFIABILITY_zh_TW.md)驗證H9在f136–152輸入相同、hidden材料不同；首次露出只有1pixel差異，原qualified reappearance已讀到區分兩世界的新影像。補足endpoint限制，但沒有完成learned-model反事實測試。

## 2. E0–E6各自到哪裡？

| 項目 | 目前證據 | 正確的完成範圍 | 尚缺什麼？ |
|---|---|---|---|
| E0 | 兩任務各兩次64step replay；時間/FK、upstream parity、RNG、完整model操作核對 | 已完成被測介面的工程驗收 | 不等於物理記憶正確或新環境泛化 |
| E1a／b | 120 history branches＋36 fixed-slot branches已獨立核對 | 已完成官方real-data context／擾動診斷 | E1a同時截短action context；E1b只做單步，未取代自然遮擋長期A |
| E2 | 84 injection branches；另有官方PushT partial/full補測 | 已完成指定P1/OOD診斷 | 未訓練過遮擋的模型不能直接拿來識別memory失敗 |
| E3 | 舊sim physics與GT；完整200val＋200test來源geometry／eligibility QA；自然rope三來源；cloth三配對；rigid V7負結果與visibility／MSAA校準 | 部分GT與資料工程可重現，已定位confidence proxy問題；舊val／test資料域的凍結規則技術診斷通過 | 新版本visibility reference正式採用／重新評分政策、正式rigid return條件、品質驗收、合格clean native WM仍缺 |
| E4 | 兩類E4val/test及E5主要readback；100test sources/kind、3training seeds的H1條件式負結果 | 舊固定readout／模型／budget的數值診斷完成 | 尚非已驗收自然遮擋WM上的hidden-state retention結論 |
| E5 | 舊40pairs/object的交換／sham／donor readback；cloth GT matched-current-observation驗收 | 舊介入數值與新GT場景分開成立 | 沒有learned cloth WM的正確／交換history預測與semantic rescue比較 |
| E6 | 18個簡化FF／GRU／slots fits；新增三組各1,100-case readback；含rope2 slots完整驗收 | Fit artifacts完整；累積dated＋incremental數值驗證17,600／19,800，未全體重新驗證 | 最後2,200 cases未提交（capacity gate缺約7.38GiB）；合格baseline與正式H2/H3仍缺 |

E0–E2的權重／data-domain／時間介面是官方實拍線。E3後的舊model是自建資料上的IWS架構及適配／scratch dynamics，不能一律標成「官方pretrained結果」。不同task模型的RGB誤差不能驗證deformable比rigid更需要memory。

## 3. 原始idea與後續A/B/C不能漏掉

| 要求 | 目前狀態 | 正式結果需具備的證據 |
|---|---|---|
| 原H1：hidden state仍可讀 | 舊probe有條件式負結果 | 合格WM、獨立物理GT、校準readout、無歷史與privileged controls、來源分隔 |
| 原H2：deformable memory需求更高 | 未成立 | 同engine／camera／actions／compute／難度與visible/hidden/reappearance可比，paired occlusion penalties |
| 原H3：explicit memory改善 | 未完成 | 完整E6、matched capacity/supervision/compute、跨source結果及baseline品質通過 |
| A：full／short／corrupted／pre-occlusion history | 尚未在自然場景正式四條件完成 | 相同initial state/actions/physical與sampling seed，只改history admission；保留舊資訊的介面明確 |
| B：left-over-right／right-over-left fold | 3paired GT與不同H視窗可辨識性已核對 | Learned model各自預測、交換memory、sham及donor一致性；分開hidden／首次露出／重新讀到區分影像後的恢復 |
| C：recurrent／object-centric memory | 簡化FF/GRU/slots已有fits；完整p/v/f/c仍是候選 | 先識別memory瓶頸，再比較持久狀態更新、可得的visibility/confidence及公平控制 |
| 靜止／hidden motion／hidden contact／self-occlusion | 有部分舊regimes／GT，不是完整WM factorial | 檢查真實位移／contact／形變與可見性，不能只用資料夾叫contact就當通過 |
| L=0/5/10/20/40、partial/full比例 | Legacy E6預定長度涵蓋但未跑完；PushT已有合成partial/full | 完整source×condition、真實coverage分母、P1/native/P2分開；不能拿workspace比例當object coverage |
| WM→tracker、跨task／相機transfer | 原secondary依賴尚未滿足 | 同GT query與時序、actual-RGB control、online/offline future access、task/source分組；camera不當獨立物理來源 |

注意：P1每幀用真實觀測覆寫bank，九張遮擋影像寫滿後，遮擋前資訊會被介面移除；native generated latents則可能透過遞迴保留更早資訊。兩者不能混稱同一種memory測試。新PushT f64移除黑塊也沒提前通知模型，必須另看f65讀過乾淨RGB64後的預測。

## 4. E6現在到底缺多少？

下面是本次實際filesystem盤點，val每group預期200cases、test900cases；一個case是source×length，並非一個獨立scene。不同methods／training seeds共用物理sources。所有score JSON hash與其completion record符合；prediction NPZ僅確認存在且非空，沒有把未重算的arrays當作新驗證。

| Kind | Training seed | Method | Val present/200 | Test present/900 | Missing/1100 |
|---|---:|---|---:|---:|---:|
| rigid | 0 | ff | 200 | 900 | 0 |
| rigid | 0 | gru | 200 | 900 | 0 |
| rigid | 0 | slots | 200 | 900 | 0 |
| rigid | 1 | ff | 200 | 900 | 0 |
| rigid | 1 | gru | 200 | 900 | 0 |
| rigid | 1 | slots | 200 | 49 | 851 |
| rigid | 2 | ff | 153 | 0 | 947 |
| rigid | 2 | gru | 0 | 0 | 1100 |
| rigid | 2 | slots | 0 | 0 | 1100 |
| rope | 0 | ff | 200 | 900 | 0 |
| rope | 0 | gru | 200 | 900 | 0 |
| rope | 0 | slots | 200 | 900 | 0 |
| rope | 1 | ff | 200 | 900 | 0 |
| rope | 1 | gru | 200 | 900 | 0 |
| rope | 1 | slots | 200 | 900 | 0 |
| rope | 2 | ff | 200 | 900 | 0 |
| rope | 2 | gru | 200 | 900 | 0 |
| rope | 2 | slots | 0 | 0 | 1100 |

總數14,702／19,800；尚缺5,098。這與前次已公開的dated snapshot相符，不代表其餘cases已在背景跑完。**此 census 盤點當時**沒有這批 experiment GPU 工作在執行；後續 [10/28 的兩組續跑](E6_RECOVERY_20261028_zh_TW.md)已開始，完成數待獨立 readback 後再更新，不能將這張歷史表視為即時進度。

18個fits各有2000step及64個independent training sources。部分fit位於最終FAILED的multi-phase Slurm pipeline中：單個fit有完成phase、weights與loss trace，**不把外層FAILED job寫成COMPLETED**。本次報告保留實際parent accounting全文。若要判定全部forecast完成，仍須對剩餘cases及原arrays／scores／reference做完整獨立數值核對。

**後續 metadata 觀測：**[合併 inventory V1](e6_recovery_20261028/inventory_v1/report.json)在逐案掃描期間讀到 14,934 個唯一 cases，4,866 missing，402 個重複連結已排除；不等於全量 array／numeric 認證或即時 counter，亦未完成 E6。原表及 census 保留其歷史日期與 scope。

[本次census JSON](acceptance_20261028/legacy_memory_census.json)・[先前18fits完整稽核](E6_TRAINING_COMPLETION.json)・[先前incremental numerical audits](E6_RECOVERY_AUDITS.json)。三者的驗證scope不同。

## 5. 哪些既有結論仍有效？

1. E0工程parity、時間／actions、RNG與實際模型執行；E1的joint-context敏感度；E2與PushT的匹配RGB輸入干預。它們沒有使用這個灰藍板子的object-readout品質gate。
2. 舊E4／E5在固定model/probe與資料上的數值負結果、sham／swap一致性與source/hash核對；限制依舊，不能從中宣稱所有latent decoder都讀不出hidden state。
3. Rope／cloth的GT geometry及RGB匹配檢查不會因color readout錯誤自動消失；其visibility仍限於聲明的raster/depth定義，不能冒充獨立visibility oracle。
4. 本次decoder-only適配改善可見RGB重建、encoder／image normalizer不變，這是正面但範圍有限的證據。它沒有更新或驗收dynamics。

需要撤回的是：用未校準的藍色IoU方向宣稱適配讓rope重建更差；也不能把artifact數值核對正確當成metric科學效度通過。

## 6. 目前安全的下一步

先整理這些已完成結果與失敗、校準quality／visibility的量測，再決定新baseline。新from-scratch訓練已完成[survey](IWS_FROM_SCRATCH_SURVEY_zh_TW.md)，依你的要求等待確認；目前未啟動該線的下載、安裝、資料收集、訓練或W&B上傳。

既有資料仍可繼續做獨立GT／ray visibility診斷與legacy artifact審核；任何修訂reference須另存版本並保留固定material IDs／原始資料。未經你確認，不會藉由新survey繼續開一條訓練線。E0–E6整體goal維持未完成，不縮成已跑完的子集。

[機器可讀逐項需求與evidence hashes](acceptance_20261028/requirements.json)・[自然codec完整更正](NATURAL_CODEC_VALIDATION_zh_TW.md)・[Rigid V7收尾](NATURAL_RIGID_V7_CLOSURE_zh_TW.md)。
