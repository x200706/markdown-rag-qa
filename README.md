# AI 知識庫（markdown-rag-qa）

**[線上 Demo](https://x200706-markdown-rag-qa.hf.space)**：放在 Hugging Face Spaces，閒置後第一次打開要等一下。不用 Key 就能看示範文件，提問要填自己的 Gemini API Key。

可以對自己的 Markdown 文件發問的網頁工具：先用 BM25 找出相關條文，再讓 Gemma 根據條文回答，並附上出處。用 Python 和 Gradio 製作，檢索部分自己實作，沒有用 LangChain 之類的框架。

![對話頁：問退費金額，回答列出計算過程與出處](screenshots/chat.png)

*畫面中的回答是 Gemma 對黃金問答集 G1 題的實際回答。*

## 特色

- **回答附出處**：來源由程式依檢索結果產生，模型不能自己編；文件沒寫的會說資料不足。
- **檢索自己實作**：依標題切段加 BM25，支援中英文，不需要向量資料庫。
- **可調整參考段落數**：每次提問交給模型 4 到 8 段，預設 6；越多越不容易漏條文，也越耗 Token。
- **邊寫邊顯示**：Google 忙線時自動重試，等太久會說明原因。
- **網頁上管理文件**：左邊寫 Markdown、右邊即時預覽，儲存後立刻可以問。
- **自備 API Key**：Key 可以存在自己的瀏覽器，伺服器不保存。
- **介面**：深淺色模式、八種主題色、可自訂的快速內容按鈕。

| 左右對照編輯 | 深色模式與主題色 |
|---|---|
| ![文件編輯器](screenshots/editor.png) | ![深色模式與扇形選色](screenshots/dark.png) |

## 評估結果

用自編的[黃金問答集](tests/golden_qa.md)測試：19 題，出自虛構的健身房合約和保險條款，專挑跨條文計算、邊界值和「文件沒寫」的題目。

| 項目 | 結果 |
|---|---|
| Gemma 回答（Top K = 4） | 19 題中對 15 題、半對 1 題、錯 3 題 |
| 檢索 Recall（17 題有標註條文） | Top K = 4 為 90.2%；6 為 100% |
| 需要的條文全部找到 | Top K = 4 為 70.6%；6 為 100% |
| MRR | 1.000 |

沒答對的 4 題都是檢索漏了條文，沒有出現算術錯誤，所以預設值後來從 4 改成 6；改成 6 之後還沒有重測 Gemma 的回答。題目少又是自編的，不代表真實文件上的表現。各題回答、指標定義與限制見 [EVALUATION.md](EVALUATION.md)。

## 快速開始

需要 Python 3.11 以上，以及自己的 [Google AI Studio](https://aistudio.google.com/) API Key（只看文件不用 Key）。

```powershell
git clone https://github.com/x200706/markdown-rag-qa.git
cd markdown-rag-qa
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

打開 <http://127.0.0.1:7860>，到「模型設定」填 Key 後就能提問。文件管理預設帳密是 `admin` / `admin`，只適合本機試用。macOS / Linux 與管理員設定見 [Installation](#installation)。

想看程式的話，先讀[檔案指南](FILES_GUIDE.md)。

## Architecture

```text
documents/*.md → Markdown Parser → Heading / Paragraph Chunking
                                           ↓
                                     BaseRetriever
                                           ↓
                                      BM25 Top K
                                           ↓
                               RAGService / Prompt Builder
                                           ↓
                                  GeminiService (BYOK)
                                           ↓
                          Answer + program-controlled Sources
```

UI 不直接做檔案 I/O、BM25 計算或 Gemini 呼叫。`app.py` 只負責組裝服務與啟動。唯一直接依賴是 Gradio 與 google-genai；BM25 用標準函式庫實作 Okapi BM25（k1=1.5、b=0.75、正值平滑 IDF）。中文使用單字及相鄰雙字詞，英文使用小寫詞彙；此簡單 tokenizer 有單字誤匹配的取捨。

| 路徑 | 負責內容 |
| --- | --- |
| `app.py` | 組裝服務、Sidebar 與三個內容區；本機僅綁定 127.0.0.1 |
| `ui/theme.py` / `ui/styles.css` | 深淺色與主題色、Noto 字體、Font Awesome CDN、間距與 Hover 動畫 |
| `ui/components.py` | 共用頁面標題與圖標 |
| `settings.py` | 根目錄、預設模型、快速內容設定檔路徑 |
| `services/quick_action_service.py` | 讀寫 quick_actions.json（快速內容勾選的文件） |
| `models/chunk.py` | Document、Chunk、Source、RAGResult dataclass |
| `retrieval/chunker.py` | 標題階層切段、長段落細分、忽略程式碼內的標題 |
| `retrieval/base.py` | 可替換的 build_index / retrieve 介面 |
| `retrieval/bm25.py` | Tokenizer、BM25 計分、執行緒安全索引快照 |
| `services/document_service.py` | Front Matter、合法檔名、本地 CRUD、原子更新 |
| `services/config_service.py` | 讀取及驗證 config.txt |
| `services/auth_service.py` | 帳密驗證、管理操作的授權檢查 |
| `services/password_service.py` | scrypt 加鹽雜湊、格式與成本驗證 |
| `setup_admin.py` | 本機 terminal 隱藏輸入設定密碼、遷移舊設定 |
| `services/gemini_service.py` | 呼叫模型並邊寫邊回傳、忙線重試、時間上限、友善錯誤 |
| `services/rag_service.py` | 重建索引、檢索、prompt、回答、Sources |
| `services/errors.py` | 可安全顯示的 AppError |
| `ui/chat_tab.py` | 對話、Quick Actions、session history、可展開來源 |
| `ui/documents_tab.py` | 登入、CRUD UI、每個管理入口驗證 session |
| `ui/settings_view.py` | API Key 與模型 ID；儲存、清除、帶入都在瀏覽器（localStorage） |
| `documents/gym_contract.md` / `insurance_policy.md` | 虛構示範合約與保單 |
| `tests/golden_qa.md` | 黃金問答集（標準答案，不要放進 documents/） |
| `tests/eval_retrieval.py` / `tests/llm_results.md` | 計算檢索指標、產生 EVALUATION.md；Gemma 實測紀錄 |
| `tests/test_app.py` | 服務、安全、錯誤處理、重試與邊寫邊顯示、UI 組裝測試 |
| `tests/test_password_security.py` | 雜湊、初始化、重設、遷移與失敗保護測試 |
| `tests/serve_fixture.py` | 臨時文件、測試帳密、離線模擬模型的 UI 測試環境 |
| `requirements.txt` | 已驗證的直接依賴版本 |
| `config.example.txt` / `.gitignore` | 設定範例、排除真實設定與環境檔 |

## Installation

需要 Python 3.11 以上。以下指令都在專案資料夾裡執行。

### Windows / PowerShell

```powershell
cd markdown-rag-qa
python --version
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item config.example.txt config.txt
python setup_admin.py
notepad config.txt
python app.py
```

第一次執行 `Copy-Item` 即可；已有 config.txt 時保留原設定。執行 `python setup_admin.py` 輸入管理員帳號與密碼（密碼輸入不顯示，至少 12 字元），再啟動 App。Notepad 僅用來改模型、Top K 或埠號，請不要填入明文密碼。

也可以跳過 `setup_admin.py`：沒設定過管理員時，預設帳號、密碼都是 `admin`（Demo 用），登入頁會顯示提示。執行 `setup_admin.py` 設定後，預設帳密就失效。

PowerShell 若阻止 activate，可只允許目前程序執行本機腳本：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

或完全不 activate，直接用虛擬環境 Python：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

### macOS / Linux

```bash
cd markdown-rag-qa
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp config.example.txt config.txt
python setup_admin.py
nano config.txt
python app.py
```

瀏覽器開啟 <http://127.0.0.1:7860>。深淺色在側欄切換，主題色在右下角畫板。若更改埠號，以 terminal 的 local URL 為準。停止 Server：在執行視窗按 **Ctrl+C**。離開虛擬環境：`deactivate`。

## Configuration

真實 `config.txt` 已被 `.gitignore` 排除；不要 commit、分享或把 API Key 放進此檔。範例：

```ini
ADMIN_USERNAME=admin
ADMIN_PASSWORD_HASH=scrypt$131072$8$1$<salt>$<hash>
GEMINI_MODEL=models/gemma-4-26b-a4b-it
TOP_K=6
PORT=7860
```

以上 `<salt>` 與 `<hash>` 只是格式說明，不可直接貼入當作有效設定。請執行 `python setup_admin.py` 自動產生；也可不複製範例，讓此工具建立 config.txt。新密碼至少 12 字元、UTF-8 不超過 1024 bytes，空白不會被裁切。重新執行工具可更新帳號及重設密碼。請使用本機互動式 terminal，密碼不透過命令列參數傳入。

設定使用 UTF-8、每行 `KEY=value`；未知或重複欄位會拒絕。`TOP_K` 是「模型設定」裡參考段落數的預設值，範圍 4–8；PORT 範圍 1024–65535。變更設定或重設密碼後需重新啟動 App，已執行的 App 不會自動重新載入帳密。

### 從舊版明文設定遷移

```powershell
cd markdown-rag-qa
.\.venv\Scripts\python.exe setup_admin.py --migrate
```

此指令把既有 `ADMIN_PASSWORD` 轉成 `ADMIN_PASSWORD_HASH`，保留原帳密及其他有效設定，採原子更新且不製作明文備份。完成後重新啟動 App。若舊檔已被分享、commit 或備份，轉換不會抹除那些副本，建議再用 `setup_admin.py` 換一個新的長密碼。

App 拒絕以舊版明文欄位登入，並提示遷移；沒有明文驗證 fallback。

config 不存在或尚未填密碼雜湊時，使用預設帳密 `admin` / `admin`。設定檔格式錯誤或仍是舊明文密碼時不會退回預設帳密，登入會停用，請由部署者修正。

也可用 `PORT` 環境變數覆寫埠號：PowerShell `$env:PORT="7861"`，macOS/Linux `PORT=7861 python app.py`。

## Gemini API Key 與模型

1. 在側欄選擇「模型設定」，於 **Gemini API Key** password 欄位輸入自己的 AI Studio Key。
2. 在 **模型 ID** 填入此 Key 可使用、支援文字 generateContent 的模型。
3. 預設 `models/gemma-4-26b-a4b-it`；可以在 config 的 `GEMINI_MODEL` 設定預設值，或在 UI 暫時改選。
4. `models/...` 形式也會原樣傳給 SDK。能不能用取決於你的 Key 有沒有權限，請以 AI Studio 當下列出的模型 ID 為準。
5. SDK 用法是 `from google import genai`，`genai.Client(api_key=...).models.generate_content_stream(model=..., contents=...)`，沒有使用舊版 `google.generativeai` 或 `GenerativeModel`。

官方參考：[Google Gen AI Python SDK](https://github.com/googleapis/python-genai)、[Generate Content API](https://ai.google.dev/api/generate-content)、[AI Studio](https://aistudio.google.com/)。模型可用性與收費由 Google 管理。

伺服器不把 Key 寫進檔案或設定，也不記錄錯誤原文。每次提問時，Key 會從瀏覽器經過執行本程式的伺服器送到 Google，用完就關閉連線。只有按「儲存」才會存在自己瀏覽器的 localStorage（未加密），按「清除已儲存的 Key」即可移除。不同 session 不共用 Key、登入狀態或對話。

**Local-first 不表示 LLM 離線**：AI 問答會把問題及檢索片段傳給 Google，Quick Actions 與文件管理則不需要 Gemini。

## 操作：對話

1. 在側欄選擇「對話」。管理員有設定快速內容時，不用 Key 就能點按鈕閱讀文件。
2. 若要問 AI，先到「模型設定」填 Key，再回到對話。
3. 輸入問題，例如「年繳型用滿 6 個月後退會可以退多少？」，按「傳送」或 Enter。Gemma 會先思考，通常要半分鐘到一分鐘。
4. 回答可能含 `[1]` 等來源編號。Sources 只在該回答後的原生 Chatbot 可展開區塊顯示；手機可點擊閱讀，不依賴 hover。
5. 重新載入頁面會建立新的 session；首頁不設額外清除按鈕。

每個自然語言問題是獨立檢索：歷史目前只供 UI 閱讀，不送給模型，因此請在追問中寫明主題。檢索無結果時直接提示資料不足，不消耗模型請求。

Sources **列出實際送入模型的檢索候選片段**，不代表模型逐一使用了所有片段。filename、section、chunk id 和編號由程式固定產生；模型只可引用這些編號，越界數字標記會被移除。來源 metadata 的正確性不等於答案每個事實都經語意驗證，仍需閱讀原文確認。

## 操作：文件管理

1. 在側欄選擇「文件管理」。沒設定過就用 `admin` / `admin` 登入，否則用 setup_admin.py 設定的帳密。錯誤帳密只會顯示「帳號或密碼錯誤」。
2. **新增文件**：按 ＋，填文件名稱、包含 `.md` 的 Filename（如 `rules.md`）和 Markdown，按「儲存」。
3. **編輯**：按文件右邊的鉛筆，左邊改內容、右邊即時預覽，再按「儲存」。「返回列表」不會寫入檔案。
4. **刪除**：按垃圾桶，勾選確認後按「確認刪除」。無回收桶，請自行備份重要文件。
5. 按「登出」清除 session 登入與編輯資料。
6. UI CRUD 成功後**自動重建整個 BM25 index，不需重啟**。不同 session 共用文件與索引，各自保留對話。
7. 若用外部編輯器修改 documents/，需登入後按列表上方的重新整理圖示，或重新啟動。第一版沒有檔案 watcher。

## 操作：模型設定

在側欄選擇「模型設定」，填寫 API Key 與模型 ID；按「儲存」會以未加密的 localStorage 存在這台電腦的瀏覽器，伺服器不保存；共用電腦請不要儲存。「參考段落數（Top K）」可以選 4 到 8，拉動後立刻生效，也會記在這個瀏覽器：越大越不容易漏掉條文，但會用掉比較多 Token。預設值和埠號由部署者在 config.txt 修改後重啟套用。

### 部署到 Hugging Face Spaces

先登入一次（`.venv\Scripts\hf auth login`），之後每次 commit 完執行這行，就會更新 [Space](https://huggingface.co/spaces/x200706/markdown-rag-qa)：

```powershell
.venv\Scripts\python tools\deploy_space.py
```

免費帳號的 Gradio Space 只能選 ZeroGPU，但程式本身用不到 GPU；`app.py` 裡的 `zero_gpu_placeholder` 只是為了通過 ZeroGPU 的啟動檢查，不會被呼叫。在網頁上新增的文件，Space 重新啟動後會消失。

### 公開 Demo 時鎖住示範文件

在 Hugging Face Spaces 上執行時，`settings.py` 的 `DEMO_DOCUMENTS` 三份文件不能修改或刪除，其他文件不受影響。本機不會鎖；部署到別處可設環境變數 `PROTECT_DEMO_DOCUMENTS=1`。

## Documents

文件位於專案的 `documents/`。啟動時若目錄不存在會建立；空目錄也能啟動。只讀取目錄第一層的合法小寫 `.md` 檔，UTF-8 編碼。

Filename 限制：1–80 個英數字、底線或連字號，首字需英數字，加上 `.md`。例如 `company_rules.md`。拒絕 `../`、absolute path、反斜線、磁碟機路徑、Windows ADS、保留裝置名稱與 symlink。新增同名文件不覆蓋；空白文件不能透過 UI 儲存，外部空白文件不產生 Chunk。外部不合法或不可讀文件會跳過索引。

可使用簡單 Front Matter（非完整 YAML）：

```markdown
---
title: 請假規定
created_at: 2026-10-01
updated_at: 2026-10-01
---

# 請假規定

## 病假

病假超過三日需要提供醫療證明。

## 事假

事假需要提前三個工作日申請。
```

title 優先取 metadata，再取第一個 H1，最後取檔名。Chunk 保留 id、file、title、section、text。切段支援 ATX 標題（`#` 至 `######`），section 保留完整標題階層；長段落優先按段落及句界拆分，最後才處理超長連續字串。Fenced code 保持完整，不在程式碼區塊中硬切，因此超長 code block 可能超過 1600 字軟限制。

UI 儲存會正規化 `title` 與文件內文，保留既有的簡單 metadata 欄位；第一版不提供日期 metadata 編輯器，也不會自動更改日期。

### 設定快速內容

登入「文件管理」，在文件列表下方勾選要顯示的文件，按「儲存快速內容」。還沒設定過時，本機不顯示按鈕，線上 Demo 會顯示三份示範文件。設定存在 `quick_actions.json`；按鈕文字使用文件名稱，刪除文件後按鈕會自動消失。

## Security 與 MVP 限制

- **config.txt 只保存加鹽 scrypt 密碼雜湊，不保存明文密碼或解密金鑰。** 仍只適合 Local development / Demo / MVP，尚未加入 production 所需的其他認證保護。完整設計與 DB 儲存考量見 [SECURITY.md](SECURITY.md)。
- 本機只監聽 `127.0.0.1`、`share=False`；只有在 Hugging Face Spaces 上才對外開放，那是公開 Demo，請勿放入真實或敏感文件。
- UI 隱藏不是授權依據：所有文件列表 / 讀取 / CRUD / 索引更新 callback 都檢查 server-side session state。API 可見性 private 只是降低暴露，並非正式 RBAC。
- `gr.State` 保留 session 的登入與歷史；伺服器不保存 Key。重新載入頁面會重設 UI session。
- 公開對話可以檢索所有文件；這版**沒有文件讀取權限**。管理登入僅限制修改。不要放入需按使用者隔離的文件。
- 沒有帳號註冊、登入限速、正式 RBAC、持久 session 或多人衝突偵測。多人同時編輯採後儲存者覆蓋。
- 文件更新用同目錄暫存檔與原子 replace；服務鎖與索引快照支援單一 App process。不要讓多個 App process 同時管理同一 documents/。
- 檔名驗證與連結拒絕不防禦已能改動本機檔案系統的惡意使用者，也不宣稱消除所有 OS 層級 race。
- Markdown 顯示啟用 Gradio HTML sanitization，prompt 將文件視為不可信資料，但無法保證完全防止 prompt injection 或模型幻覺。
- config 與 documents 目錄被列入 Gradio blocked_paths，沒有直接提供文件下載端點。
- 請勿啟用 SDK / HTTP debug logging 或自行列印 callback payload，以免第三方日誌記錄 Key。

## Tests / validation

```bash
python -m compileall -q app.py models retrieval services ui tests
python -m unittest discover -v
python -m pip check
```

測試在臨時資料夾運行，不修改示範文件；Gemini 使用 mock，不需要也不要求真實 API Key。測試覆蓋 CRUD、自動 rebuild、中文 / 英文 BM25、標題切段、來源 metadata、帳密驗證、未登入存取拒絕、config 缺失及錯誤、路徑攻擊、文件 I/O 錯誤、無 Key、Gemini 狀態碼及 Key 脫敏、UI 組裝。

重新計算檢索指標（不需要 API Key，會更新 `EVALUATION.md`）：

```powershell
.\.venv\Scripts\python.exe -X utf8 -m tests.eval_retrieval
```

用真的 Gemma 測試的結果見 [EVALUATION.md](EVALUATION.md)，開發過程的驗證紀錄見 [VALIDATION.md](VALIDATION.md)。

`python -m tests.serve_fixture` 可啟動 7861 埠的拋棄式 UI 測試環境（帳號 `ui-tester`、密碼 `local-demo-only`）。該環境的模型回應明確標示離線 UI 測試，不會呼叫 Google；請勿將它當作真正 RAG 品質測試。按 Ctrl+C 結束會清理臨時資料。正常使用請執行 `python app.py`。

## Troubleshooting

| 問題 | 處理方式 |
| --- | --- |
| python 找不到 | 安裝 Python 3.11+ 並勾選 Add Python to PATH，重開 terminal；Windows 也可先試 `py -3 --version`，macOS/Linux 用 `python3`。 |
| pip 找不到 | 使用 `python -m pip install -r requirements.txt`；若沒有 pip，執行 `python -m ensurepip --upgrade`。 |
| PowerShell 不允許 activate | 用上方 Process 範圍 RemoteSigned，或直接執行 `.\.venv\Scripts\python.exe`，不必 activate。 |
| ModuleNotFoundError | 確認啟用的是此專案 .venv，再用同一個 Python 執行 `python -m pip install -r requirements.txt`。 |
| config.txt 不存在 | 可直接用預設帳密 `admin` / `admin`，或執行 `python setup_admin.py` 設定；確認檔名不是 config.txt.txt。 |
| 舊版明文密碼 | 執行 `python setup_admin.py --migrate`，再重啟；或執行 setup_admin.py 重設為新密碼。 |
| config 格式錯誤 | 使用 KEY=value、移除重複 / 未知欄位；密碼雜湊請由 setup_admin.py 產生；TOP_K 4–8，PORT 1024–65535。 |
| Port 7860 被占用 | 在 config 設 `PORT=7861` 後重啟，或 PowerShell 設 `$env:PORT="7861"` 再啟動；開 terminal 印出的 URL。 |
| Gemini API Key invalid | 從 AI Studio 檢查 Key、專案與 API 限制，移除貼上時的空白，確認模型存取權限，替換 UI 的 Key；不要放 config。 |
| Gemini quota exceeded | 等待配額恢復，減少頻率，檢查 AI Studio / Google 專案配額和帳單；快速內容仍可使用。 |
| 模型不存在 | 使用 AI Studio 列出的、Key 可存取的模型 ID；可在 UI 或 GEMINI_MODEL 改名。 |
| 連線錯誤 | 檢查網路、Proxy / 防火牆與 Google 服務狀態，稍後重試；錯誤不顯示原始 provider exception。 |
| 寫入 / 刪除失敗 | 檢查 documents/ 權限、磁碟空間、檔案是否被其他程式占用；不要把 documents/ 改成連結目錄。 |

## Future Work

- Vector Search：新增實作 BaseRetriever 的 VectorRetriever，保留相同 Chunk / Source 模型。
- Hybrid Search：新增 HybridRetriever，build_index 同時交給 BM25 與 Vector；retrieve 各取候選，以 chunk id 去重，再用 RRF `sum(1 / (k + rank))` 融合排序，回傳 Top K Chunk。
- 在 app 的組裝處替換 Retriever 即可，Document CRUD、Chat UI、GeminiService、Citation UI 不需重寫。
- RBAC / Users：密碼雜湊已實作；未來替換 AuthService，將 session 中的 bool 演進為使用者識別與權限判斷，並在文件搜尋及 CRUD 加授權。
- 更多管理頁面與 Multi-page UI：留待未來；MVP 目前用原生 Sidebar 在同一頁切換內容，不使用 routing。

目前未實作 Vector、Embedding、RRF、Database、Agent、LangChain、LlamaIndex、Docker、OAuth 或正式 RBAC。

## 授權

程式採用 [MIT License](LICENSE)。

分頁圖示 `ui/favicon.svg` 改自 [Font Awesome Free](https://fontawesome.com) 的 book-open（改過顏色），採用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，不在 MIT 範圍內。
