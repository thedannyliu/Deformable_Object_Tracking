# 自然遮擋 GT 收尾：材料點 visibility、像素深度與 MSAA

2026-10-28。這次找到並驗證了一個**量測設定問題**：原自然場景使用 4× MSAA 的 renderer depth，卻把保存的值當成投影後整數像素中心的深度。對這次測到的 NVIDIA／MuJoCo 3.3.0 管線，兩者約差 0.375 個垂直像素；再加上投影四捨五入，會把幾何上可見的材料點排入 ambiguous 區。

**後續 legacy 適用性核對已完成：[舊資料幾何 phase／eligibility](LEGACY_REFERENCE_ALIGNMENT_zh_TW.md)。**六個舊 development sources 的 render geometry 比保存 qpos 早一個 5 ms position-integration 子步；evaluator-only 還原後，全部 1,200 幀固定材料 XYZ 可精確重現。L18 部分 rigid eligibility 分母改變；尚未改 GT 或重新評分模型，不能把自然資料的直接 replay 規則原樣套到 legacy。

最直接的例子是 rigid 的 f93、f95：八個點都幾何可見，原規則卻只承認三個「確定可見」。**原分數、原 GT、原 FAIL 判定全部保留**；本頁是校準與原因定位，沒有把更換量測後的開發結果追認為正式通過。

這不是 IWS 預測，也沒有使用模型、訓練或生成新物理軌跡。官方 pretrained PushT 的 [clean／partial／full 實驗](PUSHT_PRETRAINED_OCCLUSION_V2_zh_TW.md)是另一條線，沒有用到本頁這套 MuJoCo 深度標籤。

## 1. 三種量到底差在哪裡？

| 量測 | 計算方式 | 回答的問題 |
|---|---|---|
| Object pixel coverage | 同一物理狀態，board-off 與 board-on 的 segmentation 面積比 | 當下原可見物體像素，有多少被板子遮住？ |
| Continuous material visibility | 相機到固定材料點的精確射線，判斷是否先撞到其他表面 | 指定的那個物理材料點，是否直接面向相機且視線無阻擋？ |
| 原 raster depth proxy | 把材料點投影到影像，再讀最近整數像素的 renderer depth，與材料點深度比較 | 附近取樣點的深度是否接近材料點？ |

原方法的第三項是合理的近似起點，但不能自動當成第二項的精確 oracle。細繩、輪廓邊緣、表面朝向改變、工具交界與抗鋸齒取樣，都可能造成差異。這裡固定材料 IDs／local offsets，沒有把背面材料點重新選成正面點來提高可見率。

## 2. 實際核對了哪些資料？

- Rope：V5 已選定的 `paddle_legacy_bend`，三個 development seeds 40000／40001／40002。
- Rigid：V7 同名 candidate，三個相同 seed 數字，但場景／動作設定不同；**不是公平的 rigid/deformable 因果比較**。
- 每個來源 160 幀、128×128、八個固定材料點、board-off／on 兩視圖。每幀還核對八條 rounded-pixel-center rays。
- 總計 `6 × 160 × 2 × (8+8) = 30,720` 條射線。來源單位是每類三個物理場景，不能把射線或幀當成獨立研究樣本。

先核對 source／scene／render hashes，再只恢復保存的 qpos、qvel、mocap positions，執行 `mj_forward`；**沒有 `mj_step`、重新施加動作或重跑物理**。固定點 XYZ、投影與保存的 camera depth 都重算核對。

同時用兩種實作求 first hit：MuJoCo `mj_ray`，以及獨立的 plane／box／capsule 解析交點公式。所有射線距離差都小於凍結的 `1e-8 m` 門檻；實測最大約 **2.33e-11 m**，rigid 全部為 0。少量 rope 交點距離相同而 geom ID 不同，源於重疊表面的並列 first hits，另列於報告。

幾何 visibility 的主要 endpoint tolerance 是 `1e-6 m`，另固定檢查 `5e-4 m`。兩個 tolerance 在 board-on rope 的差異僅各來源 1／2／1 個 point-frames，rigid 為 0；因此這次主要差異並非靠調寬 endpoint tolerance 得來。

設定與程式：[config](natural_ray_audit_v1/config.json)・[實際 frozen operator](natural_ray_audit_v1/audit_operator.txt)・[現行程式](../../../scripts/world_memory/natural_ray_audit.py)。

