# 自然遮擋場景：已量到什麼，為什麼 V4 仍未驗收

2026-10-27。這是 **GT 場景開發**，沒有執行 learned world model，不能解讀為 memory 已有效。V1–V4 的全部候選、失敗、固定 development seeds 與 snapshots 保留。正式 held-out 資料與 A／B／C memory 研究尚未開始。

**2026-10-28量測校準：[連續材料射線／raster depth／MSAA](NATURAL_VISIBILITY_CALIBRATION_zh_TW.md)。**V5 原門檻與通過紀錄保持原定義，但 depth-based known-visible 不是精確幾何 visibility；已在三個 rope／三個 rigid 來源量到差異，並以固定 rigid state 的 MSAA 控制定位 pixel-center 深度偏差。正式資料須分開物體像素遮擋、材料視線與 raster confidence，不能把下方舊 gate 當成新定義的 reference 驗收。

**最新：V5 rope 的第一個預先排序候選已在三個 development seeds 通過更強的 physics＋pixel＋材料點可見性驗收。** 有效重現期間至少 87–93 pixels、4–7 個 known-visible 材料點；不再是 V4 的 1–2 pixels。Rigid 仍沒有合格候選。完整數字與影片見下方 V5 段落。

## 場景與先前灰幕的差別

場景從開始就有一塊固定的三維板子；物體與工具依相同預定 actions 移動，進入板子後方，再移出。板子關閉碰撞，帶板與移除板版本有相同物理軌跡；V4 的 qpos／qvel／XYZ paired replay 最大差是 0。不存在從 future GT 決定 actions，也沒有額外的「目前遮擋開／關」action bit。

但這仍是簡化的 synthetic rendering，不代表 pretrained IWS 已熟悉這種影像分布。幾何造成遮擋與排除 OOD 是兩件事；後續模型比較仍需要相同訓練分布、clean generation gate，以及固定 current observation／actions 的 history 消融。`GT clean` 在這份影片僅表示**移除板子**，工具與自我遮擋仍可能存在。

產生器：[natural.py](../../../scripts/world_memory/natural.py)。V4 設定：[natural_development_v4.json](../../../configs/world_memory/natural_development_v4.json)。Renderer：[natural_render.py](../../../scripts/world_memory/natural_render.py)，每次從保存的 qpos／qvel／工具 actions 還原，不重新模擬 physics；逐幀核對固定 geom＋local offset 的材料 XYZ ≤10⁻¹²、投影 UV ≤10⁻¹⁰。

## 開發過程與負結果

| 版本 | 實際改動 | 結果與限制 |
|---|---|---|
| V1 | 球形／小圓柱工具、較窄板子 | 15 cases 全未通過；球形互動太弱，板子太窄，繩尾未完整通過 |
| V2 | 板子加寬、初始位置後移、小圓柱靠近繩子兩端 | 15 cases 全未通過；圓柱接觸後滑開，rigid 完整遮擋時間不足 |
| V3 | 寬推板、左右工具小時差 | 9 個 rope 的形變不足；rigid 2/3 通過 physics/query gate，但沒有全 seeds 合格候選 |
| V4 | 左右工具時差增至 0.14 m 峰值，rigid 初始旋轉 90° | Rope 9/9 通過 physics/query gate，rigid 0/3；實際 rendering 又發現後段工具擋住 rope，見下節 |

這些是用 seeds 40000–40002 做的 development engineering。候選是 3 個 rope bend settings＋1 個 rigid setting，各三個 seeds；不能把候選數量當成獨立 scene-family 的樣本量，也沒有篩掉失敗的正式 test sources。

## 為什麼 query gate 不夠

最初 gate 看八個固定材料點的 camera-to-point segments 是否穿過板子，另檢查連續區間、位移、形變、有界與沒有 solver warnings。八個 rays 都被擋住不等於整個物體沒有可見像素；全部 rays 不被板子擋住，也不代表點沒有被工具遮住。

V4 因此另存實際 segmentation，對同一物理狀態做 board-off／board-on rendering。令 \(G_t\) 是 board-off 的物體像素、\(V_t\) 是 board-on 的物體像素，定義：

