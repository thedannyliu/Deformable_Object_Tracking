# 六部已標註影片：材料點追蹤觀察

整理：2026-10-12 [codex]。來源：使用者本次提供的人工視覺 review。
以下保留觀察與不確定性，並非本輪重新觀看全部影片或重新計算的 benchmark。
模型為 **VGGT + TAPIP3D continuous**、**CoTracker3 online**、**BootsTAPIR**、
**AllTracker**。不可混用 progressive 結果。數值證據另見
[六片正式結果](../docs/Six_Clip_Comparison_Results_zh.md)。

## 標註身分與事件術語

共 23 個 query（rigid 4+4+3、deformable 4+6+2）。擦桌 query 在原始 frame 102，
其餘 frame 0。實際 query、座標、hash、run 路徑見 [registry](six_clip_registry.json)。
只有 ALOHA query 檔有具語意的 description：p0 右上、p1 左上、p2 左下、p3 右下。
其他檔案多為數字 description，下面「遮擋點／右肩」等是使用者語意描述，
**尚未逐一對到 p-ID**；不得從敘述順序自行指定 ID。左右沿用原觀察者視角。

| 標籤 | 可觀測現象 | 尚未確定的原因 |
|---|---|---|
| BG-lock | 物體移動，預測留在桌面或舊座標 | 背景初始化、matching、座標／顯示、更新機制 |
| False-hidden | 人工認為可見，模型輸出 hidden | 遮擋 head、confidence threshold、錯誤對應 |
| Drift | 點滑入物體內部或附近 | 外觀歧義、尺度／幾何與 tracking 誤差 |
| Identity-switch | 點出現在另一表面、手臂、角或腰部 | 原材料點身分遺失 |
| No-recovery | 遮擋／出界後再現仍未追回 | 需區分真正再現與材料身分不可判 |

「hidden」可能合併遮擋、出界與低 confidence；不能從 overlay 圖示推斷模型有
獨立的三類輸出。未提供時間戳的事件保留相對順序，精確 frame bounds 待補。

## R1 — Yellow block（rigid_yellow_block）

黃色同材質、同顏色長方塊；標註朝上一面的四角。機械手臂下降拿取，遮住部分
點，再將方塊舉起。靜止期與拿起後形成清楚事件分界。

| 模型 | 觀察過程 | 恢復／失敗 |
|---|---|---|
| VGGT + TAPIP3D continuous | 靜止穩定；手臂下降遮擋時看似合理。舉起後開始不準，仍可見的點被判不可見；兩點似漂至方塊中間 | 開始不準後直到結束皆未恢復；False-hidden + Drift |
| CoTracker3 online | 靜止穩定；下降遮擋看似合理。拿起時兩點漂至旁邊桌面，被留在桌上；另有一點先偏移，之後 hidden | 兩個桌面點後續不再移動；另點失追 |
| BootsTAPIR | 整體與 CoTracker3 相似 | 三個點留在桌面；未提供第四點獨立軌跡描述 |
| AllTracker | 使用者描述與 CoTracker3 很相似 | 未單獨提供逐點差異，不補造點數或細節 |

診斷價值：rigid 也會在 lift onset 失效，不能把 BG-lock 單獨當成 deformation
問題。需比較 lift 前後 raw coordinates、visibility scores 與 source frames。

## R2 — Patterned tray（rigid_patterned_tray）

橘白格紋長方形籃子，追蹤四角，手臂移動籃子。敘述分為 A：被遮擋的角；
B：後來離開視野的角；C、D：全程清楚可見的兩角。A 的部分 GT 時刻位於
快被擋住但尚未完全擋住的邊界，需盲審。

