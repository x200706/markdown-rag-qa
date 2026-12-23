import hmac
from services.config_service import Config, ConfigService
from services.errors import AppError
from services.password_service import verify_password


class AuthService:
    def __init__(self, config: Config | None, config_error: str = "", config_service: ConfigService | None = None):
        self.config, self.config_error = config, config_error
        self.config_service = config_service

    def needs_initial_setup(self) -> bool:
        if self.config is not None or self.config_service is None:
            return False
        try:
            return self.config_service.needs_initial_setup()
        except AppError:
            return False

    def initialize_admin(self, username: str, password: str, confirmation: str) -> None:
        if self.config is not None:
            raise AppError("管理員已設定，請使用登入。")
        if self.config_service is None:
            raise AppError("管理員初始化不可用。")
        self.config = self.config_service.initialize_admin(username, password, confirmation)
        self.config_error = ""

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
