"""Password hashing, not reversible encryption; no application secret key."""
import hashlib
import hmac
import re
import secrets

from services.errors import AppError

N, R, P = 131072, 8, 1
MAXMEM = 256 * 1024 * 1024
MAX_PASSWORD_BYTES = 1024
HASH_PATTERN = re.compile(r"scrypt\$131072\$8\$1\$([0-9a-f]{32})\$([0-9a-f]{64})")


def validate_password_hash(encoded: str) -> None:
    # Only approved parameters are accepted, so a corrupted config cannot demand
    # arbitrarily expensive work or silently downgrade the work factor.
    if not isinstance(encoded, str) or not HASH_PATTERN.fullmatch(encoded):
        raise AppError("ADMIN_PASSWORD_HASH 格式錯誤；請執行 python setup_admin.py 重新設定。")


def _derive(password: bytes, salt: bytes) -> bytes:
    try:
        return hashlib.scrypt(password, salt=salt, n=N, r=R, p=P, maxmem=MAXMEM, dklen=32)
    except (ValueError, MemoryError, AttributeError):
        raise AppError("無法計算密碼雜湊；請確認 Python 支援 scrypt 且有足夠記憶體。") from None


def hash_password(password: str) -> str:
    raw = password.encode("utf-8")
    if not 1 <= len(raw) <= MAX_PASSWORD_BYTES:
        raise AppError("密碼不可空白，UTF-8 長度不可超過 1024 bytes。")
    salt = secrets.token_bytes(16)
    digest = _derive(raw, salt)
    return f"scrypt${N}${R}${P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    validate_password_hash(encoded)
    raw = password.encode("utf-8")
    if not 1 <= len(raw) <= MAX_PASSWORD_BYTES:
        return False
    match = HASH_PATTERN.fullmatch(encoded)
    salt, expected = bytes.fromhex(match[1]), bytes.fromhex(match[2])
    return hmac.compare_digest(_derive(raw, salt), expected)