| 模型 | A 遮擋角 | B 後來出界角 | C、D 全程可見角 |
|---|---|---|---|
| VGGT + TAPIP3D continuous | 初段處理尚可；後續非完美但距離不遠，遮擋增加後失追 | 原敘述僅提到初始點，未完整交代後續表現，待補 | 一點莫名 hidden 並留在原處；另一點追得好 |
| CoTracker3 online | 判不可追，後續對到其他物體／位置 | 追到桌面；尚無遮擋時已一直判 hidden。使用者懷疑角與桌面同白色 | 一點好；另一點一移動就留在原處，可能是初始化問題 |
| BootsTAPIR | 能判遮擋，但遮擋一段時間後停在原處失追 | 正常追蹤直到出界 | 一點精準；另一點移動後停在原處，初始化待查 |
| AllTracker | 正確判遮擋，持續一段時間後原地失追 | 初期追得好，之後過早判遮擋 | 一點尚好但非完全精準；另一點移動後原地不動，初始化待查 |

診斷價值：多模型在同一可見角失敗，優先查 query 是否落在背景、邊界混合
像素或 resize 後位置變化。不可僅因多模型失敗而直接修改 GT。

## R3 — Rubik’s cube（rigid_rubiks_cube）

機械手臂將魔術方塊從架子第二層搬到第三層。標註中心、右上、右下三點。
手臂接近中心但觀察者認為未實際遮住；右上無遮擋，右下在放上架時遮住。

| 模型 | 觀察過程 | 恢復／限制 |
|---|---|---|
| VGGT + TAPIP3D continuous | 手臂接近時，未被遮的右上被判 hidden；拿起時三點全 hidden | 放上去後中心追回；右下搬運中曾顯示但留在原處。右上後續未細述 |
| CoTracker3 online | 三點基本有追到且滿精準；右上仍有小偏差 | 使用者評價良好，未給事件時間戳 |
| BootsTAPIR | 使用者描述「追到95%，很不錯」 | 這是主觀評價，**不是 PCK、AJ 或 accuracy=95%** |
| AllTracker | 中心追得不錯；右上途中誤判遮擋，之後一直 hidden；其餘兩點表現好 | 「90分」是主觀印象，不是計算分數 |

使用者指出此片原地不動較少，彩色物體與白背景的對比可能有關。
仍需 matched texture control；不能跨這三片直接確立顏色因果。

## D1 — ALOHA paper towel（aloha_high_ep000_5to10）

同色同材質廚房紙巾，追蹤四角；由直立、四角可辨，慢慢放為平躺，無明顯
大摺疊。機械手臂過程會擋到除左下以外的點。

| 模型 | 下方兩角 | 上方兩角與再現 |
|---|---|---|
| VGGT + TAPIP3D continuous | 兩點直接留在桌面；不能排除 query 初始未落在材料上 | 上方一點在往後倒時判 hidden／出界，GT 回來後仍 hidden，之後顯示卻追到手臂；右上對手臂遮擋判斷正確 |
| CoTracker3 online | 兩點直接留在桌面；初始化待查 | 兩個上角在向後倒時判 hidden／出界，持續至結束 |
| BootsTAPIR | 兩點皆成功追蹤 | 左上在真正出界前提早 hidden，之後持續；右上起初手臂遮擋造成些許偏移但仍在紙巾上，後續再次遮擋後失追 |
| AllTracker | 左下成功；右下無明顯原因判 hidden，並留在初始位置 | 左上在 GT 出界前提早 hidden，回來後仍有一段 hidden 且未追回；右上起初尚可、遮擋後漂至旁邊，後續正確 hidden，再現瞬間短暫追回後又失追 |

診斷價值：BootsTAPIR 下方成功、其他模型下方失敗，不支持「一定是標錯」；
需查每個 adapter 的有效 query（含 pixel-center、resize 與採樣 footprint）。

## D2 — Shirt folding（youtube_cloth）

第三人稱觀看雙手折純黑 T-shirt。六點為領口兩點、肩袖連接兩點、腋下兩點。
先平攤，從無圖案背面開始，後續露出有圖案面；未標註任何圖案點。
先兩側向中間折，再上下對折。翻面後原表面 query 是否 hidden 是定義問題，
不是光看同一投影位置就能決定。

