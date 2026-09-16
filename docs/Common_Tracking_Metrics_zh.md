# 固定人工 reference 的共同 tracking metrics

2026-09-06 更新；協定 `sparse-tapvid-first-v1`。適用目前 ALOHA、YouTube cloth 與 YouTube wipe table 三部 dev 影片。所有方法皆由 `scripts/score_reference.py` → `scripts/metrics.py` 重算，不能把不同論文 benchmark 的數字直接拼成排名，也不能將模型 confidence 當準確率。

## 評估集合與座標

所有模型使用同一 RGB 影格、同一浮點 query、同一材料點 ID、同一 reference v0；只有 query 初始化可讀人工位置。評分嚴格限於 `t > query_frame`。

令 V 為人工判可見、已標位置且已標可見性的物體點樣本；L 為有明確人工可見性標註的物體點樣本。`ambiguous`、未標註、背景點不納入。`occluded` 與 `out_of_frame` 是不可見樣本，納入可見性評分，不猜測其 2D GT。人工 GT 不做時間插值。

| 影片 | 完整推論幀數 | queries | V：可見位置分母 | L：可見性分母 | 不可見樣本 | ambiguous |
|---|---:|---:|---:|---:|---:|---:|
| ALOHA 5–10 秒 | 250 | 4 | 79 | 99 | 20 | 1 |
| YouTube cloth | 761 | 6 | 642 | 731 | 89 | 31 |
| YouTube wipe table | 393 | 2 | 49 | 62 | 13 | 32 |

擦桌影片兩個 queries 都在原始第 102 幀。所有 tracker 從該幀開始，追完 291 幀至第 392 幀；輸出保留全片 393 幀的原始索引，初始化前為 NaN／不可見且不計分。VGGT 仍用全片 RGB 估計幾何，progressive 保留 geometry chunk 邊界，第一個 tracking chunk 為 [102,128)。原標註另有 4 筆預定取樣未標，不插值、不當成不可見：p0 的 114／162／168，p1 的 392。

使用模型輸出轉回共同工作影像座標後的誤差：

`e = sqrt(((x_pred-x_GT)*256/W)^2 + ((y_pred-y_GT)*256/H)^2)`。

這是 TAP-Vid 的 256×256 座標正規化，x/y 各按原寬高縮放；不是公制距離，也不是原影像歐氏像素距離除以對角線。YouTube 保留原有黑邊，所有方法同樣處理；不根據結果裁切。不同影片物體尺度／黑邊不同仍會影響難度，因此保留每片分數。

## 主指標：δ avg 與 PCK 曲線，越高越好

對 `τ ∈ {1,2,4,8,16}`：

`PCK_τ = Σ_(s∈V) 1[e_s < τ] / |V|`

`δ_avg = (PCK_1 + PCK_2 + PCK_4 + PCK_8 + PCK_16) / 5`。

嚴格使用 `<`，不改成 `≤`。**分母只由 GT 決定**：模型判不可見仍評位置；缺失／NaN／Inf 預測設 `e=∞`，在全部 PCK 閾值都算失敗。不能 confidence filtering 後只評剩下的容易點。δ 不依赖模型的可見性 threshold，適合作為這次位置追蹤的主要比較。

## 次指標：Average Jaccard（AJ），越高越好

在 J＝L 中不可見樣本，加上可見且有位置的樣本上，令 `v`、`v_hat` 是人工／模型可見性：

`TP_τ = Σ_(s∈J) 1[v_s ∧ v_hat_s ∧ e_s < τ]`

`FP_τ = Σ_(s∈J) 1[v_hat_s ∧ (¬v_s ∨ e_s ≥ τ)]`

`Jaccard_τ = TP_τ / (Σ_(s∈J) 1[v_s] + FP_τ)`；AJ 是五個閾值的平均。

AJ 同時懲罰位置錯誤、漏報可見點與把不可見點報為可見；GT 可見但位置錯誤且預測可見，會同時造成未命中與 false positive，這是官方定義。缺失位置以無限誤差處理。AJ 適合評估可用的 tracking supervision，但受可見性 decision rule 影響，因此與 δ 一起報。

可見性採各官方推論／評估規則並凍結，不在這些評估影片上找最佳 threshold：

