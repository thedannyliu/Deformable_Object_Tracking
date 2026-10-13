# Assets and evidence — 2026-10-13 progress presentation

擷取時間（UTC）：2026-10-13T20:29:08.345681+00:00。英文 caption 供投影片，中文說明供 evidence／speaker notes。此文件只交付既有媒體與數值證據；不編寫 outline 或 deck。

研究總結快照：2026-10-13T20:24:32+00:00；evidence fingerprint：`9d550099845525a4e48a05db6a50e200d71ccaeb4f0bb30095111d791a0f8256`。完整逐來源 SHA-256、mtime、影片與原始輸出 provenance 見 [overlay_manifest.json](overlay_manifest.json)。Watcher 更新是版本，不增加來源數。

**選擇規則。** 先比較每 dataset 全部已完成 non-oracle systems 的未四捨五入 held-out source-macro PCK4；完全平手先選單一 tracker，再 lexicographic model name。固定 system 後，per-source PCK4 最高優先；平手依 moving PCK4、visible sample count、lexicographic source ID。moving=null 排在所有實測 moving 分數之後。三片全部 heldout，未用 development 或 privileged oracle；demo 的 GT 挑選是展示用途，不是推論方法或代表性抽樣。

| Dataset | Selected model / source | Dataset macro PCK4 (95% CI; sources) | Demo PCK4 | Demo correct+visible4 | Demo moving PCK4 | Ready |
|---|---|---|---|---|---|---|
| DOT | AllTracker / C23 | 100.00% [100.00, 100.00]; n=20 | 100.00% (4296/4296) | 100.00% (4296/4296) | 100.00% (11/11) | Yes |
| RoboTAP | Custom4 verifier (offline) / rgb2-obs_basket_back_left_pixels | 95.16% [92.05, 97.80]; n=29 | 100.00% (1979/1979) | 99.90% (1977/1979) | 100.00% (59/59) | Yes |
| VR material-ray-v2 | Custom4 verifier (offline) / 06016_Trousers_001213 | 69.18% [65.74, 72.11]; n=8 | 74.61% (144/193) | 53.89% (104/193) | 0.00% (0/45) | Yes |

DOT：AllTracker / CoTracker3 / verifier 的 macro PCK4 精確平手 1.0；single tracker 優先、lexicographic name 決定 AllTracker。C23 自身也因 moving score 優先而獲選，並非悄悄以 moving inset 取代 best case。

**三個必用既有影片與英文 captions**

- **dot_C23** — [video](../../../results/public_gt_20261013/primary_review/overlays/primary_baselines/dot_C23/alltracker/overlay.mp4) · [contact sheet](../../../results/public_gt_20261013/primary_review/overlays/primary_baselines/dot_C23/alltracker/contact_sheet.jpg)
  - Caption: **DOT — AllTracker / C23 | Best-case held-out demo | PCK4 100.00%**
  - 中文證據：重建 mesh 固定 vertex 投影；幾何 self-visibility proxy、ambiguous depth band；不認證外部遮擋或 garment 獨立性。 人工視覺覆核：四張 sampled stills 可見懸掛布片，多數 query 投影位移小；不能將 100% 說成困難遮擋恢復。
  - Ready：599 frames、15 fps、39.93s；first/middle/last decoded；view_image 已覆核 contact sheet；原始 NPZ/GT hash 及計數相符。

- **robotap_rgb2-obs_basket_back_left_pixels** — [video](../../../results/public_gt_20261013/verifier_custom4/review/overlays/verifier_custom4/robotap_rgb2-obs_basket_back_left_pixels/verifier_custom4/overlay.mp4) · [contact sheet](../../../results/public_gt_20261013/verifier_custom4/review/overlays/verifier_custom4/robotap_rgb2-obs_basket_back_left_pixels/verifier_custom4/contact_sheet.jpg)
  - Caption: **RoboTAP — Custom4 verifier (offline) / rgb2-obs_basket_back_left_pixels | Best-case held-out demo | PCK4 100.00% | Custom four-teacher pool**
  - 中文證據：split0 自訂 frame0 八點、單 camera trial 子集；released 2D/occlusion labels；混合 fixture 與 object 點，非純 deformable 或官方完整 benchmark。 人工視覺覆核：機械手與彩色 blocks/fixture；四張 stills 多數 GT/prediction 接近，後段仍有 hidden prediction。未重新分類 GT roles。
  - Ready：266 frames、15 fps、17.73s；first/middle/last decoded；view_image 已覆核 contact sheet；原始 NPZ/GT hash 及計數相符。