| 模型 | 左右向中間折 | 上下折／結尾 |
|---|---|---|
| VGGT + TAPIP3D continuous | 初期平坦小移動跟得上，手拉遮擋也有反應。右肩折過去後若原面朝下，hidden 合理；右腋下仍判原位置則錯。右領口因手遮擋偏到旁邊；左側類似但左領口沒問題。肩與腋下點先 hidden 再回到原位置 | 強形變的上下對折沒跟上，停在原處 |
| CoTracker3 online | 對折後肩與腋下持續 hidden | 上下折開始移動仍追得上；形變時左領口 hidden，但人眼也難確認；右領口尚未明顯形變時仍有跟到。較快速對折後全 hidden 至尾端；最後原右腋下卻重新出現在未標註的腰部折點 |
| BootsTAPIR | 類似 CoTracker3，但左右對折後已六點全 hidden | 一直到結束皆 hidden |
| AllTracker | 使用者認為與 CoTracker3 相同 | 區別是沒有結尾錯點重新出現 |

診斷價值：先確認追的是具 sidedness 的表面點、厚度忽略的材料點或語意角點。
不能把背面同位置視為正面重現，也不能強迫人眼不可辨識的時刻提供精確 GT。
對錯誤重現另記 identity-switch，不與 visibility recall 混成「恢复」。

## D3 — Table wiping（youtube_wipe_table）

灰藍素色抹布，四周較粗包邊；初始已略摺，標註右邊兩點。擦拭中出現快速
翻面、摺疊與混亂形變。這裡「一開始」指 query frame 102 之後的追蹤片段。

| 模型 | 翻過來開始擦拭 | 後續 |
|---|---|---|
| VGGT + TAPIP3D continuous | 原地停住、失追 | 預測座標一直原地到結束 |
| CoTracker3 online | 判 hidden | 一點在抹布再次經過附近、但明顯未碰到該位置時，出现在桌面上（遮擋前最後座標），之後固定；另一點持續 hidden |
| BootsTAPIR | 與 CoTracker3 相同 | 同樣的桌面錯誤重現／持續 hidden 描述 |
| AllTracker | 幾乎全程 hidden | 中途一幀顯示在某個包邊但不是所標角，之後再 hidden |

診斷價值：包邊可辨識不等於角點身分可辨識。兩個 queries、少量可見 GT
不足以建立一般性的 occlusion-recovery 排名。

## 從洞見到可驗證問題

| 問題 | 控制與需要的證據 | 可推翻假設的結果 |
|---|---|---|
| 原地停留是不是更新間隔？ | 每個 source frame 的 raw tracks、score、window/update index，對照原速 overlay；標出 chunk seams | raw coordinates 持續更新但追到桌面，則不是單純播放／更新停頓 |
| 是否 query 初始化偏差？ | 原 query + resize 後 query 疊圖；盲審位置；另立受控 pixel perturbation，保留原 baseline | 正確落點與鄰近初始化皆失效，表示單靠初始化不足解釋 |
| 是否低紋理／背景同色？ | 相同 geometry、camera、motion、occlusion 下改變 texture，固定 material UV | 換紋理仍同樣失效，削弱單一外觀解釋 |
| Visibility head 是否造成表面上失追？ | 同時畫 hidden tracks 與 score，分開誤差和 visibility confusion | 位置已漂走，不能只調 threshold 當作恢復 |
| 翻面後到底是不是同一點？ | 預先定義 sidedness、visible/occluded/out-of-frame/ambiguous，兩位標註者盲審 | 人工也無法辨識就標 ambiguous，不算可見恢復 GT |

現有 CoTracker adapter 使用 step/window 更新，但最終輸出包含每幀 cumulative
predictions；BootsTAPIR 是 full-sequence offline。此程式事實不能單獨排除 bug，
卻表示跨模型共同的原地停留不能直接等同「模型沒到更新時間」。

下一次標註應補 event start/end source-frame IDs、point ID、可見狀態、身分確定性、
預測落點物體、恢復是否為同材料點與 reviewer。既有稀疏標註只有隱→顯轉移
樣本，無法給精確恢復時間；參見 [annotation events](../docs/experiments/2026-09-17-review/annotation_events.json)。
