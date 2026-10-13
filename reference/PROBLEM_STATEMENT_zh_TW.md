# Problem statement：遮擋與形變後的材料身分恢復

更新：2026-10-13。

## 核心問題

給定影片與某時刻指定的物理材料點，當物體經歷移動、遮擋、摺疊、翻面或自接觸後，
追蹤器能否**自行找回同一個材料位置，並在後續移動與再次遮擋中維持其身分與定位**？
模型可部署的输入是截至目前的RGB與初始query；之後的GT只供獨立評分，人工位置／未來GT重置是單獨標記的oracle控制。

對薄片，surface-side query表示特定表面；through-thickness query表示材料位置、允許另一面呈現。
兩種可見性定義分開。落在物體上、幾何形狀合理、或對到相同semantic corner，都不足以確證同一材料身分。
目前主要評2D可觀測材料位置與visibility，3D須另有獨立reference。

## 問題如何形成

| 來源 | 已知現象／測量 | 對問題定義的影響 |
|---|---|---|
| [你的六部影片觀察](SIX_VIDEO_INSIGHTS_zh_TW.md) | 點留在桌面／原位、可見卻判hidden、遮擋後追到其他角／機械手臂；rigid也有失敗 | 初始化／背景附著／遮擋／材料混淆都值得查；不能直接歸因於deformability |
| [三事件人工覆核短期oracle](../docs/experiments/2026-10-12-identity-pilot/ORACLE_REVIEW_V1.md) | 給正確位置後紙巾與擦桌短窗PCK4由0到100%；紙巾／衣服靜止對照亦100% | 短期數字須有實際運動與靜止對照，不能直接稱恢復成功 |
| [延長／密集後段覆核](../docs/experiments/2026-10-12-identity-pilot/FOLLOWUP_REVIEW_V2_zh_TW.md) | query120的擦桌oracle在第一次再可見6幀兩者0/6；後段0/25、4/25且判hidden | 必須量後續持續性，區分position與visibility |
| [GT282＋fresh restart](../docs/experiments/2026-10-12-identity-pilot/LATE_REQUERY_RESULTS_zh_TW.md) | AllTracker／CoTracker3在283–306均24/24準且可見，約285工作像素移動；静止對照0/24 | 可正確局部追蹤，但自動找回與接回state仍需隔離；同點24幀不是24個獨立試驗 |
| [較強baseline與自動搜尋](../docs/experiments/2026-10-13-relocalization/RESULTS.md) | TAPNext++／Track-On2在擦桌密集兩段均0/37、0/25；後段均判可見；DINO候選top5 recall4為0 | 新baseline未消除案例；首要測候選精度，不能說只是visibility或memory問題 |

## 現在要隔離的四個環節

1. **初始化**：原query是否確為目標材料點？使用公開reference的精確同幀query，另做固定偏移但保持原GT identity的對照。若正確初始化仍失敗，初始化錯誤無法解釋那組失敗；不因此推定原六片一定標錯。
2. **候選找回**：正確材料位置是否進入全局候選集？報recall@K與精度，拆開descriptor、feature grid、refinement與NMS。
3. **身分與記憶驗證**：是否把反面／接觸層／其他角當同一點？memory更新的precision與coverage一起報；可靠拒絕全部也不等於有用恢復。
4. **接回與持續性**：在相同候選與時間窗下，是否需要fresh state？追回後可否繼續移動、再跨遮擋？GT位置与state一起改變的oracle不能隔離記憶原因。

## 公開GT擴展的目的

[當前實驗協定](../docs/experiments/2026-10-13-public-gt/PROTOCOL.md)將上述假說放到DOT、RoboTAP及VR-Folding固定相機新渲染中驗證。
先驗證GT／影格／query映射，再報motion/trial/asset group層級的結果與配對不確定性。
DOT重建／self-visibility proxy、RoboTAP人工2D tracks、VR模擬mesh GT各有不同限制，不能合併成同一排行榜。
本地sixclips與已看過sources屬development，新source的结果尚在執行；本文件不宣稱跨資料集已證實同一機制。

## 成立的研究貢獻需要什麼

可量測地提升同材料位置的correct+visible、恢復後持續成功，在可比coverage／成本下跨獨立sources重現。
方法的新穎性需對既有matching、re-detection、memory tracking查核；目前只是待驗證的研究問題。
沒有獨立held-out收益時，現有證據可支持嚴谨的失敗診斷與benchmark設計，還不能支持新的SOTA或manipulation成功提升。