- **vr_ray_material_v2_06016_Trousers_001213** — [video](../../../results/public_gt_20261013/verifier_custom4/review/overlays/verifier_custom4/vr_ray_material_v2_06016_Trousers_001213/verifier_custom4/overlay.mp4) · [contact sheet](../../../results/public_gt_20261013/verifier_custom4/review/overlays/verifier_custom4/vr_ray_material_v2_06016_Trousers_001213/verifier_custom4/contact_sheet.jpg)
  - Caption: **VR material-ray-v2 — Custom4 verifier (offline) / 06016_Trousers_001213 | Best-case held-out demo | PCK4 74.61% | Custom four-teacher pool**
  - 中文證據：新 cloth-only、uniform、無手、固定相機渲染；continuous ray/triangle material-ray-v2；雙面薄殼材料位置 identity，不能認證 surface-side identity、真實手遮擋或獨立 3D。真正 nonincident coplanar contact 保留 unknown。 人工視覺覆核：折疊後部分 prediction 離開 GT/cloth 並有空心 hidden 點；即使最高 overall PCK4，moving 仍 0/45。
  - Ready：45 frames、15 fps、3.00s；first/middle/last decoded；view_image 已覆核 contact sheet；原始 NPZ/GT hash 及計數相符。

custom4 pool：TAPNext++、Track-On2 DINOv2、CoTracker3 online、AllTracker。Verifier 僅讀 RGB/query/cached predictions，沒有讀取 query 後 GT；但 full-sequence bidirectional attention 是 **offline**，不是 Track-On-R student，也不是官方 six-teacher leaderboard。位置 highest-rank 與 visibility strict >0.5 majority 分開；部署成本須含四 teachers。

**Optional failure backup（與 best case 分開）**

English caption: **VR material-ray-v2 — Custom4 verifier (offline) / 03992_Trousers_000802 | Selected failure backup | PCK4 59.79% | Custom four-teacher pool**
[Video](../../../results/public_gt_20261013/verifier_custom4/review/overlays/verifier_custom4/vr_ray_material_v2_03992_Trousers_000802/verifier_custom4/overlay.mp4) · [contact sheet](../../../results/public_gt_20261013/verifier_custom4/review/overlays/verifier_custom4/vr_ray_material_v2_03992_Trousers_000802/verifier_custom4/contact_sheet.jpg)

中文：同一 dataset-wide strongest system 的最低 per-source overall PCK4；單獨標記失敗展示，不冒充代表性抽樣。 PCK4 113/189 = 59.79%；correct+visible 96/189 = 50.79%；moving 5/69 = 7.25%。人工視覺覆核：folding stills 有明顯長誤差線及 hidden predictions；只是定向挑選失敗 backup，非平均表現。 Ready：首／中／尾影片與 contact sheet 已檢查。VR 最佳 demo 自身 moving 0/45，足以直接說明 overall score 與恢復能力不能混用。

**Own-six existing overlays（development diagnostics）**

- English caption: **Wiping cloth — AllTracker | Development diagnostic | Sparse PCK4 4.08% (2/49)**
  - [Full source-playback video](../../../results/youtube_wipe_table_alltracker_5713522/reference_overlay.mp4) · [contact sheet](../../../results/youtube_wipe_table_alltracker_5713522/reference_contact_sheet.jpg) · [2fps labeled slideshow](../../../results/youtube_wipe_table_alltracker_5713522/reference_labeled_overlay.mp4)
  - 中文：原六片單人稀疏 v0 object-only 2D GT；unknown/ambiguous 不當可見位置 GT，未插值。這是舊 AllTracker 輸出，不能配上新 Track-On-R 分數。 correct+visible4=1/49；query frame=102；source offset=0。首／中／尾 decoded、contact sheet 已覆核。