## 3. 原 depth visibility 的定義

令材料點的相機軸向深度為 d，最近像素保存的 raster depth 為 r：

\[
\Delta=|r-d|.
\]

原標籤為：

- `visible = inside AND Δ < 0.006m`。
- `known = NOT inside OR Δ < 0.003m OR Δ > 0.012m`。
- 可用點為 `visible AND known`。

因此一個點即使 `visible=True`，只要差值在 3–6 mm，仍會被排除為 ambiguous。這不等於原程式宣稱它物理上不可見；問題是這個 confidence proxy 的排除是否來自遮擋，或只是取樣設定。

影像座標仍沿用原規則：principal point `(63.5,63.5)`、`np.rint` 後 clip 到 0–127、原 inside check `0≤uv<128`。本次沒有偷偷修改投影慣例或 GT。

## 4. 全來源比對：原 confidence 排除了多少點？

以下只列 board-on、in-frame point-frames；每來源分母 1,280。原 known 分母包含原 visible 和 hidden，並非只看原可見點。

| 類別／seed | 原 known 分母 | 原 ambiguous | 原 known 標籤與連續材料射線不同 |
|---|---:|---:|---:|
| Rope / 40000 | 1,099 | 181 | 86 |
| Rope / 40001 | 1,142 | 138 | 44 |
| Rope / 40002 | 1,096 | 184 | 55 |
| Rigid / 40000 | 1,105 | 175 | 2 |
| Rigid / 40001 | 1,180 | 100 | 2 |
| Rigid / 40002 | 971 | 309 | 5 |

Rope 的差異不只來自 confidence：最近像素可能落到另一段 rope、工具或背景；材料表面點也可能轉到背面。表格不是 rigid/deformable 難度結論，因為場景與資料設定不同。差異相對於**連續幾何射線定義**計算，不代表不同 estimand 之間只有一個通用的像素真值。

## 5. Rigid 原重現門檻為什麼中斷？

![Rigid 的點可見數與原 confidence proxy](natural_ray_audit_v1/rigid_visibility_timeline.png)

藍線為連續材料射線可見點數，橘線為原 raster 規則的 known-visible 點數。灰底為原 pixel-level full interval，綠底為原有效 return interval，紅線是該區間後第一個不合格幀。

| 來源／原邊界 | 原 visible 點數 | 原 known-visible | 連續幾何可見 | 其他門檻 |
|---|---:|---:|---:|---|
| seed40000 / f93 | 8 | 3 | 8 | 物體面積 298 ≥ 281，板子遮擋比例 0 |
| seed40001 / f95 | 8 | 3 | 8 | 面積 285 ≥ 284，板子遮擋比例 0 |
| seed40002 / f125 | 8 | 6 | 8 | 面積 284 < 285，面積條件仍中斷 |

前兩個來源可精確定位：不是工具剛好遮住五個點，而是五個點被原 depth-confidence band 排除。第三個來源仍有獨立的像素面積邊界問題，不能把全部失敗都歸到 visibility。

只把點可見性換成幾何射線、保留原 pixel area／board-clear／4-point 門檻時，事後診斷區間由 7／6／8 幀變成 12／11／11 幀，見 [summary CSV](natural_ray_audit_v1/summary.csv)。**這不是正式改分，也不改寫原 V7 FAIL**；未來需先定義並凍結量測，再在新來源驗證，而不是挑選能過的版本。

## 6. 控制實驗：只改 MSAA，能否重現／移除偏差？

僅比較偏移與原 gate 不足以證明原因。因此另對三個既有 rigid 場景，各取 f0 與其原 return 邊界 f93／95／125：

1. 原樣恢復同一份物理 state、camera、material points。
2. 同一張 H200、同一 MuJoCo 3.3.0／NVIDIA 615.71.09，只把 `model.vis.quality.offsamples` 從 **4 改成 0**，各建立獨立 renderer context。
3. 確認實際 framebuffer samples 分別為 4／0，並讀出四個 GL sample positions。
4. 先驗證 4× 重播：全部 **96 個 query-depth float32 值與原保存資料逐值完全相同**，visible／known labels 也相同。
5. 比較兩設定相對於**同一整數像素中心射線**的 depth residual。

![MSAA 控制實驗與實測 subpixel positions](natural_ray_audit_v1/msaa_depth_calibration.png)

