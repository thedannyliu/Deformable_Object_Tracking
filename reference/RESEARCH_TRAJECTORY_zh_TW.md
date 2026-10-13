# 研究路徑：從失追觀察到材料點恢復問題

更新：2026-10-13。這是公開的實驗推進與證據更新紀錄。
測量見 [公開GT主結果](../docs/experiments/2026-10-13-public-gt/RESULTS.md)，
未完成的模型不作成績或機制結論。

目前問題收斂為：**給定初始材料點query，在大幅移動、遮擋或自接觸後，
如何產生包含原材料位置的候選、選對身分，並維持後續追蹤？**
位置、visibility、材料／surface-side身分與持續性分別評估。

| 步驟 | 證據／介入 | 更新的判斷 | 仍未確定 |
|---|---|---|---|
| 六片觀察 | 吸附背景、false hidden、錯點重現；rigid也失敗 | 先驗初始化、時間／座標與實作，再研究形變 | 原人工query是否在正確材料點；颜色／纹理／動作混雜 |
| GT oracle requery | 擦桌282幀重啟，All／Co在後續24個移動幀全部位置準且可見 | 這段局部追蹤有能力；自動找回與保持是需要研究的環節 | 位置、當前appearance與fresh state一同改變，不能只歸因memory |
| 密集GT與延長尾段 | 原120幀重啟短期成功，後續失追；部分短窗stationary也100% | 找回一幀／短窗與持續恢復分開；運動對照必要 | 部分sixclip surface-side與後段材料身分仍不確定 |
| 自動候選消融 | 兩段擦桌candidate top5 recall0、零reset、零新memory admission | 先增加候選涵蓋；沒有候選的selector上限受限 | 尚未得到有效memory／graph介入，不能宣稱它們無效 |
| 強baseline | TAPNext++／DINOv2-2仍失敗；matchingDINOv3-2／R六片完成 | 更強／real-world訓練會改善部分場景，但擦桌密集兩段仍0/37與0/25 | 單clip變好不是通用材料恢復；尚需獨立source驗證 |
| 公開GT與reference audit | 正確query下仍有失敗；校正VRvisibility，保留query與舊預測 | 排除顯著座標／時間初始化錯誤，辨識評分分母偏差 | feature綁定與材料可觀測性未被單獨驗證 |
| 候選與oracle上限 | Robo大位移四候選聯集95.1%，VR10.9%；Robooracle效果CI跨0 | 分開candidate生成、selection、visibility與survival瓶頸 | 跨dataset不隔離形變原因；verifier72clips完成，VR大位移仍僅3.72% |

## 原六片與公開資料各自回答什麼

原六片提供失敗現象與可反駁的假設；全屬development。
其中人工密集覆核與晚期oracle建立「需要追原材料位置，而非附近桌面／角」
的具體診斷，但不建立跨source的通用方法收益。

RoboTAP29held-outtrial groups提供真實操作的2D泛化與候選互補性；
points包含fixture／object，不能直接當cloth-only材料身分資料。
DOT20held-outmotions的stationary PCK4已98.8%，只1個source符合大位移分層；
這一協定更適合低投影運動／幾何診斷，不能支撐強recovery主張。
VR8held-outTrousers assets的stationary60.1%，大位移四tracker僅0.5–5.3%。
這是無手、uniform appearance的新渲染與幾何thin-shell material reference；
不是原生RGBbenchmark，也不能驗證原表面正反面的身分。

GT當幀query是標準輸入；未來GT重啟、GT候選選擇与GT topology是privileged。
Reference-only material equivalence驗證不會把未來坐標餵進tracker或refinequery。
VR版本替換同一批資產，沒有增加獨立source數。

## 目前方法決策

**候選不存在**：研究搜尋、尺度、appearance／geometry融合，以及材料關係
能否產生更好的proposals。驗收candidate recall與成本，不能只看平滑／貼布面。

**候選存在但選錯**：以相同candidate pool先比較官方視覺／時間verifier；
再測可部署的材料關係是否有額外收益。Candidate re-ranking與memory已有prior work，
單純增加這些模組不足以宣稱novelty。

**位置接回後不持續或判hidden**：以matchedpoint/querybudget/tail比對state、
歷史與visibility。Oracle reset同時改變多項條件；要隔離機制需新的development介入。
報恢复率與右設限survival，不能只平均成功case的delay。

最值得保留的方向是**material-aware proposal generation＋identity verification＋
持續恢復**；這仍是方法提案。Learned verifier已完成，DINOv3的完整獨立source評分也已完成（overlay生成中）；
VR候選與位置／visibility缺口將決定下一個介入，尚未開始訓練新模型，也未測下游policy／world model收益。

要確認形變／紋理／layer ambiguity的機制，下一輪固定motion、camera與material GT，
做配對texture／surface-side／temporal sampling控制；development選擇與新test來源分離。
初始foreground footprint事後關聯的CI跨0，不能當作background污染的因果證據。
對fully unobservable identity保留不確定性；不能僅由uniform texture斷言RGB毫無線索，
因為輪廓、鄰接與動作歷史仍可能提供資訊。

## 目前統一數據入口

[已完成結果與研究洞見](RESEARCH_RESULTS_zh_TW.md)列出精確分母、source宏平均與CI，
將72clip learned verifier及六片DINOv3/R結果接到上述推進路徑。
Robo verifier定位95.16%／correct+visible92.47%；VR69.18%／55.87%，大位移3.72%。
Robo−AllTracker配對CI跨0；VR8來源效果探索性，不當作材料恢復已解決。

MatchingR相對DINOv3-2的Robo overall提升5.36pp，但VR moving僅1.43%。
這將「更強訓練是否解決問題」收斂為更精確的判斷：部分真實追蹤能力改善，
uniform cloth的大位移候選／身分恢復仍需獨立干預；新紋理×更新控制正在執行準備。
