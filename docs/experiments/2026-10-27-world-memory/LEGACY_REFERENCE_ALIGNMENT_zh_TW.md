# 舊模擬資料收尾：先對齊 render geometry，再檢查 visibility 分母

2026-10-28。承接[自然場景 visibility／MSAA 校準](NATURAL_VISIBILITY_CALIBRATION_zh_TW.md)，本次檢查舊 E3–E6 資料能否使用同樣的幾何 visibility 診斷。**沒有更新 canonical GT、重算模型分數、訓練或模型推論。**

兩個主要結果：舊資料的保存 qpos 與 render geometry 存在一個 **5 ms 積分階段差**，可以在 evaluator 中精確還原幾何；對齊後，部分舊 recovery eligibility 分母確實改變。這讓我們能更準確界定舊結果的解讀範圍，並不表示模型變好了。

## 1. 為什麼不能直接拿保存的 qpos 算 ray？

[舊 generator](../../../scripts/world_memory/sim.py)每個影格先跑 20 個 `mj_step`，之後讀取 `data.geom_xpos` 等 derived geometry、渲染 RGB 並保存材料點，同時另存 qpos／qvel。它沒有在最後一次積分後再執行 `mj_forward`。

對這批 implicitfast 資料，保存的 qpos 已完成最後一步 position integration，但 derived geometry 仍對應該子步之前。因此直接把 qpos 載回再 `mj_forward`，得到的是比當時 RGB／材料點幾何晚 **0.005 s** 的配置。

這是**export phase 不一致**；不是說原 RGB 和原材料點 XYZ 彼此錯開。兩者當時一起來自同一組 derived geometry，仍對應原 source frame。幀間距仍是 0.1 s，不能因此把影片或預測整個平移一幀。原 timestamp 沒有被本次偷偷改寫。

後來的 [natural generator](../../../scripts/world_memory/natural.py)已在最後積分後明確 `mj_forward`，不應套用這次的 legacy 還原。

## 2. 本次如何還原，如何確認不是湊出來？

固定使用這個 legacy exporter／implicitfast 對應的規則：

```python
q_render = saved_qpos.copy()
mujoco.mj_integratePos(model, q_render, saved_qvel, -model.opt.timestep)
data.qpos[:] = q_render
mujoco.mj_forward(model, data)
```

這只反向還原最後一次 **position integration**，沒有 `mj_step`、重新施加動作或反向模擬。每個來源全部 200 幀都必須重現原固定材料 XYZ 至 `1e-12 m` 內，UV 至 `1e-10 px` 內，否則停止該診斷；不是逐幀挑 post／inverse 哪個分數較好。

**限制很重要：**這不是還原完整的過去動力學狀態。沒有恢復上一子步的 qvel／forces，不能拿這組幾何重建結果直接宣稱可重啟正確物理。此處只用它計算表面位置與視線，且是 **privileged evaluator reconstruction**，未提供給任何模型或模型初始化。

資料版本、原始 hashes、已知 exporter phase 與逐點重現檢查缺一不可；不能因為其他模型也使用 implicitfast，就任意對它減一個 timestep。靜止來源可能兩種配置都一樣，不能僅從靜止誤差為零推斷 phase。

## 3. 固定來源與幾何核對結果

兩個既有 cohort：rope `sim_v1`、rigid `sim_rigid_v3`；各取已使用過的 validation seeds **10000／10001／10002**，分別是 static／moving／contact。這六個 development sources 在新計算前固定，沒有看 held-out 新模型結果選片。

| 類別／regime | 直接 forward 保存 qpos：最大 XYZ 座標差 | 還原後：最大 XYZ 座標差 |
|---|---:|---:|
| Rope / static | 約 7.1e-7 mm | 2.22e-16 m |
| Rope / moving | 0.0803 mm | 6.11e-16 m |
| Rope / contact | 0.2900 mm | 6.66e-16 m |
| Rigid / static | 約 0 | 6.94e-18 m |
| Rigid / moving | 0.6934 mm | 5.55e-17 m |
| Rigid / contact | 1.5371 mm | 5.55e-17 m |

這裡是每來源 `200×8×3` 個座標的最大絕對分量差，不是模型 EPE，也不是全部資料的平均誤差。還原後 UV 最大差小於 `8.6e-14 px`。

對齊後再做 9,600 條固定材料點射線，以 native MuJoCo ray 與獨立 plane／box／capsule／sphere／cylinder 交點核對；最大交點距離差小於 `4e-12 m`。新增 sphere／cylinder 是為了舊工具幾何，先前自然板場景不需要這兩種 primitive。所有點 ID、local offsets、source frame IDs、原 arrays／hashes 保持不變。

## 4. 舊 recovery eligibility 是怎麼算的？

原 [physical_metrics.py](../../../scripts/world_memory/physical_metrics.py)只在某點於下列 15 幀**全部 known 且 clean-visible**時，才把它納入該次 recovery 診斷：

\[
\mathcal E_i(L)=\bigwedge_{t=32+L}^{46+L}
  \left(V_{t,i}\land K_{t,i}\right).
\]