- English caption: **Paper towel — AllTracker | Development diagnostic | Sparse PCK4 32.91% (26/79)**
  - [Full source-playback video](../../../results/aloha_high_ep000_5to10_alltracker_5704614/reference_overlay.mp4) · [contact sheet](../../../results/aloha_high_ep000_5to10_alltracker_5704614/reference_contact_sheet.jpg) · [2fps labeled slideshow](../../../results/aloha_high_ep000_5to10_alltracker_5704614/reference_labeled_overlay.mp4)
  - 中文：原六片單人稀疏 v0 object-only 2D GT；unknown/ambiguous 不當可見位置 GT，未插值。這是舊 AllTracker 輸出，不能配上新 Track-On-R 分數。 correct+visible4=26/79；query frame=0；source offset=250。首／中／尾 decoded、contact sheet 已覆核。

擦桌 AllTracker 舊 sparse PCK4 **2/49=4.08%**；Paper towel AllTracker **26/79=32.91%**。新 Track-On-R paper-towel **52/79=65.82%**，wiping **1/49=2.04%**；新輸出資料夾只找到 run.json/predictions.npz，未找到既有 own-six Track-On-R overlay，故未生成／冒用影片。不要把 Track-On-R 分數貼到 AllTracker 影片。

**已完成數字的可核對摘要**

| System | DOT macro PCK4 | RoboTAP macro PCK4 | Corrected VR macro PCK4 |
|---|---:|---:|---:|
| alltracker | 100.00% | 94.04% | 64.28% |
| cotracker3_online | 100.00% | 92.93% | 65.51% |
| tapnextpp | 99.98% | 86.86% | 65.52% |
| trackon2 | 99.69% | 88.23% | 64.21% |
| trackon2_dinov3 | 99.82% | 87.31% | 62.30% |
| trackonr | 99.96% | 92.67% | 66.19% |
| verifier_custom4 | 100.00% | 95.16% | 69.18% |

上述 macro 獨立從 report rows 重新依 source 平均核對；21 entries 與 source bootstrap summary 一致。重複 report 的 baseline rows 依 dataset/source/clip/model 及相同 GT/prediction hashes 去重。Dataset denominators 為20 motion、29 trial、8 garment assets；72 prepared sources 包含development，57 heldout，不能把496 scoring rows當496獨立 scene。

- 固定初始座標 GT-only control：DOT **98.83%**（20來源，moving n=1）；Robo **66.72%**（29來源）；VR **60.08%**（8來源）。DOT C23 demo moving denominator 僅11，不是11獨立來源。
- 原四 candidate GT union：DOT **100.00%**／moving100.00%（n1）；Robo **98.20%**／moving95.14%（n20）；corrected VR **73.49%**／moving10.88%（n8）。**Privileged per-frame GT selection，上限而非 inference method**；不含 DINOv3-2/R，不是六候選上限。
- Verifier macro correct+visible：Robo **92.47%**、VR **55.87%**，分別低於定位95.16%／69.18%。Verifier moving macro：Robo **88.84%**（n20）、VR **3.72%**（n8）。
- Matched Track-On-R macro：Robo **92.67%**，相對 DINOv3-2 +**5.36pp**（95% CI2.98–8.24；n29）；VR **66.19%**，moving **1.43%**（n8）。同 backbone 仍不同 task-trained checkpoints，不是 encoder-only ablation。
- 原擦桌 query frame102；reviewed138–198有37可見樣本，282–306有25。八原始 baselines 的 dense PCK4 **0/37、0/25**；predicted hidden 仍評位置。
- 相同晚期283–306、排除GT anchor282：GT+fresh-state restart282 的 AllTracker／CoTracker3均 **24/24**，false-hidden0/24；restart120延續 **0/24、4/24** 且兩者false-hidden24/24；固定282 control **0/24**。這是 privileged local traceability，非自動恢復或片尾全程成功。
- 自動搜尋 top5 recall4 **0/37、0/25**；zero reset／zero new memory admission，history/support未實際啟動，不能宣稱memory或材料關係被證明無效。

**Pipeline completion 與 pending 分開**

