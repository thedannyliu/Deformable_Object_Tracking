# 五項優先性質與 general tracker 整合提案

2026-09-23。研究判斷／未執行提案。延續 [47 項性質與證據地圖](Deformable_Tracking_Properties_Evidence_zh_TW.md)，以下按材料身分的潛在收益、現有證據與整合成本排序，不是經實驗確定的效果排名。主要適用無撕裂的繩／布；不能直接推廣至塑性食材或改變材料連接的操作。

| 排名 | 性質 | 整合方式 | 證據與限制 |
|---|---|---|---|
| 1 | 材料鄰接關係持續存在 | 建立並維持 material graph，沿圖傳遞可靠 correspondence；避免摺疊後每幀重建跨層 3D kNN | TrackDeform3D edge ablation 支持整個固定圖 regularizer；尚未隔離「正確拓樸」本身的收益 |
| 2 | 局部外觀身分與不對稱錨點 | 保留初始 patch 及可靠歷史模板，以外觀匹配修正位置，透過圖帶動低紋理區域 | 表面距離小但切向殘差大，提供研究動機；沒有驗證加入模板／錨點的效果 |
| 3 | 可見表面與被遮住材料點不同；深度有效性不均 | 分開估 2D correspondence 與 depth confidence；只有可信、可見且層次相容時使用 surface depth | 有深度初始化、重採樣與 coverage 的介入證據；多層／遮擋 gating 尚未驗證 |
| 4 | 彎曲與拉伸是不同自由度 | 小尺度局部 strain regularization，容許彎曲；低可信、強曲率區放鬆約束，對伸縮布保留有限 strain | edge ablation 是部分動機；未測彎曲／拉伸分離或真實材質參數。與第 1 項不可重複算成兩個獨立證據 |
| 5 | 短時間運動及材料身分通常連續 | 跨幀維持 identity state，遮擋時保留模板、擴大不確定性；重現時結合外觀和圖關係重辨認 | continuous/chunk 和 stride 結果提供有限、混合支持；不是已驗證遮擋恢復或 smoothness loss |

第 1 項決定「誰和誰相連」，第 4 項決定「相連點允許怎麼變形」。固定連接不等於固定所有 3D 距離。形狀對稱性未列前五：它有助形狀推斷，但可能造成材料點互換；第 2 項利用不對稱資訊打破歧義。

**第一版：凍結 tracker，加入可拆解的 inference refinement。**

以 AllTracker 作開發 baseline，以 CoWTracker 作第二個 general tracker 驗證；既有資源與精度／throughput 結果支持此順序，但沒有證明對所有場景最佳。固定 checkpoint、queries、原生設定及 RGB/depth 輸入。輸出 refined 2D/3D tracks、visibility、各模態 confidence，保留原 baseline 作對照。

1. **Graph construction：**用初始／早期可靠 mask、深度、連續表面路徑建立保守短邊，排除深度斷層與背景。只用當時可取得資訊；已摺疊、沒有可見連接處保留未知邊，不能假定已知完整 topology。若以 reference mesh 定義圖，另標 privileged oracle。後續以點 ID 維持邊，不直接用每幀最近點替換。
2. **Appearance memory：**在 tracker 預測附近，以凍結的細粒度特徵搜尋候選；保留 query-frame descriptor 與經驗證的可見歷史 descriptor。新模板只有在外觀、時間／圖關係通過檢查時加入，且保留初始模板避免累積漂移。不把 coarse DINO semantic cluster 當精確材料身分。遮擋、低紋理或重複紋理時下調外觀權重，必要時保留多候選。
3. **Geometry gate：**分開估外觀對應及 depth 品質。遮住點不取當前像素表面深度；depth 無效時仍保留 2D supervision，不任意推向附近表面。層次、visibility 與置信度須由輸入／模型估計；GT gating 只能作 oracle 對照。單次雙線性／nearest 差異不能給出完整深度不確定性。
4. **Local deformation：**可靠 3D 區域才使用局部度量約束；不固定投影的 2D 邊長。優先使用短邊，允許小幅 strain；強彎曲或圖不確定處降低權重。避免以大半徑固定歐氏距離懲罰合理摺疊；局部 ARAP 也只是小尺度近似，並非完整 cloth physics。第一版固定容許範圍／權重並用 development split 選擇，不在 test 調參。
5. **Temporal state：**短窗聯合修正，遮擋時不更新外觀模板、不用錯誤 depth 吸附，重現時結合歷史候選及材料鄰接。移動急轉／接觸時放鬆速度平滑。第一版宣告 offline fixed-window，不把雙向資訊包裝成 causal online 能力。

候選目標可概括成 observation agreement + appearance identity + graph/local strain + temporal terms。這是設計框架，實際權重與可解性仍需驗證；不把所有模組一次加上後直接宣稱有效。**只把座標做平滑／幾何投影，缺少新的辨識證據，可能無法修復沿布面一致滑移。**

**最小實驗：先問 graph 和 identity evidence 是否互補。**

| 條件 | Graph regularization | Appearance memory / candidate refinement |
|---|---|---|
| B0 | 無 | 無（原 tracker） |
| B1 | 有 | 無 |
| B2 | 無 | 有 |
| B3 | 有 | 有 |

四組共享同一 depth adapter、初始化、遮擋規則、query、資料與評估時間。另加同等窗口／迭代預算的 temporal smoothing baseline，排除只靠平滑的改善。第一輪固定第 3 項 geometry controls 和第 4 項一種簡單短邊約束，再分別加 geometry gating、strain adaptation、occlusion memory；避免五項同時改動而無法定位收益。

B3 勝過 B0–B2 支持組合有價值；若要宣稱交互作用，需比較差上差並以獨立 scene 為單位估不確定性。局部 graph 的收益也要與初始 kNN、每幀 kNN 對照，匹配邊數／尺度。Appearance 的機制檢驗可固定已有 mesh motion，渲染純色、重複紋理、唯一紋理與不對稱標誌，維持固定 material UV；這是合成控制，不等同真實場景泛化。

**評估與停止條件。**

- 主要：獨立 GT 的材料 3D EPE、PCK（missing 為失敗）、coverage，以及可見點 2D 誤差。DOT PCK 門檻沿用初始 graph bbox diagonal 的 2%；單位仍是未確認尺度的 PLY units。
- 次要：切向殘差、表面距離、局部 strain、明確 material-ID reference 下的交換事件；形狀 metric 不取代材料 metric。
- 遮擋：分開可見／被遮住／重新出現；用足夠密集 GT 報重現後誤差及恢復時間。原兩個 DOT 場景不足以支撐此結論。
- 計算：同一 L40S 測增量時間與完整 refinement throughput，報窗口、解析度、點數及 memory；cache feature 的收益與成本單獨列出。深度、分割若排除計時須明說。
- 泛化：C01/C05 為 development diagnostics；保留新的合格 scene 作 test，並用第二個 tracker 重複。六片 rigid 作退化檢查，不能把其未配對差距當 deformation 因果效應。
- 若只改善 surface/edge error 而材料 EPE/PCK 不改善，或只靠降低 coverage 換分數，不能視為達標。尚未證明能改善 μ₀，這仍需後續 supervision replacement training。

文獻脈絡：結構／幾何約束見 [TrackDeform3D](https://arxiv.org/abs/2603.17068)；拓樸、free-space 與歷史形狀用於遮擋恢復見 [Occlusion-robust Deformable Object Tracking](https://arxiv.org/abs/2101.00733)。以上整合方案尚未執行，也尚未完成 novelty 查核。
