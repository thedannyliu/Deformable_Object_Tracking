# Weekly Progress V7 — 50 slides

[English PPTX](../../../../results/weekly_progress_20261027_v7/Weekly_Progress_EN.pptx) · [50 頁詳細繁體中文講稿](SPEAKER_NOTES_zh_TW.md) · [English notes](SPEAKER_NOTES_EN.md) · [總覽預覽](../../../../results/weekly_progress_20261027_v7/contact_sheet.png)

本版將 V6 與已查核的五頁補充材料整合成單一檔案，保留原有 38 支嵌入影片。第 49、50 頁仍為個人 PushT／rope-routing 網站 demo 的空白頁。歷史 V6、各補充檔與兩次未通過版面檢查的草稿均保留。

| 頁數 | 內容與閱讀範圍 |
|---|---|
| 1–9 | 六部手標影片：數值總表與各 tracker 的既有預測視覺化 |
| 10–26 | IWS pipeline、官方權重診斷、legacy 模擬實驗與方法限制；E6 評估仍未齊全 |
| 27–29 | 無遮擋、無擋板的 legacy scratch／pretrained-init + fine-tuning 比較；不是原封不動的官方模型 |
| 30–33 | 自然遮擋 GT 開發與原始 gate；舊 raster confidence 不等於精確材料 visibility |
| 34–39 | 官方實拍 PushT 的 partial 黑條與 current-image codec controls |
| 40 | 匹配 cloth 場景 GT；沒有 learned cloth world-model 結果 |
| 41–43 | 官方 released checkpoint 的 clean／partial／full 六組正式收尾 |
| 44–45 | 自然繩索場景的藍色 readout 校準與 decoder-only reconstruction 改善 |
| 46 | Cloth 相同近期輸入的時間窗口；晚期重現已有新視覺線索 |
| 47–48 | Visibility 的 MSAA 與 legacy state／render phase 校準；沒有重算模型分數 |
| 49–50 | 預留的個人網站 demo 空白頁 |

本次只整合已完成的證據並修正文案，沒有新增模型訓練、推論或資料收集。自然遮擋的 learned A/B/C、具備合格 clean dynamics 的 baseline，以及 E6 的全部預測評估仍未完成。從零訓練另見待確認的 survey。

所有既有 16 個數值表、83 個媒體 part（含 38 個 MP4）均與 V6 逐 byte／文字比對一致；50 頁標題與中文講稿逐頁對應，413 個內部 package relationship targets 已檢查。詳見 [結構驗證](VALIDATION.json)、[獨立交付驗證](DELIVERY_CHECK.json)、[逐項文案更正](SLIDE_CORRECTIONS.json)、[來源 hashes](SOURCE_MANIFEST.json) 與 [科學證據索引](EVIDENCE_MAP.md)。

預覽為 Pillow／DejaVu 的近似排版，影片顯示 poster frame；**沒有原生 Office render 或播放驗證**。PPTX 的實際影片內容沿用已完整解碼驗證的既有媒體。講稿為獨立 Markdown，本版 PPTX 內保留英文 presenter notes。

可重建入口：[builder](../../../../scripts/update_weekly_gt_calibration.py)；獨立查核 operator 存於本目錄 `delivery_check_operator.txt`。兩者包含本機歷史輸入路徑；重建應使用新輸出位置，勿覆寫已發布版本。