\[
r_t=1-\frac{|V_t|}{|G_t|}.
\]

它量的是**移除板子時已可見的物體像素，有多少因板子再消失**。Full ≥99%，clear ≤1%，中間為 partial。若 \(|G_t|=0\)，比例未定義，存為 unknown，不算 full 或 clear。第一輪 renderer 遇到這個情況就失敗；原始 FAILED step、log 與 snapshot 均保留，第二輪才改成記錄 unknown 並完成 12 cases。

獨立 readback 重新由 mask 計算所有 1,920 個比例，最大差 1.11×10⁻¹⁶；逐 case 核對 source／artifact hashes、材料 IDs、連續區間，以及 12 支影片各 160 frames 全部可解碼。第二輪來源 Slurm step 實際 COMPLETED，數值可重現。

## V4 的新發現：比例 0% 不代表物體真的回來

第一個 rope 候選在三個 seeds 的原始 pixel-ratio gate 都通過，但人工 keyframes 與數值檢查顯示：工具停在物體前方，後段 board-off 只剩 **1–2 個 rope pixels，八個材料點可見性為 0/8**。板子沒有再遮住這一兩個像素，就會得到 \(r_t=0\)。這不是我們想要的 reappearance，**V4 仍未通過可用研究場景驗收**。

| V4 rope／第一個預先排序候選 | 完整 pixel-ratio 區間 | 原 weak clear 區間 | 該 clear 區間第一幀 board-off pixels | 是否可作正式 reappearance |
|---|---|---|---:|---|
| Seed 40000 | [54,79) | [117,160) | 1 | 否 |
| Seed 40001 | [43,61) | [119,160) | 1 | 否 |
| Seed 40002 | [45,81) | [116,160) | 1 | 否 |

此外，原 physics gate 的形變檢查使用整段軌跡相對初始狀態的最大 pair-distance change，不保證**真正完整 pixel 遮擋期間**仍持續形變。重新限定到上述區間後，三個 seeds 的最大平均 pair-distance change 約 18.30、4.75、18.50 mm。第二個 seed 在這個區間的形變又較弱，必須明確報告，不能把整段最大形變直接當 hidden dynamics。

原始 `render_gate_passed` 欄位只表示當時預先設定的 weak gate，不代表本文件新的可用性驗收。保留原值與規則，不回寫成功數來掩蓋缺陷。

## 影片與完整數字

每支影片左側是 board-off，右側是自然板子遮擋；兩側都是 GT，沒有 WM prediction。

- [Rope，seed40000，含錯誤 reappearance 的完整失敗過程](media/natural_development_v4/rope_paddle_legacy_bend_seed40000.mp4)
- [Rope，seed40001](media/natural_development_v4/rope_paddle_legacy_bend_seed40001.mp4)
- [Rope，seed40002](media/natural_development_v4/rope_paddle_legacy_bend_seed40002.mp4)
- [Rigid，seed40000，失敗案例](media/natural_development_v4/rigid_paddle_legacy_bend_seed40000.mp4)
- [完整 12-case CSV](NATURAL_DEVELOPMENT_V4.csv)・[hash／區間／影片與稽核證據](NATURAL_DEVELOPMENT_V4.json)

![Rope V4：早期可見、中段被板擋住、後段實際仍被工具擋住](media/natural_development_v4/rope_paddle_legacy_bend_seed40000.png)

舊 renderer 保存了 depth-derived point visibility，但沒有保存 depth samples，因此這輪**沒有宣稱其 point visibility 已被獨立重算**；0/8 是 primary saved output 的檢視。新版本會保存 camera-point depth 與對應 render-depth samples，才能重算 visibility／knownness。

## V5：先固定更強條件，再生成，rope 三個 seeds 通過

[V5 config](../../../configs/world_memory/natural_development_v5.json) 先固定較低推板、適當工具起始位置、前 32 frames 靜止，以及推動結束後抬高並向兩側撤離工具。原有有界／warnings／配對 physics 與連續遮擋門檻維持，另加入：