| 方法 | 可見性規則 | 內部輸入 H×W：ALOHA／cloth |
|---|---|---|
| VGGT + TAPIP3D | TAPIP3D score ≥ 0.9 | tracker 384×512／288×512；另有 VGGT pass |
| CoTracker3 online | visibility × confidence > 0.6 | 384×512／384×512 |
| BootsTAPIR | (1−sigmoid(occlusion)) × (1−sigmoid(expected_dist)) > 0.5 | 256×256／256×256 |
| AllTracker | visibility × confidence ≥ 0.6 | 384×512／288×512 |

各模型 score 不是同一種校準機率，數值大小不能直接比較。歷史 CoTracker3 offline 使用官方 >0.9，僅有 ALOHA，故不列多片總排名。

## 必須一起看的診斷

- 可見召回率：`P(v_hat=1 | v=1)`，越高越好。
- 誤判可見率：`P(v_hat=1 | v=0)`，越低越好。
- Occlusion accuracy：L 上可見性判斷正確比例；受可見／不可見比例影響，不能單獨排名。
- Missing rate：V 上座標非有限值的比例，越低越好。整個 run 失敗另報 failure，不能從比較集合悄悄刪去。
- EPE 與 P90：V 中有限預測的平均／第 90 百分位誤差，單位 px@256。必須與 missing rate 一起報；排除缺失的 EPE 不適合作主排名。總表中的 P90 平均是「每片 P90 的平均」，不是合併樣本的 P90。
- 各點結果與兩種 overlay：原速全幀、GT 取樣 2 fps 慢速檢視。只有人工標過的影格才畫 GT。

## 跨影片彙總與公平性範圍

**先各片計分，再對三片等權平均**：`macro δ = (δ_ALOHA + δ_cloth + δ_wipe)/3`；AJ 等亦同。不把 79、642 與 49 個位置樣本直接混池，避免長片主導。片內採官方方式，對有效 point×time 樣本計分；各點分數另留供檢查，不事後依模型強項更改權重。原兩片報告保存於 `results/comparison_20260905_2clips/`，不可將兩片平均與三片平均直接視為模型本身變好或變差。

`scripts/compare_models.py` 僅收錄 manifest 指定的 run，檢查來源／protocol、完整幀數、共同 queries、reference SHA256、metric version、相同分母與 overlay 完整性。缺任一影片的方法不算總平均，不把失敗當成已完成。

所有方法從相同 RGB 出發；VGGT 深度也是從此 RGB 推估，因此可比較完整系統的 2D 輸出品質。但內部解析度、訓練資料、模型架構、support points、運算與未來影格存取不同，這不是控制所有因素的架構實驗，也不是即時 causal benchmark。AllTracker 從 dense flow 在固定浮點 query 雙線性取樣；TAP 使用 raster pixel-center 慣例，已做半像素座標轉換。

此處是 TAP-Vid **公式**在稀疏人工 reference 上的應用，不是官方 benchmark 成績。只有三部 dev 影片、一位標註者；不把影格／材料點當獨立影片做顯著性推論。尤其 1px 閾值可能受人工定位誤差影響，需另做盲標／裁決來量化 reference 不確定性。擦桌只有 49 筆可見位置且 ambiguous 較多，單片結果也必須保留。

## 程式正確性與重算

`tests/test_metrics.py` 對照本地保存的官方 `compute_tapvid_metrics`，隨機資料驗證 δ、AJ、OA 一致；另驗證 query 排除、稀疏／ambiguous mask、嚴格閾值、非有限預測與不可見預測不可縮減分母。`tests/test_common_comparison.py` 驗證不等長影片等權平均、缺片拒算總分、TAP 像素中心取樣及 dense flow 座標轉換。

```bash
.venv/bin/python -m pytest -q tests
.venv/bin/python scripts/score_reference.py --reference annotations/completed/youtube_cloth_annotator_A.csv --run results/youtube_cloth_alltracker_5704615 --output results/youtube_cloth_alltracker_5704615/reference_metrics.json
.venv/bin/python scripts/compare_models.py
.venv/bin/python scripts/build_results_index.py
```

輸出：[共同分數表](../results/common_metrics.html)、[每片 CSV](../results/common_metrics.csv)、[完整 JSON](../results/common_metrics.json)、[全部影片](../results/index.html)。官方定義可見 [TAP-Vid evaluation code](https://github.com/google-deepmind/tapnet/blob/main/tapnet/evaluation_datasets.py)。

目前能驗證「相同初始材料點下的追蹤誤差與系統差異」。若要驗證 μ₀ 的下游上限，接著必須固定資料、DINOv2 選點／coverage、訓練 compute，再替換或校正 tracking supervision 做 intervention；本輪分數本身不能證明因果關係。
