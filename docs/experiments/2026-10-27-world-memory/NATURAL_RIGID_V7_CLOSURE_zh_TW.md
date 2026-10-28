# Rigid V7 自然遮擋：獨立GT核對通過，場景門檻仍未通過

2026-10-28。這是**自建MuJoCo的物理GT場景**，沒有執行IWS encoder／dynamics／decoder，也沒有新訓練。它不能算成「使用官方pretrained模型的實驗」；官方實拍PushT另有[獨立收尾](PUSHT_PRETRAINED_OCCLUSION_V2_zh_TW.md)。

**後續原因定位已完成：[Visibility／MSAA 校準](NATURAL_VISIBILITY_CALIBRATION_zh_TW.md)。**精確材料射線顯示 f93／f95 的八個點都可見；原 depth-confidence proxy 只保留三個。保存狀態的 4× MSAA 重播完全符合原深度，僅關閉 MSAA 就大幅降低 pixel-center 深度偏差。第三來源 f125 的面積邊界仍存在。此處原分數與 FAIL 保留；不能把後續診斷當成正式改分。

## 1. 這個實驗在整個研究中的位置

若要比較有無遮擋前記憶，首先需要一段確實滿足「可見前史 → 自然遮擋 → hidden motion → 可量測重現」的物理軌跡。V7用同一MuJoCo engine，建立rigid T、兩個pusher與固定被動遮擋板。遮擋來自相機的3D幾何，而不是在模型輸出上貼色塊。

GT scene合格只是必要條件；之後仍需codec、clean native dynamics、受控history／memory比較。這裡沒有WM預測，不能從場景通過或失敗推論模型有沒有memory。

## 2. 固定設定與來源

- 三個固定development physical seeds：40000／40001／40002；每段160frames，128×128，原始actions與固定material IDs保留。
- Rigid T本身不形變，追蹤8個固定stem／cap material surface points；不是每一幀重新選附近點。
- V7初始y=−0.40、travel=1.02、motion_frames=120、withdraw=132；板子half_y=0.23，back_wall_y=0.75。其餘見[原設定](../../../configs/world_memory/natural_rigid_development_v7.json)。
- Board-on與board-off重播同一份物理state；render只改遮擋幾何是否可見，不改actions或qpos／qvel。
- 這些參數曾根據開發GT修改，不是untouched test。也不能把與rope不同的板寬／動作設定當成公平的rigid-versus-deformable比較。

## 3. 原門檻怎麼定義？

GT object masks來自geometry segmentation。`occlusion_fraction=(board_off_object_pixels-board_on_object_pixels)/board_off_object_pixels`，分母是無板版本當下仍可見的物體pixels，不是整張圖大小。原本就被工具擋住的部分，不會憑空成為無板版本的可見物體。

- Full：fraction≥0.99且reference object area≥20pixels，須連續至少10frames。
- Clear：fraction≤0.01；僅board-clear仍不夠。
- 可用reappearance：同時clear、object area至少為前32幀中位數的50%（且≥20pixels），以及至少4/8個**known-visible**固定點，連續至少10frames。
- 前32幀都須clear；full區間內物體有至少0.03m位移。Rigid不要求形變。

點位置由MuJoCo geometry local offsets重建並投影，像素中心是63.5；visibility另由saved raster depth與point camera depth比較。深度差<0.006m視作visible；差<0.003m或>0.012m才標known，其餘是ambiguous。這個規則是本benchmark的深度取樣定義，不能宣稱獨立ray-tracing oracle已證明所有物理visibility。

## 4. 重新核對後的正式結果

獨立核對不是只讀producer的passed欄位：重建material coordinates、projection、camera depth，重算pixel fraction、point knownness／visibility、連續區間與位移，再核對所有輸入／輸出hash與三支影片。

| Seed | Full interval `[start,stop)` | Full frames | Valid return interval | Return frames | 原場景門檻 |
|---|---|---:|---|---:|---|
| 40000 | [55,68) | 13 | [86,93) | 7 | FAIL |
| 40001 | [55,67) | 12 | [89,95) | 6 | FAIL |
| 40002 | [55,67) | 12 | [117,125) | 8 | FAIL |