- `results/public_gt_20261013/scale/campaign.json`：{'completed': 288} / 288 records；status **completed**。
- `results/public_gt_20261013/controls/campaign.json`：{'completed': 188} / 188 records；status **completed**。
- `results/public_gt_20261013/vr_ray_v2/campaign.json`：{'completed': 40} / 40 records；status **completed**。
- `results/public_gt_20261013/vr_ray_v2_controls/campaign.json`：{'completed': 36} / 36 records；status **completed**。
- `results/public_gt_20261013/verifier_custom4/campaign.json`：{'completed': 72} / 72 records；status **completed**。
- `results/public_gt_20261013/dinov3_matching/smoke/campaign.json`：{'completed': 6} / 6 records；status **completed**。
- `results/public_gt_20261013/dinov3_matching/scale/campaign.json`：{'completed': 138} / 138 records；status **completed**。
- `results/public_gt_20261013/dinov3_matching/six_clips/campaign.json`：{'completed': 12} / 12 records；status **completed**。
- `results/material_cue_controls_20261013/development/campaign.json`：{'completed': 12} / 12 records；status **completed**。
- `results/material_cue_controls_20261013/fresh/campaign.json`：{'completed': 96} / 96 records；status **pending**。

原批次288+188；校正VR40+36是相同10資產新版，不增加獨立 source。Primary496 scoring rows；custom4 verifier72完成且 report SHA 與completion seal相符；matching公開144=smoke6+scale138完成、432 score rows、completion seal與report相符；own-six12完成。早期 scoring_only/overlay-generating marker是歷史階段，最終completion已完成；選定媒體仍獨立查存在與decode。

**Fresh cue96 batch：pending。** 不等待或使用部分來源得分作 final hypothesis evidence；development12完成不等於fresh96完成。沒有新的 flow/diffusion novelty、3D identity 或 manipulation/world-model improvement claims。

**GT／時間／可見性讀法**

PCK4使用working coordinates每軸縮放256後strict distance<4，只計post-query、GT確定visible且位置有標註樣本；hidden prediction仍算位置，missing failure。correct+visible使用相同分母。moving是GT離初始位置>=16 normalized pixels。Sparse label不能決定精確recovery latency。Public影片15fps只供播放；VR source exports通常stride5但精確mapping逐片保存在manifest，不把播放fps當推論採樣率。DOT source frame1對應prepared frame0；own wiping frame102以前非initialized/scored tracks，own towel source frame250對應clip0。所有原media/queries/GT未更改。

Public legend (English): **GT = green ring; prediction = magenta; hollow = model hidden; yellow cross = unknown GT; orange line = position error.** Own-six legend: **green ring = human/query; pink cross = predicted visible; gray x = predicted hidden**；human GT不插值。

VR全batch466export frames／10assets，primary採material-ray-v2，不能同時把v1/v2計為獨立source。visibility-only correction的約10–11pp改變是reference分母校正，不是模型收益。雙面薄殼材料位置可以在另一面可見時仍屬同一材料點，但不驗證某一surface-side或3D身分。

**人類六片洞見入口（供主故事與 backup）**

[SIX_VIDEO_INSIGHTS_zh_TW.md](../../../reference/SIX_VIDEO_INSIGHTS_zh_TW.md)是human-observed失敗分析，與上述computed scores分开：移動後background attachment也見於rigid clips；visible定位與visibility是兩個問題；reappearance不保證材料身分恢復；folding/layer/side改變不能靠表面貼合認證。主觀95%／90分不可作PCK。這些觀察是待驗機制、不能當形變因果結論。

English evidence caption: **Position uncertainty may be temporary; material identity must persist. Plausible candidates require verified re-identification.** 中文：可行位置候選與驗證原材料身分分開；此句為研究目標，不是現有系統已達成的成果。

只採[corrected SpatialTracker evidence](../../../docs/experiments/2026-09-17-l40s/SPATIAL_CORRECTION.md)：旧FP32 skipped attention結果無效；本次三dataset主表不含SpatialTracker。

**Frozen provenance**

完整 source fingerprints 與所有media/prediction/GT hashes見 [overlay_manifest.json](overlay_manifest.json)。擷取后若watcher更新總結，數值必須按此快照核對，不把版本當新獨立source。
