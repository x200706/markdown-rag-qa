# 驗證紀錄

較早的紀錄保留當時的狀況，畫面和限制可能已經改變。

## 2026-12-23 改版與 Gemma 實測

- 用真的 API Key 與 `models/gemma-4-26b-a4b-it` 測完黃金問答集 19 題：Top K = 4 對 15、半對 1、錯 3；Top K = 6 全對。結果見 [EVALUATION.md](EVALUATION.md)。
- 自動測試 30 個全部通過，包含忙線重試、逾時不重試、邊寫邊顯示、Demo 文件鎖定。
- 瀏覽器確認：對話頁在 1145×889、1568×711、375×812 都沒有整頁捲軸；文件管理的新增、編輯、刪除；Key 儲存後重新載入會帶入。
- Hugging Face Spaces 已上線（ZeroGPU），瀏覽器確認對話頁、快速內容與檔案存取限制；線上的登入、文件鎖定與真的提問尚未驗證。
- 參考段落數（Top K）從 4 改成固定 6，依據是 EVALUATION.md 的消融實驗。
- 尚未驗證：macOS / Linux。

## 2026-10-04 淺色 UI 更新

- 後續精簡：Key / 模型只保留在設定頁；移除首頁清除按鈕與下方重複 Sources，來源只在對話內展開。Top K / Port 與部署說明移回 README，不顯示在設定頁。
- 首次管理員初始化加入 UI，仍由服務驗證、存 scrypt；已有帳號、舊明文、異常設定均拒絕 UI 覆蓋。新增三項安全測試後共 24 個測試通過。
- 7863 的未初始化隔離環境已確認建立管理員表單；初始化及重複初始化由自動測試驗證，未在瀏覽器輸入新的管理員密碼。正式帳號保持原狀。
- 瀏覽器從設定頁輸入離線測試 Key / 模型，再於對話提交問題成功取得 mock 回答；只有一個 Sources，來源可展開。
- 傳送列改垂直置中，瀏覽器量測輸入框與按鈕中心 y 均為 765.14px；不同高度元件中心一致。

- 依參考色票 #343434 / #62A4DD / #D2E0EB / #FFFFFF 改為固定淺色；保留原生 Sidebar 與三個內容區。
- 移除介面 Emoji；使用 cdnjs Font Awesome 6.7.2 與 Google Fonts Noto Sans TC，系統黑體作 fallback。
- 移除按鈕光暈及陰影，保留 160ms Hover 動畫；鍵盤 focus 使用明確外框，支援 reduced-motion。
- 外觀整理到 ui/theme.py、ui/styles.css、ui/components.py；新增 FILES_GUIDE.md。
- compileall 成功；21 個既有測試全數通過（11.3 秒），仍有既有 Gradio event loop ResourceWarning。
- 在隔離測試 server 7862 實際檢查對話、文件管理登入與設定頁；瀏覽器確認 Font Awesome / Noto 已載入、button box-shadow 為 none，聊天區與側欄背景為淺色。
- 測試使用暫存文件與測試帳密，沒有送出真正 Gemini 請求。當時的截圖已由新版取代。

## 2026-10-04 密碼儲存更新

- 管理員驗證已改為 scrypt 加鹽雜湊；標準庫實作，不新增依賴。N=131072、r=8、p=1；本機單次計算約 0.5 秒。
- `setup_admin.py` 提供 terminal 隱藏輸入、密碼確認、首次設定 / 重設；`--migrate` 遷移舊明文設定。
- `python -m compileall -q setup_admin.py services ui tests` 成功；`python -m pip check` 正常。
- `python -m unittest discover -v`：21 個測試全數通過（約 12 秒）。
- 新增測試覆蓋隨機 salt、Unicode / 空白密碼、雜湊不可直接作密碼登入、異常參數拒絕、長度限制、初始化、重設、舊設定遷移、設定保留、寫入失敗原檔保留、CLI 確認及輸出不含密碼。
- 本地既有 config 已原地遷移並驗證原帳密可登入；明文密碼欄位已移除，未顯示原密碼或雜湊。其他有效設定保留，未製作明文備份。
- 遷移後實際建立 Gradio App 成功；前端 config 不包含管理員雜湊。此次沒有重新進行全套瀏覽器 CRUD 測試，沿用原 UI，服務與 UI 組裝測試皆通過。
- 尚無登入限速 / MFA / Users DB；已執行的 App 要停止並重啟，才會清除舊 process 中的設定並套用新驗證。
- Windows Gradio 組裝測試仍偶爾出現既有 event loop ResourceWarning，測試仍為 OK。
- 下方 2026-10-01 紀錄描述最初版本；其中明文密碼限制已由本次改動取代。現行設計見 SECURITY.md。

## 2026-10-01 初版紀錄

日期：2026-10-01（Asia/Taipei）。原始 workspace 為空目錄，未初始化 Git，未覆蓋既有程式。依使用者後續要求改為 Sidebar 導覽，包含對話、文件管理、設定；沒有 multi-page routing。