- Full interval 的 board-off reference 至少 20 pixels。
- Reappearance 的 reference area 至少為初始 32 frames 中位數的 50%，且不小於 20 pixels。
- 至少 4/8 固定材料點在實際 board-on render 中可見且 known。
- 上述有效 reappearance 必須連續至少 10 frames。
- 實際完整 pixel 隱藏區間內位移至少 3 cm，rope 平均 pair-distance change 至少 1 cm。

這些是 development 場景的驗收規則，不是看正式 test 後調整成功標準。若仍失敗就保留失敗，繼續修場景；沒有通過就不放行 memory 能力歸因。新的 matched-cloth pilot 同時另做，它也必須通過 identical occluded RGB、same actions、hidden configuration 差異與有鑑別力的 reappearance，而不能沿用一般 fold_left／fold_right 就算完成。

V5 實際完成所有 12 cases，並用 [natural_audit.py](../../../scripts/world_memory/natural_audit.py) 獨立還原 MuJoCo qpos／qvel／固定材料 offset，重算相機深度、投影、visibility／knownness、mask 比例與連續區間。Raw rendering step 與 CPU physics 作業皆已完成，以下不是 pending job。

| Rope／paddle_legacy_bend | 實際 full-pixel interval | 有效 reappearance interval | 最少 reference pixels | 最少 known-visible points | Hidden 位移 | Hidden pair-distance change |
|---|---|---|---:|---:|---:|---:|
| Seed 40000 | [68,85)，17 frames | [140,160)，20 frames | 93 | 5/8 | 146.0 mm | 21.0 mm |
| Seed 40001 | [61,87)，26 frames | [123,136)，13 frames | 89 | 7/8 | 219.3 mm | 32.9 mm |
| Seed 40002 | [62,87)，25 frames | [137,160)，23 frames | 87 | 4/8 | 207.5 mm | 32.8 mm |

區間皆為左含右不含；10 Hz，每 frame 0.1 秒。Pair-distance change 是相對該 full interval 第一幀，對 28 組材料點 pair 的距離變化取平均，再取區間最大值。重現門檻不是「全部八點都可見」；表中明列至少可見幾點，仍需分別評分 hidden 與 visible material points。

同一輪另外六個 rope cases 沒通過較強重現門檻，三個 rigid cases 也沒有通過；全部保留。選定的是原本排序的第一個候選在三個 seeds 全通過，沒有從單支影片中挑 best case。

- [Rope V5／seed40000：真的被板遮住，工具撤離後重現](natural_v5/media/rope_paddle_legacy_bend_seed40000.mp4)
- [Rope V5／seed40001](natural_v5/media/rope_paddle_legacy_bend_seed40001.mp4)
- [Rope V5／seed40002](natural_v5/media/rope_paddle_legacy_bend_seed40002.mp4)
- [全部 12-case CSV](natural_v5/summary.csv)・[獨立 readback 與 hashes](natural_v5/report.json)

![V5 fixed source：可見歷史、真實遮擋與工具撤離後的物體重現](natural_v5/media/rope_paddle_legacy_bend_seed40000.png)

獨立核對 1,920 個 pixel fractions、30,720 個 visibility labels、30,720 個 knownness labels、46,080 個材料座標與 15,360 個 camera depths。XYZ 最大差 5.55×10⁻¹⁷ m、camera depth 最大差 2.22×10⁻¹⁶ m、UV 最大差 2.84×10⁻¹⁴ pixel；全部 12 支影片各 160 frames 解碼通過。Visibility 是由**同一個 renderer 已保存的 depth samples**獨立重算分類，不宣稱另寫了一個 renderer 來重現 depth rasterization。

這使 rope development scene 可以進入下一階段的 codec／clean dynamics 驗收。它只證明這批 GT 場景有可觀測歷史、隱藏運動與形變、有效重現，**尚未證明任何 world model 能記住隱藏物體**。正式 sources／splits、rigid 對照與 cloth 成對渲染仍未完成。

後續模型前置檢查：[自然場景舊 AE reconstruction 未通過 color-IoU gate](NATURAL_CODEC_RESULTS_zh_TW.md)。有色偏與 false-positive pixels；這限制視覺生成品質，不等於 encoder 已沒有物理 state 資訊。新的 dynamics 訓練與 memory 歸因仍待 codec／clean-baseline 驗收。