| 來源 | 4× depth 對 pixel-center ray 的平均絕對差 | 0× 同一量 | 原邊界 known-visible：4× → 0× |
|---|---:|---:|---:|
| seed40000 | 1.881 mm | 2.41 µm | 3 → 8 |
| seed40001 | 1.882 mm | 4.08 µm | 3 → 7 |
| seed40002 | 1.896 mm | 3.08 µm | 6 → 8 |

平均誤差包含每來源兩個固定幀、兩個 board 視圖、各八個 query samples；不是全 160 幀 MSAA ablation，也不作推論統計。

實際 GL sample 0 為 bottom-origin `(0.375,0.125)`；影像翻成 top-origin 後，其垂直位置相對像素中心是 `+0.375px`。利用保存的 rigid top-plane 深度反推，median offset 也約 `+0.375px`。加上只關閉 MSAA 後 residual 降到微米量級，支持**這套實測 depth-readback 管線的 subpixel sampling**是偏差來源。

不能把此結果泛化為所有 OpenGL／MuJoCo 版本或硬體都如此。關閉 MSAA 也不等於連續材料 visibility：f95 仍只有七個 known-visible，因為最近整數像素和精確材料點本來就不是同一條射線；細繩還有輪廓與表面幾何問題。

本次只渲染保存狀態的 depth，未產生新訓練 RGB dataset，也沒有任何 IWS encoder／decoder／dynamics 操作。完整控制與 GL metadata：[MSAA 報告](natural_ray_audit_v1/msaa_replay.json)・[實際 operator](natural_ray_audit_v1/msaa_operator.txt)。

## 7. 哪些結果受影響，哪些數字仍成立？

**需要重新校準的解讀：**自然場景與共享此 depth-proxy 程式的 visibility labels、known-visible 分母、可見／不可見分層，以及依 known-visible eligibility 決定的 recovery events。Legacy memory 的 visibility auxiliary targets 也使用這類標籤，未來正式比較需處理；本次沒有修改訓練標籤或重訓。

**數值仍可重現的部分：**保存的固定材料 XYZ、point IDs、source frames、all-point position error、RGB／latent 原始輸出與 model hashes。E4 的 `epe_normalized_clipped` 對 window 內所有八點計分，不以 visibility 篩分母；[state evaluator](../../../scripts/world_memory/state_evaluate.py)與 [memory evaluator](../../../scripts/world_memory/memory_evaluate.py)可查。這只是說舊定義的數字沒有因本次診斷被更改，不代表舊模型已具備合格生成品質或已證明一般的 memory limitation。

官方實拍 PushT 的 RGB-based partial／full／causal timing 結果不依賴這些 MuJoCo depth labels。另一次 codec 的藍色 readout 校準問題也是不同問題；已核對的可見 RGB 重建改善不會被這次 point-depth 診斷改寫。

建議正式資料分開儲存 `material_ray_visibility`、`raster_depth_confidence` 和 `object_pixel_coverage`，各有明確定義。尚未更新 canonical GT；任何 reference revision 要另存版本、固定原點 ID、保留舊結果並以新來源驗證。新 from-scratch 訓練仍等待 survey 確認。

## 8. 執行證據與完整輸出

- CPU **6636604.11：COMPLETED 0:0，25 秒**；30720-ray 獨立幾何核對。
- H200 **6636590.3：COMPLETED 0:0，10 秒**；只對保存狀態做 MSAA renderer 控制。先由 Slurm allocation 確認 GPU0 所有權，實際檢查 0 MiB／0%／無 processes 後才建立 context；沒有取消或改動使用者 IDE。
- 必要測試：**162 passed、2 skipped，113.54 秒，exit 0**。
- 初次 offset 診斷的 broadcasting index 錯誤，以及 GPU metadata 檢查中 unset `SLURM_JOB_GPUS`／host FQDN 的失敗均保留；修正檢查後才開始實際 render。這些不是模型失敗。

[完整射線報告](natural_ray_audit_v1/report.json)・[逐幀 CSV，1,920 列](natural_ray_audit_v1/frames.csv)・[來源摘要](natural_ray_audit_v1/summary.csv)・[獨立發布 readback／實際 accounting／hash](natural_ray_audit_v1/publication_audit.json)。完整新診斷 NPZ 保留在報告指定的 `results/world_memory/` 原路徑，附 SHA；沒有把大型 arrays 重複塞進 Git。
