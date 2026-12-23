import hmac
from services.config_service import Config, DEFAULT_ADMIN_PASSWORD, DEFAULT_ADMIN_USERNAME
from services.errors import AppError
from services.password_service import verify_password


class AuthService:
    def __init__(self, config: Config | None, config_error: str = ""):
        self.config, self.config_error = config, config_error

    def uses_default_credentials(self) -> bool:
        """登入頁只有在帳密還是預設值時才顯示提示。"""
        return (self.config is not None and self.config.admin_username == DEFAULT_ADMIN_USERNAME
                and verify_password(DEFAULT_ADMIN_PASSWORD, self.config.admin_password_hash))

    def authenticate(self, username: str, password: str) -> bool:
        if self.config is None:
            raise AppError(self.config_error or "管理員設定尚未完成。")
        user_ok = hmac.compare_digest(username.encode(), self.config.admin_username.encode())
        password_ok = verify_password(password, self.config.admin_password_hash)
        return user_ok & password_ok

    @staticmethod
    def require_admin(authenticated: bool) -> None:
        if authenticated is not True:
            raise AppError("請先登入管理員。")
