# 先看這份：檔案怎麼分工

這個專案可以想成三層：畫面、處理事情的服務、放文件的資料夾。你平常不需要讀完全部 Python。

## 想改什麼，就看哪裡

| 你想做的事 | 開哪個檔案 |
| --- | --- |
| 改顏色、字體、CDN 網址 | `ui/theme.py` |
| 改間距、按鈕動畫、圖標樣式 | `ui/styles.css` |
| 改側欄選單、整體頁面組合 | `app.py` |
| 改對話畫面的欄位或按鈕 | `ui/chat_tab.py` |
| 改文件管理或登入畫面 | `ui/documents_tab.py` |
| 改設定頁 | `ui/settings_view.py` |
| 改頁面大標題的共同樣式 | `ui/components.py` |
| 增加快速內容按鈕 | 不用改程式：登入「文件管理」，在列表下方勾選 |
| 改知識庫內容 | `documents/` 裡的 `.md`，也可從文件管理操作 |
| 預設管理員帳密 | `services/config_service.py` 的 `DEFAULT_ADMIN_*`；設定過就不再有效 |
| 重設管理員帳密 | 部署者執行 `python setup_admin.py`，不必改 Python |
| 改啟動模型、Top K、埠號 | `config.txt`，修改後重啟 |

`chat_tab.py` 和 `documents_tab.py` 沿用初版檔名；現在實際由側欄切換顯示。

## 按下傳送，程式怎麼跑？

`ui/chat_tab.py` 接到問題 → `services/rag_service.py` 找資料並組提示 → `retrieval/bm25.py` 評分文件片段 → `services/gemini_service.py` 呼叫模型 → UI 顯示答案和真實文件來源。

快速內容按鈕只讀指定 Markdown，不走 Gemini。

## 儲存文件，程式怎麼跑？

`ui/documents_tab.py` 先確認登入 → `services/document_service.py` 驗證檔名並寫入 `documents/` → `services/rag_service.py` 重建 BM25。從 UI 修改文件不需要重新啟動。

`retrieval/chunker.py` 負責按 Markdown 標題切段；`models/chunk.py` 定義文件、片段、來源的資料格式。未來換搜尋方式，主要改 `retrieval/`，不用重寫 UI。

## 帳密怎麼處理？

沒設定過時用預設帳密；部署者執行 `setup_admin.py` 後→ `services/password_service.py` 加鹽產生 scrypt 雜湊 → `services/config_service.py` 儲存設定 → 登入時由 `services/auth_service.py` 驗證。UI 不能重設或覆蓋既有管理員。

`config.txt` 保存雜湊，不能用它解密原密碼。這部分的原理與 DB 儲存考量，見 `SECURITY.md`。

## 外觀的網路需求

Font Awesome 由 cdnjs 載入，Noto Sans TC 由 Google Fonts 載入。沒有網路時會使用系統黑體，圖標可能不顯示，按鈕文字仍可辨識。深淺色與主題色由使用者選擇，不跟隨系統；配色在 `ui/theme.py` 的 LIGHT、DARK、ACCENTS。

改 Python、CSS 或 CDN 設定後，停止 server 並重新執行 `python app.py`，再重新整理瀏覽器。
