# 官方pretrained模型的原場景對照

2026-10-27。這兩支影片直接使用已完成、已稽核的E1a原始輸出，不是自建MuJoCo重訓模型，也沒有為了這次展示重新推論。固定選最低episode0、sampling seed0、history9，沒有挑最佳影片。

| 官方任務 | 實際影像與pretrained生成 | 關鍵幀 |
|---|---|---|
| Bimanual Rope／camera0 | [比較影片](media/pretrained_examples_v1/bimanual_rope_released_native.mp4) | [Actual／Released native](media/pretrained_examples_v1/bimanual_rope_released_frames.png) |
| PushT／camera1 | [比較影片](media/pretrained_examples_v1/pusht_released_native.mp4) | [Actual／Released native](media/pretrained_examples_v1/pusht_released_frames.png) |

左邊是實際機器人資料的RGB，右邊是完整官方encoder／dynamics／decoder。模型只以實際frame0初始化，frame1起自行生成；展示frame32–95，共64幀。History9保存的是最近生成的latent，沒有每幀注入實際影像。10FPS是預覽播放速度，不據此宣稱原資料的時間間隔。

模型取得已記錄、與影像時間對齊的robot forward-kinematics conditioning；這是已核對的官方資料介面，不是本次新部署policy在真實世界閉迴路操作。原影片與新H264預覽都以相同的lossless predicted_rgb.npy為來源；新影片補足標籤與瀏覽器相容編碼。來源、checkpoint與所有原始completion artifacts均重新核對hash，64幀預覽完整decode，見[manifest](media/pretrained_examples_v1/manifest.json)。

人工檢視：這些例子的生成保留較合理的真實場景外觀，但仍存在位置／形狀與實際影像差異。外觀可信不等於物理狀態或材料點正確，不能因這兩支影片就說官方模型已解決遮擋記憶。

與自建場景影片的差異：後者使用適配AE與scratch dynamics，且以實際0–31的prefix開始預測；兩者的domain、動作與初始化資訊都不同，不能拿畫面或分數直接排名。官方mini-val在本專案屬development診斷，沒有獨立3D材料點GT。

[E1全部來源與歷史消融結果](E1_RESULTS.md)記錄5sources／task、3sampling seeds的量化範圍；[自建場景前置診斷](FOUNDATION_RESULTS_zh_TW.md)另行定位其失敗。官方domain研究與精確物理GT研究必須分開驗收。
