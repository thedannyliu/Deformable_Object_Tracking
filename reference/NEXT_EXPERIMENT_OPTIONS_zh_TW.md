# 下一輪實驗選項與決策門檻

2026-10-13；全為提案，除了已授權的紋理×重複更新批次。現有數字見
[研究結果與洞見](RESEARCH_RESULTS_zh_TW.md)。本文件不啟動額外GPU工作。

最新研究順序：依使用者指示先完成[Memory文獻survey](MEMORY_TRACKING_SURVEY_zh_TW.md)，
再從下列選項選擇干預；原有優先標示是先前提案，不表示已啟動。
具體memory方案見[暫定診斷設計](MEMORY_AND_OBJECT_TRACKING_zh_TW.md)。

目前RoboTAP配對比較：Track-On-R PCK4 92.67%，相對DINOv3 Track-On2增加
5.36pp；校正VR的Track-On-R大位移PCK4仍只有1.43%。原四候選的VR大位移
聯集10.88%還沒有加入新完成的DINOv3-2/R，不能當六候選的上限。

## 已完成的授權批次（製作進度報告時更新）

12個新garment assets（6T-shirt、6trousers）、2tracker、uniform/texture ×
1/3相同影格更新，96/96次fresh推論與overlay評分已完成；另有12個development
新推論。原先本文件描述的是准备阶段，現以sealed completion更新。
主要two-tracker union moving PCK4的紋理效果+10.97pp，family-adjusted97.5%
CI[5.15,17.14]；重複更新−0.94pp，CI[−5.45,3.04]。
見[完整結果](../docs/experiments/2026-10-13-material-cues/RESULTS.md)與
[固定協定](../docs/experiments/2026-10-13-material-cues/PROTOCOL.md)。

它測人工材質線索及重複更新的效果，不測真正新增運動觀察的FPS效果。
原primary兩個對比與來源清單保持固定，不根據中途分數增樣本／改threshold。

## A. 六模型候選上限與選擇器錯誤分解（第一優先）

直接讀現有72來源的六個tracker輸出：AllTracker、CoTracker3 online、TAPNext++、
DINOv2 Track-On2、DINOv3 Track-On2、Track-On-R。無需重跑GPU。

- 比較四候選vs六候選的overall、moving與reappearance candidate union。
- 區分「全部位置都錯」「池內有正確位置但selector選錯」「位置正確但hidden」。
- 既有learned verifier仍以原四候選池比較；不把四候選selector與六候選oracle
  差距全歸因selector。不假設現有four-candidate adapter直接支援六輸入。
- 以相同GT、query、source時間點比較；聯集是GT-privileged離線診斷，不是部署方法。

決策：若六候選仍缺正確位置，優先B；若正確位置常已在同池內，優先D的verification。
成本低，CPU讀取與評分；不需要新增人工標註。

## B. DINOv3全局搜尋、尺度與精定位分解（候選方向首選）

以固定初始query和同一matcher比較DINOv2/v3、預先指定的兩種解析度、coarse候選
及局部refinement；記錄影像resize/padding與patch座標，不以CLS全局embedding定位。

- coarse patch包含GT的recall與精定位後recall@1/5/20分開報。
- coarse patch網格的量化誤差可能超過4px；不能將量化限制當descriptor失敗。
- 檢查NCC／NMS是否丟掉原本正確候選，4/8px門檻預先固定。
- 拆分descriptor-only、局部精定位、temporal/template context，而非一次換所有模組。

決策：coarse高、refined低→精定位；coarse也低→搜尋／外觀或材料上下文。
此為descriptor系統比較；不同pretraining／patch大小仍妨礙encoder-only因果主張。
成本中，GPU特徵可快取；development不需你額外標註。

[DINOv3官方實作](https://github.com/facebookresearch/dinov3)提供patch features和
dense/sparse matching範例；這是實作起點，不是已證明的材料恢復方法。

## C. 同位置的state／appearance重啟對照（機制方向首選）

以相同材料ID、anchor位置、query數與post-anchor評估窗，比較持續state、僅位置
修正、fresh state，以及保留初始template／重抽當前template。GT位置輸入一律標oracle。

先在有可干預state的causal adapter實作與驗證；部分tracker沒有現成API。
必須證明修正影響後續模型計算，不只是改一幀輸出或偷換query時刻。
若位置／appearance／state無法獨立控制，就明確記錄耦合，不能宣稱memory因果。

報anchor後5/15/30個exported frames的位置、visibility、持續成功／再失敗及右設限。
候選位置不同的兩次reset不能當純state對照。
成本中，需要adapter工程；公開GT不需新增標註，原六片只作development。

## D. 材料鄰接与安全記憶（最接近新方法的選項）

把「鄰接幫助產生新候選」與「同候選池內驗證身分」設為兩個獨立實驗。
比較無鄰接、image-neighborhood、RGB估計material-neighborhood，以及明確privileged的
GT topology oracle。保持query/support預算、candidate pool及計算預算可比較。

另外比較immutable initial template、滑動template、可靠度admission、多假設memory；
GT只事後量memory污染，不能拿來決定部署時是否收模板。若admission全部拒絕，
此輪没有實際memory干預，不能宣稱memory無效。

重點是self-contact／flip後是否仍維持原材料身分；若只增加「點在布上」或visible率，
驗收不通過。成本中到高，GT topology oracle可先界定潛在價值，再做可部署估計。

Memory／learned ranking已有[Track-On系列官方實作](https://github.com/gorkaydemir/track_on)；
材料關係必須提供額外證據，不能把加入graph/memory本身當novelty。

## E. 真實影格間隔與memory時間跨度（時間因素選項）

使用同一完整影片stride1/2/4，只在共同原始時間點評分，query固定同一物理起始幀。
不插值GT、不將降採樣後的array index當原始frame ID。

固定native memory與調整memory以近似保持source-time span分開；windowed tracker的
視野、stride、計算與歷史長度會一起改變，不簡化成純FPS／純memory效應。
它與當前repeat-image控制互補：repeat没有提供新動作觀察，stride改變觀察密度。
成本中，需要新推論但使用既有GT，不必新增人工標註。

## F. 真實cloth query與再出現驗證（外部有效性必做）

在RoboTAP先盲於prediction分類cloth／object／fixture／unknown角色，再凍結cloth
來源抽樣；若不夠，收新影片與GT，不把混合points說成cloth-only benchmark。
標註再出現與後續移動，分visible／occluded／out-of-frame／identity ambiguous。

材料正反面、同一材料點與相似角落需你／第二位標註者覆核，尤其接觸後分離。
不可只挑模型已知失敗片段作代表性benchmark；case study與source-level測試分開。
成本在資料與人工；它檢查合成紋理／無手VR的洞見是否能轉移到真實操作。

## 建議順序與共同驗收

已完成當前批次，接著先做A；A若顯示候選不足，做B。C可用development平行釐清
重啟機制。D在候選或oracle支持後進入方法實作，F為真實泛化的驗收；E適合優先
回答「時間間隔是否導致失追」，不以repeat單独結論替代。

參數在原六片／既有development選擇後凍結。現有test若用來挑方法只能是探索性；
新方法的確認性結論需新的source plan，不能反覆用已看過的分數調參。
獨立單位是source／asset-motion，報配對CI、missing、位置與visibility、成本及overlay。
數量只根據預先定義目標／來源變異與實測耗時選定，不一直加資料直到顯著。
