"""Local administrator bootstrap/reset. Passwords are never CLI arguments."""
import argparse
import getpass
import warnings

from services.config_service import ConfigService
from services.errors import AppError
from settings import CONFIG_PATH


def main() -> int:
    parser = argparse.ArgumentParser(description="設定管理員加鹽密碼雜湊；完成後請重新啟動 App。")
    parser.add_argument("--migrate", action="store_true", help="將既有 ADMIN_PASSWORD 原地轉換成雜湊，不變更帳密")
    args = parser.parse_args()
    service = ConfigService(CONFIG_PATH)
    try:
        if args.migrate:
            changed = service.migrate_legacy_password()
            print("已遷移為密碼雜湊，帳密維持原值；請重新啟動 App。" if changed else "已使用密碼雜湊，無需遷移。")
        else:
            print("設定管理員（已有帳號時會更新帳密）。密碼不會顯示或保存為明文。")
            username = input("管理員帳號：")
            # Refuse getpass's echoing fallback for redirected/unsupported terminals.
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                password = getpass.getpass("新密碼（至少 12 字元）：")
                confirmation = getpass.getpass("再次輸入密碼：")
            if password != confirmation:
                raise AppError("兩次密碼不一致，設定未變更。")
            service.configure_admin(username, password)
            print("管理員設定已儲存，請重新啟動 App。")
        return 0
    except getpass.GetPassWarning:
        print("目前 terminal 無法隱藏密碼輸入，請使用本機互動式 PowerShell 或 terminal。")
    except AppError as error:
        print(str(error))
    except (EOFError, KeyboardInterrupt):
        print("已取消設定。")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
