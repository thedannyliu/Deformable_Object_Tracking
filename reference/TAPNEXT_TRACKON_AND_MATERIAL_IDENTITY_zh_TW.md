# TAPNext++、Track-On2／R 與材料身分恢復

更新：2026-10-13；文獻主張、我們測量與待驗證假說分開。

## TAPNext++ 有機會解決哪一部分？

[原論文](https://arxiv.org/html/2604.10582v1)研究長序列與re-detection：1024幀訓練、periodic roll增加出界重入情況，以及對仍在畫面內的occluded位置給0.2權重supervision。這些是訓練設計，不是推論時按某個開關就能補上；需要可信GT，不能以人眼不可辨的隱藏位置或插值當真值。

它是重要競爭baseline，可能解決普通出界／遮擋後重新定位。對翻面、自接觸、多個相似材料位置是否保持身分，需有材料reference與分層實驗。
我們已使用官方TAPNext++發布checkpoint跑六片，而非只讨论模型概念。
[既有結果](../docs/experiments/2026-10-13-relocalization/RESULTS.md)中，擦桌密集兩段PCK4=0/37、0/25；紙巾短16幀位置100%但false-hidden15/16。這表明失敗需同時查位置与visibility，不能直接認定所有re-detection已解決。

### AJ_RD的精確比較範圍

原文4.1：同一track只取隱藏duration打破先前紀錄的eligible reappearance，從各anchor到片尾計AJ；d_min為1/4/16/64/256。官方程式採<=距離門檻，本專案PCK採<，各自保留。它不等於我們的GT-defined 3幀隱藏＋5幀可見事件，也不等於恢復延遲。
正在執行的公開GT批次使用[官方程式](https://github.com/google-deepmind/tapnet/blob/main/tapnet/tapnextpp/metrics/aj_rd.py)，記source SHA，僅納入完整已知visibility與finite GT軌跡。DOT／VR含unknown bands時，不把unknown改hidden；報可用point/event分母。VR的duration單位是exported frames，不與原生捕捉幀率混稱。

## Track-On2與Track-On-R提供什麼必要對照？

[Track-On2原論文](https://arxiv.org/abs/2509.19115)與[官方實作](https://github.com/gorkaydemir/track_on/tree/track-on2)已有causal memory、coarse classification、candidate refinement。它已跑完六片，也列入公開GT四baseline批次；目前DINOv2分支使用明確記錄的MMCV reference attention，尚欠compiled-kernel parity。

[Track-On-R論文](https://arxiv.org/abs/2603.12217)與[官方main](https://github.com/gorkaydemir/track_on)區分student real-world fine-tuning後的Track-On-R，與直接部署多teacher＋verifier的ensemble。Teacher或學生的單模型性能與ensemble成本分列。
我們已取得官方Track-On-R／verifier checkpoints及source commit。**更正依賴：Track-On-R student 與配對的 DINOv3 Track-On2 需要受限制的 ViT-S+；verifier 本身使用 CoTracker3 CNN，不需要 DINOv3。** exact ViT-S+授權已取得，固定revision/檔案hash後GPU smoke與原始六片比較均完成，公開GT matching擴展進行中。verifier的212個checkpoint張量（含44個CNN張量）strict驗證及native/efficient forward一致性檢查通過，72clips GPU推論與評分已完成，見[結果](../docs/experiments/2026-10-13-public-gt/VERIFIER_RESULTS.md)。見[model card](https://huggingface.co/gorkaydemir/track_on_r)。

## 研究空间的成立條件

「候選→re-ranking」與「學習可信度」本身已有prior work。若主張材料資訊提供額外收益，需要在同一candidate pool与成本下比較：視覺／時間verifier、image-neighborhood、可部署的material-neighborhood、明確privileged的GT topology。另計候選oracle與coverage，避免候選根本未包含答案卻誤判verification無效。

目前最值得驗證的問題是：多候選都在同一布面且視覺／時間合理時，材料鄰接或接觸層資訊是否能降低錯身分重現，並維持後續移動。這仍是研究提案，沒有novelty或效益結論。
