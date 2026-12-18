"""口令与令牌。

只依赖标准库：口令用 PBKDF2-HMAC-SHA256，令牌是 32 字节随机串，库里只存 SHA-256。
不引入 bcrypt/argon2 是为了让容器镜像与本地环境少一个需要编译的依赖；
若将来需要更强的口令韧性，替换本模块两个函数即可，表结构不变。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets

_ALGORITHM = "pbkdf2_sha256"
_ITERATIONS = 210_000
_SALT_BYTES = 16
MIN_PASSWORD_LENGTH = 12


def hash_password(password: str, *, allow_weak: bool = False) -> str:
    if not allow_weak and len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"口令至少 {MIN_PASSWORD_LENGTH} 位")
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = _digest(password, salt, _ITERATIONS)
    return "$".join(
        [
            _ALGORITHM,
            str(_ITERATIONS),
            base64.b64encode(salt).decode("ascii"),
            base64.b64encode(digest).decode("ascii"),
        ]
    )


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations, salt_b64, digest_b64 = encoded.split("$")
        if algorithm != _ALGORITHM:
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
        actual = _digest(password, salt, int(iterations))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def _digest(password: str, salt: bytes, iterations: int) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)


def issue_token() -> tuple[str, str]:
    """返回 ``(明文令牌, 令牌哈希)``；明文只出现在响应里，库中只有哈希。"""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


__all__ = [
    "MIN_PASSWORD_LENGTH",
    "hash_password",
    "hash_token",
    "issue_token",
    "verify_password",
]
