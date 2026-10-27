# 實驗重設與仍有效的結論

2026-10-27。回應使用者對兩類生成品質、pretrained weights、自然遮擋與原始A／B／C設計的質疑。這是修正後的研究協定，不宣稱以下新實驗已執行。原E0–E6與延伸需求仍須逐項完成或以明確失敗驗收記錄；不能把這份規劃當作完成。

## 真正要回答的問題

當目前看見的畫面不足以辨認物體狀態，模型是否保留並使用遮擋前資訊，持續預測同一組材料點與物理形狀，並在物體重新出現前做出各自正確的預測？

主時間線：可見歷史→環境幾何造成的自然遮擋→隱藏狀態預測→自然重現。比較同一場景、動作、物理seed與sampling noise，只改歷史／memory條件。圖片看起來不同、attention改變、完整執行程式與記憶有效是不同層次的證據。

## 先前設計實際測了什麼，以及為何不足

1. E0–E2用完整官方pretrained IWS及其官方真實資料。E3以後改為自建MuJoCo資料：官方AE適配500updates，dynamics從隨機初始化訓練3000updates。兩支`WM native`影片只表示未加入E6 memory，未充分標明與官方pretrained的區別。
2. 影像與動作domain改變確實需要適配，但不等於必須放棄pretrained dynamics。已對照checkpoint的214個dynamics tensor keys，只有action input weight尺寸由64×8變64×7；這僅證明大部分形狀相容，不證明action語義、normalization或適配後encoder的latent座標相容。後續需實際驗證轉移，不直接宣稱保留權重就會成功。
3. 原來的physics gate檢查有限值／物理邊界，AE gate檢查單張重建；未充分驗收乾淨的長期互動、形狀與工具維持。Rigid某些狀態讀出勝過簡單控制，也不能替代生成品質驗收。使用者指出兩類L0均失敗，因此不能把有遮擋時的失敗歸因於memory。
4. Rope舊test20002在31→50平均只移動0.491pixel，遮擋內僅兩個action steps有接觸，形變也微弱；last-seen很強並不意外。這個例子不能代表持續hidden manipulation。它保留為失敗診斷，不用來調參後重用為untouched test。
5. 灰幕是合成ROI，且P2把已知occluder bit當action輸入；31後沒有再接收實際RGB。取消bit時的生成，不等於實際看到重現物體後的校正。M-occ確實訓練過相同灰幕，但10frame training clips不跨完整18／40步遮擋加重現，不能因此排除長期generated-state OOD或目標可識別性問題。
6. Probe是固定8點的監督式狀態回歸；pooling與讀出器都可能限制可讀性。它的失敗不是任何latent decoder都不可能成功的證明。現有slots也不是完整p/v/f/c material-state memory。一次anchor插回不等於持續保留歷史；一般cloth左右fold pilots也不是matched counterfactual。

## 修正後的執行順序與驗收

### 0：先驗收基線，才進行記憶歸因

保留官方pretrained在官方原場景的baseline，重用E0–E2已核對的action／相機／時間介面，提供GT與原生生成對照。這條線沒有獨立3D材料點GT，不能拿它證明3D state accuracy，也不能把新場景的失敗當成官方模型的能力結論。

有精確物理GT的受控場景另走適配線：保留相容pretrained dynamics並適配action介面／fine-tune，與相同資料、AE、步數／compute條件的scratch control比較。記錄實際轉移與重設的keys、normalizer、latent-coordinate變化；不將不同初始化與encoder變動混為單一memory效應。先在development選訓練與介面，凍結後用新的validation／test驗收。

當前foundation診斷先固定val最低seed的static／moving／contact三來源、兩類模型，分AE當前影像重建、teacher-forced前9真實影像的一步預測、原生open-loop。前兩種是privileged controls。完整協定見[FOUNDATION_PROTOCOL](FOUNDATION_PROTOCOL_zh_TW.md)。若AE不合格先修codec；AE合理但一步差先修dynamics／資料；一步較合理、open-loop差則處理閉迴路分布與誤差累積。原因可並存。

通過條件必須在新held-out輸出前固定：有實際運動的資料分層上，乾淨預測保留工具與物體、位置／形狀與action consequence合理，並勝過對應last-seen／constant-velocity控制；不能只用全畫面MSE或靜態場景過關。數值門檻由development可觀測性與source variance決定，不能看test後調成剛好通過。若失敗就保存原因並修復，沒有memory方法擴展的放行資格。

### 1：建立真正的自然遮擋與非平凡GT

主設計優先使用固定3D視線遮擋物，讓物體在相同actions下移入後方並移出；遮擋物從起始影像就存在，不用突然塗灰或另加「遮擋開／關」bit。若採移動遮擋物，必須聲明其控制／未來軌跡資訊對所有方法是否相同，不能讓模型猜未提供的外生控制。

遮擋物若僅供視覺，禁用其物理碰撞，paired clean camera render與occluded render必須使用相同物理軌跡；若研究碰撞則另立物理條件。以renderer segmentation／depth或mesh rays量測實際物體與query可見性，分可見、partial、full、reappearance。名義ROI比例不作為實際遮擋比例。

資料包含static control、持續平移、遮擋內接觸／形變；Rope與cloth必須有可觀測且非平凡的材料狀態變化。先做development有效性pilot，保存所有失敗；新正式splits按source分離，不沿用已檢視的舊test作調參驗收。

