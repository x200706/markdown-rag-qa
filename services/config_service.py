from dataclasses import dataclass, field
from pathlib import Path
import os
import tempfile
from services.errors import AppError
from services.password_service import hash_password, validate_password_hash
from settings import DEFAULT_MODEL, DEFAULT_TOP_K, TOP_K_MAX, TOP_K_MIN


# 還沒設定過管理員時的預設帳密（Demo 用）；執行 setup_admin.py 設定後就不再有效
DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "admin"


@dataclass(frozen=True)
class Config:
    admin_username: str
    admin_password_hash: str = field(repr=False)
    model: str = DEFAULT_MODEL
    top_k: int = DEFAULT_TOP_K
    port: int = 7860


class ConfigService:
    def __init__(self, path: Path):
        self.path = path

    def needs_initial_setup(self) -> bool:
        if not self.path.exists():
            return True
        # Malformed or legacy configurations must never enable takeover/reset.
        values = self._read_values(allow_legacy=True)
        if values.get("ADMIN_PASSWORD_HASH") or "ADMIN_PASSWORD" in values:
            return False
        probe = dict(values, ADMIN_USERNAME=values.get("ADMIN_USERNAME", "setup"),
                     ADMIN_PASSWORD_HASH="")
        try:
            top_k, port = int(probe.get("TOP_K", DEFAULT_TOP_K)), int(probe.get("PORT", "7860"))
            if not TOP_K_MIN <= top_k <= TOP_K_MAX or not 1024 <= port <= 65535:
                raise ValueError
        except ValueError:
            raise AppError("管理員設定無法初始化，請檢查 config.txt。") from None
        return True

    def load_or_default(self) -> Config:
        """沒設定過管理員就用預設帳密，其他設定照 config.txt；設定檔壞掉時照樣報錯，不會退回預設帳密。"""
        if not self.needs_initial_setup():
            return self.load()
        values = self._read_values() if self.path.exists() else {}
        values["ADMIN_USERNAME"] = DEFAULT_ADMIN_USERNAME
        values["ADMIN_PASSWORD_HASH"] = hash_password(DEFAULT_ADMIN_PASSWORD)
        return self._config(values)

    def _read_values(self, allow_legacy: bool = False) -> dict[str, str]:
        try:
            raw = self.path.read_text(encoding="utf-8-sig")
        except FileNotFoundError:
            raise AppError("config.txt 不存在；請執行 python setup_admin.py 設定管理員後重新啟動。") from None
        except (OSError, UnicodeError):
            raise AppError("無法讀取 config.txt，請檢查權限及 UTF-8 編碼。") from None
        values = {}
        allowed = {"ADMIN_USERNAME", "ADMIN_PASSWORD_HASH", "GEMINI_MODEL", "TOP_K", "PORT"}
        if allow_legacy:
            allowed.add("ADMIN_PASSWORD")
        for line in raw.splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            key, sep, value = line.partition("=")
            key, value = key.strip(), value.strip()
            if key == "ADMIN_PASSWORD" and not allow_legacy:
                raise AppError("偵測到舊版明文密碼，登入已停用；請執行 python setup_admin.py --migrate 後重新啟動。")
            if not sep or key not in allowed or key in values or (not value and key != "ADMIN_PASSWORD_HASH"):
                raise AppError("config.txt 格式錯誤：請使用不重複的 KEY=value 設定，且值不可空白。")
            values[key] = value
        if "ADMIN_PASSWORD" in values and "ADMIN_PASSWORD_HASH" in values:
            raise AppError("設定同時包含明文密碼與雜湊，請移除衝突欄位後重新設定。")
        return values

    @staticmethod
    def _config(values: dict[str, str]) -> Config:
        if not values.get("ADMIN_USERNAME") or not values.get("ADMIN_PASSWORD_HASH"):
            raise AppError("尚未設定管理員，請執行 python setup_admin.py 產生密碼雜湊。")
        validate_password_hash(values["ADMIN_PASSWORD_HASH"])
        try:
            top_k, port = int(values.get("TOP_K", DEFAULT_TOP_K)), int(values.get("PORT", "7860"))
            if not TOP_K_MIN <= top_k <= TOP_K_MAX or not 1024 <= port <= 65535:
                raise ValueError
        except ValueError:
            raise AppError(f"TOP_K 必須介於 {TOP_K_MIN}–{TOP_K_MAX}；PORT 必須介於 1024–65535。") from None
        return Config(values["ADMIN_USERNAME"], values["ADMIN_PASSWORD_HASH"], values.get("GEMINI_MODEL", DEFAULT_MODEL), top_k, port)

    def load(self) -> Config:
        return self._config(self._read_values())

    def _write_values(self, values: dict[str, str]) -> None:
        self._config(values)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent, suffix=".tmp", delete=False) as stream:
                temporary = Path(stream.name)
                os.chmod(temporary, 0o600)
                stream.write("\n".join(f"{key}={value}" for key, value in values.items()) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        except OSError:
            raise AppError("管理員設定寫入失敗；請檢查檔案權限與磁碟空間。") from None
        finally:
            if temporary:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass

    def configure_admin(self, username: str, password: str) -> None:
        username = username.strip()
        if not username or any(c in username for c in "\n\r="):
            raise AppError("管理員帳號不可空白，且不可包含換行或 =。")
        if len(password) < 12:
            raise AppError("新密碼至少需要 12 個字元，建議使用不重複的長密碼。")
        values = self._read_values(allow_legacy=True) if self.path.exists() else {}
        values.pop("ADMIN_PASSWORD", None)
        values["ADMIN_USERNAME"] = username
        values["ADMIN_PASSWORD_HASH"] = hash_password(password)
        self._write_values(values)

    def migrate_legacy_password(self) -> bool:
        values = self._read_values(allow_legacy=True)
        if "ADMIN_PASSWORD" not in values:
            self._config(values)
            return False
        password = values.pop("ADMIN_PASSWORD")
        values["ADMIN_PASSWORD_HASH"] = hash_password(password)
        self._write_values(values)
        return True