L 是原遮擋長度；例如 L18 的 eligibility window 是 source f50–64，兩端包含。原 `V/K` 是 raster-depth proxy，本次另算對齊後的 continuous material-ray visibility。比較的是**參考資料的可用點分母**，沒有載入或重算模型預測。

![幾何對齊與分母變化](legacy_visibility_audit_v1/alignment_and_eligibility.png)

左圖是保存 qpos 與原 render 材料幾何之差。右圖固定看既有主要長度 L18，橘色為原 eligibility、藍色為事後 ray 診斷；完整九種 L 都保存。

| 類別／regime／seed | L18 原 eligible points | 對齊後 ray eligible points | 差異 |
|---|---:|---:|---|
| Rope / static / 10000 | 8 | 8 | 無 |
| Rope / moving / 10001 | 0 | 0 | 無；仍無符合連續條件的點 |
| Rope / contact / 10002 | 0 | 0 | 無；仍無符合連續條件的點 |
| Rigid / static / 10000 | 7 | 8 | 增加 1 個 |
| Rigid / moving / 10001 | 0 | 8 | 增加 8 個 |
| Rigid / contact / 10002 | 0 | 4 | 增加 4 個 |

不能把 moving／contact rope 的 0 解讀成模型恢復失敗；它表示這個參考定義下沒有 eligible events，recovery accuracy 是未定義，而非 0%。另一方面，rigid moving 的原定義排除全部點，也不能解讀成該模型物理上沒有恢復機會。

原分數沒有被本次重算。也不能把這些差異全部歸因於 MSAA：前一頁的受控 MSAA replay 只針對三個自然 rigid 場景；此處還有最近像素、表面朝向、工具遮擋及 15 幀 conjunction 的影響。

## 5. 對舊結論的影響

- **保留：**原模型／輸出／GT hashes、RGB 誤差，以及以原 XYZ 為目標的 all-point position errors。舊數值比較使用相同 source frames，沒有因本次參考診斷改變。
- **需限制解讀：**visibility accuracy、visible／hidden 分層、15-frame eligibility 與其 recovery delay／accuracy。舊數值仍屬原標籤定義，不能直接當成精確材料 visibility 的結果。
- **不可新宣稱：**沒有更新模型、重訓 visibility auxiliary labels 或重新評分，因此沒有新的 memory improvement、H1／H2／H3 或 rigid/deformable 因果結論。

另外，legacy native／memory forecast 在 f31 之後沒有讀入新的真實 RGB；原遮擋 flag 移除後的誤差下降不是重新看見物體後的 sensor-based recovery。正式報告應分開 open-loop post-mask accuracy 與 P1 reobservation recovery。

每個 regime 在本頁每類只有一個 development source，不能用表中六列估計一般的 regime 或材料效應。它足以證明「分母可能被量測器改變」並界定修訂需求，不是整個 800-source cohort 的新 reference 驗收。

## 6. 後續 reference contract：提案，尚未採用

1. 保留 canonical 舊 GT，任何新 reference 另存版本，綁定原 scene／episode／point IDs／source frame IDs 與 generator hash。
2. 明確宣告 exporter phase：新資料 post-step forward 為 0；這批已驗證 legacy geometry 相對保存 qpos 為 −5 ms。只有已知版本才能套用 adapter；位置對不上就 fail，不自動尋找最好 offset。
   若後續 memory 使用材料速度 v，也須與 p 同相位；不能把保存的 post-step generalized qvel 直接當成較早材料點的速度。有限差分估計要另外標示近似與時間支援。
3. 分開儲存 material-ray visibility、raster confidence、object pixel coverage；使用精確材料視線做材料 visibility，另外保留邊界／tolerance 診斷。
4. 位置評分維持固定材料身分與缺失懲罰，不用 visibility 隱藏錯點；分層與 event eligibility 各自報分母，零 eligible 不冒充零準確率。
5. 若要正式採用，先凍結規則並擴展來源驗證，再分開做標籤修訂、舊模型重新評分與公平重訓；三者不能混稱同一種改善。

此處沒有開始上述重新訓練，也沒有啟動待確認的 from-scratch 路線。

## 7. 完整證據

CPU **6636604.14：COMPLETED 0:0，10 秒**。全部六來源共 1,200 幀幾何核對、9,600-ray 交點比對、54 個 eligibility windows；發布前另從原 source arrays 與新診斷 arrays 獨立重算全部 54 個分母與點索引。必要測試 **165 passed、2 skipped，122.89 秒，exit 0**。

[完整報告](legacy_visibility_audit_v1/report.json)・[九種 L 的完整 eligibility CSV](legacy_visibility_audit_v1/eligibility.csv)・[來源摘要](legacy_visibility_audit_v1/summary.csv)・[獨立發布核對與 accounting／hash](legacy_visibility_audit_v1/publication_audit.json)・[設定](legacy_visibility_audit_v1/config.json)・[實際 frozen operator](legacy_visibility_audit_v1/audit_operator.txt)。新診斷 NPZ 留在 report 指定的原 results 路徑，沒有覆蓋原 episode。
