# 管理員密碼與儲存安全

## 現在的流程

1. 首次使用可在文件管理頁建立管理員，或在本機 terminal 執行 `python setup_admin.py`，以 getpass 隱藏輸入與確認密碼。
2. 由 `secrets.token_bytes(16)` 產生每次設定都不同的 salt。
3. Python 標準庫 `hashlib.scrypt` 使用 N=131072、r=8、p=1，產生 32-byte 密碼雜湊。計算約需 128 MiB 記憶體，本機实測約 0.5 秒。
4. config.txt 只存 `ADMIN_PASSWORD_HASH=scrypt$131072$8$1$<salt_hex>$<hash_hex>`；密碼不記錄至檔案或 log。
5. 登入時取出 salt 與參數，以輸入密碼再算雜湊，使用 constant-time comparison 比較 digest。輸入儲存的雜湊字串本身不能當作密碼登入。

這是單向的**密碼雜湊**，不是可還原的加密密文。程式碼裡沒有解密金鑰，也不存在「解密原密碼」功能。演算法及 salt 可公開，安全性依賴密碼強度與猜測成本；不是靠隱藏 source code。

OWASP 優先推薦 Argon2id；此 local-first 專案為保持 dependency 精簡，使用標準庫 scrypt，選用其列出的 N=2^17、r=8、p=1 參數。未使用 SHA-256 / MD5 直接雜湊密碼。參考：[OWASP Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)、[Python hashlib](https://docs.python.org/3.11/library/hashlib.html)。

## 為什麼一般系統在 DB 存雜湊？

DB 主要解決帳號查詢、唯一性、更新交易、權限與維運問題；DB 本身不會讓密碼自動安全。無論存 DB 或設定檔，都應避免保存原密碼。一般每個帳號保存使用者識別、演算法與成本參數、獨立 salt、password hash，讓未來能辨識舊格式並升級。

DB dump、備份或僅有讀取權限的 SQL injection，不一定代表整個 App 都被控制。若存明文，洩漏後立即取得所有密碼；若存適當的加鹽密碼雜湊，攻擊者需逐個離線猜測，salt 避免相同密碼產生相同記錄並降低預先計算表的作用，scrypt 的時間與記憶體成本則降低猜測速度。弱密碼仍可能被猜出。

一般需要的只是「驗證使用者知道密碼」，沒有理由讓系統能還原密碼。因此忘記密碼應走重設流程。可逆加密需管理解密金鑰；若資料與金鑰一起洩漏，原密碼可被解開。密碼雜湊則沒有這把金鑰。

## 同一個地方被攻破，是否仍有意義？

| 攻擊者取得的能力 | 加鹽密碼雜湊的作用與界線 |
| --- | --- |
| 只有 source code | 不會直接得到使用者密碼；演算法不需要保密 |
| 讀到 config / DB / 備份 | 得到 salt 與 hash，仍需猜密碼，無法直接解密 |
| 取得設定檔寫入權限 | 可換成自己密碼的 hash，接管此 App 的登入；檔案權限仍必要 |
| 控制 App process / 可改 source | 可繞過驗證或攔截下一次輸入的密碼；雜湊無法恢復已失守的信任邊界 |

所以「讀走檔案」與「持續控制執行環境」的風險不同。雜湊是降低資料洩漏影響的措施，不是完整入侵防護。即使能繞過此 App 登入，也不代表能立即還原歷史使用者密碼，但後續登入可能被攔截。

Pepper 是可選的額外秘密，和公開 salt 不同；若使用，應放在 DB 以外的秘密管理服務或 HSM。把 pepper hard-code 在同一 repository，不能宣稱達到真正的秘密分離。本 MVP 不加 pepper，也不引入 DB。

## 遷移、檔案與剩餘限制

- UI 只允許首次建立管理員；伺服器端每次重新檢查設定，存在雜湊或舊明文密碼時拒絕初始化。這是單管理員初始化，不是開放註冊；重設保留給本機 terminal。僅綁 localhost，首次啟動應由部署者立即完成設定。同一 process 的初始化以鎖序列化；不支援多 process 同時初始化。

- `python setup_admin.py --migrate` 原地移除舊明文欄位、保留帳密及其他設定，無明文備份；設定異常或寫入失敗不覆蓋原檔。
- 新設定 / 重設需要至少 12 字元；遷移既有短密碼會保留它，建議之後換成新的長密碼。密碼不裁切空白，最大 UTF-8 1024 bytes。
- 設定使用同目錄暫存檔及原子 replace。Unix 權限設為 0600；Windows chmod 不等同 NTFS ACL，應由 OS 帳號與資料夾 ACL 控制存取。
- 原地更新不等於安全抹除舊磁碟內容、Git history 或既有備份；已曝露的舊密碼必須更換。
- App 拒絕舊明文 config；已執行的 process 仍持有啟動時的設定，遷移 / 重設後請停止並重新啟動，清除原 session。
- 還沒有登入限速、帳號鎖定、MFA、使用者 DB 或正式 RBAC；scrypt 也有資源成本，公開服務前需要限速與完整認證設計。
- 目前只綁定 localhost。密碼雜湊不能保護傳輸中的明文密碼；公開網路服務需要 HTTPS。
