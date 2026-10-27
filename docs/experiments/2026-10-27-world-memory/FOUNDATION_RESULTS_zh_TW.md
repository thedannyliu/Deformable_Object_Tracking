# 基本生成診斷結果：AE、單步與連續預測

2026-10-27。兩類各3個預先指定validation來源（static10000、moving10001、contact10002），clean／occlusion-trained模型seed0，L0／L18，共24cases。全部來源／模型／輸出hash、執行計數及64frame影片核對；32,928個保存分數獨立重算，最大差1.67e−16。這是開發診斷，不是新held-out benchmark。

## 先看影片

| 場景 | 未遮擋L0 | 合成遮擋L18 | 關鍵幀 |
|---|---|---|---|
| rope | [GT／AE／單步／連續](media/foundation_v1/rope_occlusion_contact_L0.mp4) | [相同四欄](media/foundation_v1/rope_occlusion_contact_L18.mp4) | [L0](media/foundation_v1/rope_contact_L0_frames.png)／[L18](media/foundation_v1/rope_contact_L18_frames.png) |
| rigid | [GT／AE／單步／連續](media/foundation_v1/rigid_occlusion_contact_L0.mp4) | [相同四欄](media/foundation_v1/rigid_occlusion_contact_L18.mp4) | [L0](media/foundation_v1/rigid_contact_L0_frames.png)／[L18](media/foundation_v1/rigid_contact_L18_frames.png) |

每支影片從source frame32開始，到95，10FPS預覽。左到右：GT、AE、One-step、Open-loop。AE每幀看當前實際RGB，One-step每幀看前9張實際RGB，兩者是privileged controls；Open-loop只看23–31的prefix，後續自行生成。L18是舊合成灰幕診斷，不是自然遮擋。

## 未遮擋時，錯誤在哪裡開始？

以下均為同一occlusion-trained模型在L0的64幀平均。Object IoU是物體色彩mask與renderer物體mask的交並比；Tool IoU只是橘色閾值讀出，並非獨立工具標註。越高越好。static／moving幾乎看不到工具時，Tool IoU也可能因兩邊皆空而得1，不能把它當工具成功。

| 類別／regime | Object：AE | 單步 | 連續 | Tool：AE | 單步 | 連續 |
|---|---:|---:|---:|---:|---:|---:|
| rope/static | 0.9786 | 0.9075 | 0.6445 | 1.0000 | 1.0000 | 1.0000 |
| rope/moving | 0.8141 | 0.6973 | 0.1425 | 1.0000 | 1.0000 | 1.0000 |
| rope/contact | 0.7616 | 0.7022 | 0.6444 | 0.8757 | 0.4319 | 0.0000 |
| rigid/static | 0.9297 | 0.9110 | 0.4235 | 1.0000 | 1.0000 | 0.0781 |
| rigid/moving | 0.8630 | 0.7528 | 0.0700 | 0.6250 | 0.5469 | 0.1562 |
| rigid/contact | 0.8436 | 0.6778 | 0.2427 | 0.3457 | 0.4686 | 0.0854 |

[量化圖](FOUNDATION_DIAGNOSTICS.png)／[全部條件CSV](FOUNDATION_SUMMARY.csv)／[完整來源與hash稽核](FOUNDATION_RESULTS.json)。

## 可以得到的診斷與限制

1. 觀察到：AE在這些固定來源大致能重建物體，但工具色彩與形狀已有偏差，尤其rigid contact；不能說codec完美或是嚴格上限。
2. 觀察到：一步預測也有誤差；每步取得實際歷史後，比連續自行預測維持較好。Rigid連靜態場景的長期形狀／工具都會漂移，Rope contact則在連續預測中丟失工具。
3. 支持的解讀：一般dynamics與generated-history閉迴路偏移已是重要的前置問題；只延長memory不是已被識別的修復方法。這項診斷沒有隔離唯一成因，不能把「一步較好」直接等同於「容量不夠」。
4. 資料限制仍在：Rope contact val10002的GT31→50只有約0.488pixel位移，遮擋內僅兩個action steps有接觸；moving主要平移，幾乎沒有形變。這些來源不能替代新的hidden-deformation資料。
5. 圖像品質、固定點讀出與完整材料身分追蹤是不同證據。3sources／kind沒有足夠外推範圍，沒有source-level顯著性或新memory方法排名。

## 下一步已固定的比較

保留pretrained dynamics的213個原尺寸tensor，顯式適配8→7維action輸入權重，與scratch相同shared AE、600train sources、seed0、3000updates、batch4、BF16與H200比較。這是初始化後fine-tuning；normalized角色對應不是原始world frame校準，AE適配也可能改變latent座標。先評估既定開發來源上的乾淨生成，不做新的test或memory勝負宣稱。

協定：[前置診斷](FOUNDATION_PROTOCOL_zh_TW.md)、[完整研究重設與可保留結論](REDESIGN_AND_VALID_CLAIMS_zh_TW.md)。