## 執行環境

- Windows、Python 3.12.10。
- 專案獨立 `.venv`。
- Gradio 6.29.0、google-genai 2.26.0；requirements 固定直接依賴版本。
- `python -m compileall -q app.py models retrieval services ui tests` 成功。
- `python -m pip check`：No broken requirements found。
- `python -m unittest discover -v`：13 tests，全部通過。
- 沙箱對 Python TemporaryDirectory 產生的目錄拒絕存取；安裝及測試改於已核准的本地執行環境運行。這是執行環境限制，不是停在失敗狀態。

## 自動測試

| 項目 | 結果與範圍 |
| --- | --- |
| Document CRUD | 建立、讀取、更新、刪除；更新失敗保留舊檔 |
| Index rebuild | Create / Update / Delete 各增加 index version，舊內容移除、新內容可查 |
| Markdown | Front Matter title、保留日期欄位、H1/H2 階層、空文件、長段落、fenced code |
| BM25 | 中文、英文、小寫化、Top K、空 query、無匹配 |
| Citation | Retriever 的 Chunk 產生 metadata，Sources 編號對應，移除越界數字標記 |
| Auth | 正確帳密成功、錯誤 username / password 失敗、未登入不能列出 / 讀取 / CRUD |
| Delete confirmation | 未確認不能刪除 |
| Filename | 相對跳脫、absolute path、Windows drive / ADS、反斜線、保留名稱、Unicode trick 拒絕 |
| Links | 模擬連結路徑拒絕；本環境未建立真正 Windows junction |
| Missing / duplicate / empty | 友善錯誤，同名不覆蓋，空白內容不儲存 |
| I/O failures | 模擬 write / replace / delete PermissionError，轉成 AppError |
| Config | 缺失、未知欄位、重複欄位、無帳密、錯誤 Top K / port 拒絕 |
| Missing Key | 不 crash、不呼叫模型 |
| Gemini | mock 驗證 400 / 401 / 403 / 404 / 429 / 503、連線錯誤、空回應、Key 脫敏 |
| UI assembly | Sidebar、三個導覽項目、session 狀態初始值；沒有全域使用者 Key / login / history |

## 真正啟動與瀏覽器驗證

正常 App 已實際使用 `python app.py` 啟動，terminal 顯示 `http://127.0.0.1:7860`，HTTP `/config` 回傳 200。

最終版本再次啟動後，HTTP config 確認 Sidebar 與三個導覽按鈕存在；直接文件下載路徑回傳 403。驗證後已停止正常與隔離測試 server，避免占用埠號。

瀏覽器已操作：

- Sidebar 垂直導覽、深色樣式、全寬內容；設定頁模型 ID 同步到對話頁。
- Quick Action「使用說明」直接閱讀 Markdown；未輸入 Key 提交問題出現友善錯誤。
- 無 config 時，文件管理登入頁顯示複製 config 的提示。
- 7861 的隔離 UI 測試環境使用暫存文件與測試帳密：錯誤密碼拒絕、成功登入、Create / Read / Update / Delete 全流程、刪除勾選確認、索引重建提示、登出清空管理狀態。
- Sidebar 版再度實測 CRUD；切換頁面後登入狀態保留、登入 panel 正確隱藏。
- 離線模擬模型回應後，原生 Chatbot Sources metadata 與下方 Accordion 顯示實際檢索的 filename、section、chunk id、片段；此測試沒有呼叫 Gemini。
- 同時開啟第二個 Gradio session：API Key 空白、chat history 空白、模型回到預設、管理員未登入；第一個 session 仍保留自己的資料。

測試文件僅存在隔離環境，未改寫正式 documents 的三份示範文件。沒有建立正式 config.txt 或使用真實 API Key。

## 未驗證與已知限制

- 缺少真實 Gemini API Key：未發送真正 API request、未驗證答案品質、實際 quota、特定 Gemma 模型是否存在或可使用。錯誤處理僅由 mock 驗證。
- Python 3.11 與 macOS/Linux 未在此 Windows 環境實際運行；程式依 Python 3.11+ 撰寫，已提供啟動教學。
- 單元測試組裝 Gradio 時，Windows 偶爾顯示 `ResourceWarning: unclosed event loop`；測試結果仍為 OK，瀏覽器功能驗證正常。未宣稱完全沒有第三方 runtime warning。
- 中文單字 token 可能匹配到只共享單一字元的文件；Top K Sources 是檢索候選，不是每個引用的語意證明。
- 過長 fenced code 保持完整，可能超過 chunk 軟上限；大文件或 context 可能導致模型請求超限。
- 明文管理員密碼、無登入限速、無文件讀取权限、無多人衝突偵測、單 process；只適合 Local / Demo / MVP。
- 文件及問題送 Google 才能生成 AI 答案；不是離線 LLM。

完整安全限制及未來 Vector + BM25 + RRF 的擴充方向見 README。
