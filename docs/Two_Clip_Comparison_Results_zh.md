# 兩部影片：共同 GT tracking 比較結果

2026-09-05。使用者指定的 ALOHA 5–10 秒與 YouTube cloth，新增三個模型的六個 Slurm 工作已併行提交並全部 `COMPLETED / ExitCode 0:0`。全部跑完整影片，沒有時間下採樣、截掉難段或使用後續 GT 重設軌跡。

| 模型 | ALOHA job | cloth job | Slurm elapsed：ALOHA／cloth |
|---|---:|---:|---|
| CoTracker3 online | 5704602 | 5704603 | 10 s／21 s |
| BootsTAPIR | 5704607 | 5704608 | 9 s／14 s |
| AllTracker | 5704614 | 5704615 | 14 s／25 s |

資源：每個 job 為 coc-gpu／coc-ice，1×L40S、8 CPU、96 GB RAM；申請上限 1 小時。Elapsed 包含啟動、推論、評分、overlay、診斷圖，並非純 forward latency。詳細 inference 範圍與 GPU peak 在各 `run.json`。這批數字不能直接與 VGGT cache 後 tracker-only 時間比較：完整 VGGT＋TAPIP3D 成本必須包含 geometry pass；兩種 TAPIP3D 控制組共用 geometry cache。

[所有 GT＋prediction 影片](../results/index.html) · [共同分數表](../results/common_metrics.html) · [每片 CSV](../results/common_metrics.csv) · [公式與協定](Common_Tracking_Metrics_zh.md) · [job／輸入 manifest](../results/tracker_comparison_jobs.json)

| 方法 | ALOHA δ ↑ | cloth δ ↑ | 兩片等權 δ ↑ | 兩片等權 AJ ↑ |
|---|---:|---:|---:|---:|
| BootsTAPIR | 51.90% | 48.16% | **50.03%** | 33.01% |
| AllTracker | 32.15% | 61.03% | 46.59% | **39.85%** |
| CoTracker3 online | 30.38% | 61.87% | 46.12% | 37.93% |
| VGGT + TAPIP3D continuous | 15.19% | 47.88% | 31.54% | 19.25% |
| VGGT + TAPIP3D progressive | 14.18% | 30.34% | 22.26% | 10.90% |

歷史 CoTracker3 offline 只有 ALOHA：δ 24.30%、AJ 4.50%，不計兩片平均。所有表格分數都是同一 scorer 對同一份 reference 的結果；不是引用各模型論文自己的 benchmark 數字。各方法位置缺失率均為 0，但仍可能嚴重漂移或判不可見，不能把「有輸出座標」當追蹤成功。

這兩片中，BootsTAPIR 的平均位置命中率最高，而 AllTracker 的平均 AJ 最高；各片強項也不同。這提供了替代 tracker 值得進一步測試的證據。VGGT＋TAPIP3D continuous 相對 progressive 的差異提示需要檢查分段接續，但不能單憑本表將全部誤差歸因於 VGGT、TAPIP3D 或 chunking 其中之一。

## 已完成驗證

- 共用 reference：ALOHA 79 個可見位置／99 個明確可見性樣本；cloth 642／731；各模型分母相同。初始化影格、ambiguous 與未標影格不算分；模型不可見不能從位置分母排除。
- SHA256 固定：ALOHA CSV `55589ef5df79fd6e53b28edfd11c465b2fcfb7e58126a1870717cf49e3d84c36`；cloth CSV `24f8f831763dcfbbeb9f6bba7f0701abd41f666f6dd5983a6224f26b385aac58`。原始人工 JSON／CSV 未修改。
- 各 adapter 先跑 35 幀短測試，驗證非整數 window 尾段與輸出長度，再跑完整 250／761 幀。checkpoint 嚴格載入；repo commit 與 checkpoint SHA 存於 `run.json`。
- 9 個 pytest 通過：官方 TAP-Vid 公式 parity、遮擋／ambiguous／query 排除、缺失處理、跨片等權平均、TAP raster 座標、dense 浮點 flow 取樣、3D camera geometry 轉換。
- 11 組已評分結果皆有原速與慢速 overlay，共 22 支；全部完整解碼確認幀數與 FPS，見 [overlay 驗證](../results/overlay_validation.json)。原速 ALOHA 250 幀／50fps、cloth 761 幀／30fps；慢速分別 26／128 幀、2fps。
- 檢視 contact sheets 可看到初始及部分展開狀態接近 GT，折疊／遮擋後出現漂移或未恢復可見性；仍需逐點確認人工材料身分。保留盲標 v0，若裁決另存 v1 並對所有模型一致重算。

## 結論範圍與下一步

這是 **同 RGB、固定人工 queries、稀疏單人 reference 的 2D 系統比較**。模型內部解析度、訓練資料與未來影格使用不同，沒有控制成相同架構或同等 compute。AllTracker 使用固定浮點 query 的雙線性取樣，沒有事後挑最佳 pixel；BootsTAPIR 明確轉換像素中心慣例。

VGGT＋TAPIP3D 是目前實作的 μ₀-style 路線：由同 RGB 推估幾何、3D tracking 再投影；DINOv2 自動 query selection 尚未放入這張控制比較表。因此這不是完整官方 TraceExtract 成績，也不提供公制 3D 準確率。只有兩部 dev 影片，不能據此宣稱某模型普遍最強，或已證明 tracking 限制 μ₀ 下游上限。

接續應先做材料身分與遮擋狀態的独立複核，再增加 robot cloth 片段；如要接回 μ₀，固定一份 DINOv2 query manifest 並為那些材料點重新盲標。最後固定 training data／coverage／compute，替換 tracking supervision 比較下游，才能檢验上限假說。

重跑單一模型／影片（既有結果已完成，無須重複提交）：

```bash
sbatch scripts/run_rgb_tracker.sbatch alltracker youtube_cloth
```

其他 model 參數：`cotracker3_online`、`bootstapir`；另一 clip 參數：`aloha_high_ep000_5to10`。新 run 不會自動取代已凍結的比較集合；更新 `results/tracker_comparison_jobs.json` 登錄欲比較的版本，再執行 `scripts/compare_models.py` 與 `scripts/build_results_index.py`。
