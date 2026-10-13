# 材料點追蹤：公開資料與擴展方案

查核：2026-10-13。初版為資料選擇提案；後續公開GT四baseline288組已完成，執行情形與限制見[洞見更新](PUBLIC_GT_RESEARCH_INSIGHTS_zh_TW.md)。
「有 GT」須區分人工 2D 軌跡、模擬器材料對應、感測／重建參考，以及其他模型產生的 pseudo-label。

## 建議順序

| 優先 | 資料 | 公開內容與 GT | 對本研究的用途／限制 |
|---|---|---|---|
| 1 | [DOT](https://dataverse.orc.gmu.edu/dataset.xhtml?persistentId=doi:10.13021/orc2020/XXLVXM) | 真實低紋理形變；有／無 UV markers 的多視角影片、3D models、2D/3D correspondence reference；發布頁 V29、CC0，已有 C01–30 壓縮包 | 最接近無紋理材料身分。模型只看無 marker RGB；UV、重建 mesh 用於獨立評分。reference 是 marker／重建管線所得，須檢查時間同步、遮擋、投影、mesh identity，不視為無誤差真值 |
| 2 | [RoboTAP / TAPVid-DAVIS](https://github.com/google-deepmind/tapnet/blob/main/tapnet/tapvid/README.md) | 真實影片、人工輔助 2D 點軌跡與遮擋標註；提供下載與評分程式 | 最容易接入現有 2D evaluator；RoboTAP 測操作，DAVIS 測一般化。不是專用布料／翻面資料，未保證 through-thickness identity；不可拿來驗證 3D |
| 3 | [VR-Folding](https://huggingface.co/datasets/robotflow/vr-folding/blob/main/README.md) | Unity/VR 合成衣物折疊／展平；mesh、canonical NOCS、抓取 vertex ID、彩色多視角點雲，MIT dataset card | 最接近 folding、self-contact、材料 graph；論文 5,871 展平＋3,896 折疊序列。公開 zarr schema 主要列 mesh／point cloud，不能直接假設包內有完整單目 RGB 與相機；先驗樣本再決定 renderer。需驗證 vertex ID 跨幀固定、正反面定義與可見性 |
| 4 | [PointOdyssey](https://pointodyssey.com/) / [LSFOdyssey](https://huggingface.co/datasets/wwcreator/LSFOdyssey) | 合成長時間追蹤；PointOdyssey 提供 2D/3D trajectories、depth、segmentation、camera；LSFO 為 SceneTracker 發布資料 | 大規模 recovery、memory 漂移與幾何控制。不是專用布料操作；兩者有來源關聯，不能互相當獨立 held-out 證據。優先沿用本專案 LSFO loader |
| 後續 | [TAPVid-3D](https://tapvid3d.github.io/) | 4,569 clips，metric 3D trajectories；ADT、DriveTrack、PStudio，需遵守各原始來源條款 | 3D 泛化補充；不是布料 manipulation 主證據，GT 生成方式因來源而異 |
| 專項 | [Tracking cloth deformation](https://fcoltraro.github.io/projects/dataset/) | 120 段真實紡織品動作，四種材料、兩種尺寸，MoCap 表面 keypoints；[Zenodo](https://zenodo.org/records/14644526) | 適合 dynamics／物理與變形評估；尚未確認完整同步 RGB、camera calibration、visibility 是否足以直接跑我們的 tracker，先列待驗證 |

DOT [專案首頁](https://fluorescentdot.github.io/)仍有 cloth「即將發布」舊文字；以上以目前 Dataverse 實際 C 系列檔案及本地已有資料為準。資料可下載不代表所有 modality、場景或標註品質已逐項驗證。
VR-Folding 的規模來自[原論文](https://openaccess.thecvf.com/content/CVPR2023/papers/Xue_GarmentTracking_Category-Level_Garment_Pose_Tracking_CVPR_2023_paper.pdf)，不同於真實世界 GT。

## 已有基礎與 split

本專案已有 [LSFO 20 段及 DOT 初步診斷](../docs/experiments/2026-09-16/FINDINGS.md)，
以及 [DOT C01/C05 corrected replay](../docs/experiments/2026-09-17-l40s/RESULTS.md)。
六部人工影片、C01/C05、既有 LSFO sources 均已用來看結果／設計方法，保留為 development。
新 held-out 應按原始 motion／object／scene 分組；同一動作的多視角與相鄰切片不可跨 split。
既有 loader 曾只接受有限 DOT scenes；擴展前逐場景重做資料品質門檻，不把未通過者默默消失。

## 原始接入設計（實際範圍見後續更新）

1. 建立版本化 manifest：source group、split、原始 URL/license/version/hash、相機／幀映射、units、point identity、visibility、GT 生成方式、缺失與排除理由。
2. 先取 DOT 新 scenes、RoboTAP、VR-Folding 各少量樣本做 schema／投影／可見性驗收。VR-Folding 若欠 RGB 或相機，保留 3D geometry 路線，明確標記新渲染而非原生 benchmark。
3. 原樣跑官方協定，另加預先定義的 visible→occluded→visible 事件評分；事件選擇只依 GT，不能依模型是否失敗挑案例。官方 first/strided query、RGB resolution 分列。
4. 報告 AJ、位置誤差、可見性、reappearance PCK、錯誤重現率、恢復後持續成功、缺失率與成本；GT 密度足夠才計精確 recovery latency。
5. 對 candidate recall@K、verification precision/coverage、memory admission correctness 與 tracker 接回後的 survival 分開評估；GT 僅給 evaluator，oracle 候選選擇另列。
6. 先在 development 凍結門檻，再按 scene 做 held-out macro scores／bootstrap。核對每個預訓練 baseline 的訓練資料，避免把見過的資料稱 unseen。

## 對 paper 的意義

建議主張為「低紋理形變下，遮擋後能否恢復並維持同一材料點」，以 DOT 的真實材料 reference 為主、VR-Folding 的可控材料對應做機制實驗、RoboTAP 做操作泛化。LSFO／PointOdyssey 補長序列壓力測試。
這是研究設計建議，不是目前已證明的結果。若只是全局 matching 或加入 memory 有小幅改善，尚不足以聲稱新結構貢獻；需展示候選涵蓋充分時的身分驗證瓶頸，以及材料鄰接相較影像鄰居的可重複收益。

只有 segmentation mask、optical flow、semantic corner 或自動 tracker 產生的軌跡，不自動等於獨立材料 GT。
[TrackDeform3D](https://github.com/roahmlab/trackDeform3D-core-tracking) 的方法產生軌跡可作訓練／診斷資料，但不能在未查明獨立 reference 的情況下當作驗證同類 tracker 的真值。

## 接入後的修正

DOT直接使用校準後固定mesh投影，保留未縮放TXT差異；30motions已接入，但
2D大位移分層僅1個held-out source。RoboTAP目前僅split0的32new trial groups，
frame0可見前8point IDs為customsubset，未完成官方全first-visible benchmark。
VR欠缺原RGB相機，採明列的新fixed-camera cloth-only render；10Trousers assets
的material-ray visibility reference取代pixel proxy，固定原query；同資產版本不能
增加独立n。校正後完整時序40baseline與36controls已完成。這些實際限制取代「資料名即代表覆蓋
完整布料恢復任務」的假設；下一輪先補任務／GT覆蓋再增加數量。