### 2：Experiment A — 相同場景的history ablation

| 條件 | 正式操作 | 主要問題 |
|---|---|---|
| Full | 相同模型可用的完整歷史／原生狀態 | 基線能做什麼？完整不代表無限歷史 |
| Short | 限制歷史長度，匹配動作資訊，另控制截短造成的OOD | 需要多少可用過去？ |
| Corrupted | 固定current／actions／noise，擾動指定較舊history；加sham與等norm控制 | 預測是否依賴過去、是否依賴其正確內容？ |
| Persistent pre-occlusion | 在遮擋前選定可觀測anchor，整段遮擋持續可讀；加錯誤anchor及等容量控制 | 舊資訊能否改善隱藏狀態與重現預測？ |

這四個條件須在相同自然場景正式做完。舊E1/E5只涵蓋部分概念，不算完整覆蓋。若只在推論時截短造成超出訓練支持，須標為stress test；matched-training比較另列，不能稱為純容量結論。

### 3：Experiment B — cloth左右摺疊反事實

建立同一套物理、材料IDs、相機與後續動作的A/B pair：遮擋前left-over-right與right-over-left，遮擋中可見觀測相同或達事前凍結的相似容差，但hidden configurations可區分；使用相同動作揭露。

先驗收GT的差異、遮擋影像／動作匹配與無背景／工具洩漏。比較正常history、A/B history或persistent memory交換、sham、錯誤anchor與一般擾動。主要看各自預測是否符合各自GT，以及交換是否朝對應donor狀態改變；只變不同或只變差，不是語義記憶的因果證據。若GT兩個fold本來就被後續動作展成相同狀態，該時間點不具鑑別力，應事前以GT-only開發檢查。

### 4：Experiment C — 在已識別瓶頸後比較memory

比較IWS baseline、匹配supervision／容量的FF control、persistent GRU或SSM、顯式material-state memory。後者候選state為每點位置p、速度v、feature f、visibility／confidence c；可見時由觀測更新，被遮擋時由action-conditioned dynamics傳遞。推論更新不得讀GT visibility或GT位置；visibility/confidence須由可取得的觀測／預測估計。

共同train data／標籤／context與可見性更新protocol，報參數、實際推論時間、VRAM及額外資訊預算。記憶機制可讀較早資訊是介入本身，不能隱藏成compute完全相同；加入等容量／等supervision控制以釐清效果。舊18fits是簡化FF／GRU／slots，不能當完整material-state方法已完成。

### 5：評分與可主張的範圍

明確分open-loop forecasting與有新相機觀測到達的online updating。重現第一幀在注入該幀實際RGB之前評分；看到重現影像後的修復能力另列。若online baseline把所有history直接換成相同遮擋觀測，超出窗口後資訊相同是介面造成的限制，不把它包裝成模型忘記的新發現。

固定材料身份3D EPE／PCK、hidden interval與reappearance分開；缺失預測算失敗，可見性另評。形狀／pairwise幾何作補充，不能替代identity。RGB／object／tool維持作基本有效性檢查；source為統計單位，training／sampling seeds先在source內平均。影片固定來源選擇，包含失敗，與量化表一起交付。

## 哪些既有結論不受影響

| 既有證據 | 仍成立的最窄結論 | 不能延伸成什麼 |
|---|---|---|
| E0官方checkpoint replay／RNG／時間／attention核對 | 在已驗收介面中確實執行官方模型，沒有相關被測工程錯誤 | 官方模型一定有正確物理記憶 |
| E1官方資料H1／2／5／9，120branches | 此development子集較長聯合影像／action context改善平均RGB預測 | 已隔離純visual memory、自然遮擋能力或matched-trained容量效應 |
| E1b／E2介入與P0不變性 | 寫入歷史、擾動歷史與只遮輸出是不同操作；已核對的sham／輸出不變性仍有效 | 任意擾動敏感度就是正確physical-memory機制 |
| E4獨立重算／H1負結果 | 目前固定checkpoint、讀出器與budget，bank不勝所選控制 | 訓練良好的IWS沒有hidden-state資訊，或任何probe都無法讀出 |
| E5逐值sham／full-swap與負結果 | 操作與保存的數字可重現；目前設定未顯示有用semantic rescue | 已排除更強模型、自然遮擋或完整cloth counterfactual的記憶能力 |
| GT弱運動、生成失敗、quota中斷 | 這些失敗／工程事件是實際記錄，須保留 | 物理數值穩定就代表有足夠互動，或作業完成就是研究完成 |
| 18個memory fits、容量與H200成本 | 指定實作確實訓練、成本在指定scope可重現 | E6全評估完成或完整object memory有效 |

目前沒有成立、因此不能保留為結論的主張：IWS的失敗由memory capacity造成、deformable普遍比rigid更需要memory、已排除OOD、完整p/v/f/c memory有改善、自然partial/full或cloth左右fold反事實已被驗證。

證據入口：[實驗文件](EXPERIMENTS_zh_TW.md)、[H1獨立重算](H1_AUDITED_RESULTS_zh_TW.md)、[有效性檢討](RESEARCH_VALIDITY_REVIEW_zh_TW.md)、[E1結果](E1_RESULTS.md)、[E2結果](E2_RESULTS.md)。