三者都未達連續10frames的有效重現。這是「未達事先指定的可量測場景條件」，不是MuJoCo一定算錯，也不是IWS預測失敗。query-level原本的14frame full gate不能取代整個物體的pixel-level gate。

## 5. 重現區間為什麼中斷？

檢查最長valid-return區間後的第一幀，得到以下**實際失敗的量測條件**：

| Seed／frame | Board occlusion fraction | Reference pixels／門檻 | Known-visible points／門檻 | 不足條件 |
| 40000 / f93 | 0.000 | 298 / 281 | 3 / 4 | enough_known_visible_points |
| 40001 / f95 | 0.000 | 285 / 284 | 3 / 4 | enough_known_visible_points |
| 40002 / f125 | 0.000 | 284 / 285 | 6 / 4 | enough_object_pixels |

前兩個來源的板子已完全沒有遮住物體，但known-visible點數從4降至3；第三個來源的visible reference area是284pixels，低於門檻285pixels。這說明「失敗」部分來自保守的量測門檻與邊界，而不能直接概括成物體沒有重新出現。

![重現門檻邊界](natural_rigid_render_v7_audit/return_boundary_frames.png)

圖中OFF／ON指同物理state的board-off／board-on GT；`a`是board-off object pixels、`p`是board-on known-visible固定點數。每列比較有效區間最後一幀與下一幀；沒有模型輸出。

另存[事後gate sensitivity表](natural_rigid_render_v7_audit/return_gate_sensitivity.csv)：檢查return area fraction=0.45／0.50／0.55，以及minimum known-visible points=3／4／5，觀察區間長度如何變化。**原正式判定仍固定0.50與4，不因其他格子能過就把V7改列合格。** 這是GT量測診斷，不是新的confirmatory gate或memory結果。

若未來修訂GT場景／visibility判準，必須先在development決定、凍結後以新來源驗證；也需檢查raster alias、point所在surface與工具遮擋，不能用這張表直接宣告真實物理原因。

## 6. 全部影片與可重現證據

以下全部是GT。左／右顯示同物理state的不同render條件；沒有IWS預測。

- Seed40000：[影片](natural_rigid_render_v7_audit/media/rigid_paddle_legacy_bend_seed40000.mp4) · [關鍵幀](natural_rigid_render_v7_audit/media/rigid_paddle_legacy_bend_seed40000.png)
- Seed40001：[影片](natural_rigid_render_v7_audit/media/rigid_paddle_legacy_bend_seed40001.mp4) · [關鍵幀](natural_rigid_render_v7_audit/media/rigid_paddle_legacy_bend_seed40001.png)
- Seed40002：[影片](natural_rigid_render_v7_audit/media/rigid_paddle_legacy_bend_seed40002.mp4) · [關鍵幀](natural_rigid_render_v7_audit/media/rigid_paddle_legacy_bend_seed40002.png)

獨立readback共核對480個pixel fractions、7680個point visibility、7680個knownness、11520個material coordinate scalars、3840個depth。最大coordinate差約1.11e−16m、projection差2.84e−14pixels。這證明保存資料與重算一致，**不等於render／visibility的所有物理假設都由另一個renderer驗證**。

原render job `6637071`及`.batch`均COMPLETED0:0；新CPU readback `6636604.4`完成，原始負結果與參數未更改。[獨立報告](natural_rigid_render_v7_audit/report.json) · [原始producer報告](natural_rigid_render_v7_audit/primary_report.json) · [每source CSV](natural_rigid_render_v7_audit/summary.csv) · [邊界診斷](natural_rigid_render_v7_audit/return_boundary_diagnostics.json) · [readback程式](../../../scripts/world_memory/natural_audit.py)。

目前結論是：物理state／固定ID／render資料可重算，但V7不滿足原return gate，不能作已合格的formal rigid recovery benchmark。完整E0–E6仍未完成；新from-scratch訓練線維持survey等待確認。
