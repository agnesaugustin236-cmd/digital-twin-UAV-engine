"""
Password hashing, session tokens, CSRF tokens and API keys.

Standard library only:
    * Passwords: scrypt (n=2**14, r=8, p=1, 64-byte key) with a random
      16-byte salt per password; constant-time comparison.
    * Session tokens / API keys: 256-bit values from `secrets`; only
      their SHA-256 digest is stored.
    * CSRF token: HMAC-SHA256(server secret, session token digest), so
      it is bound to the session and never stored.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import string
from typing import Tuple

SCRYPT_N = 2 ** 14
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 64

MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 256


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.b64decode(text.encode("ascii"))


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=salt,
        n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, dklen=SCRYPT_DKLEN,
    )
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = _unb64(digest)
        actual = hashlib.scrypt(
            password.encode("utf-8"), salt=_unb64(salt),
            n=int(n), r=int(r), p=int(p), dklen=len(expected),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


# Used when a username does not exist, so the response time does not
# reveal which usernames are registered.
_DUMMY_HASH = hash_password(secrets.token_urlsafe(24))


def burn_password_check(password: str) -> None:
    verify_password(password, _DUMMY_HASH)


def password_problems(password: str, username: str = "", min_length: int = MIN_PASSWORD_LENGTH):
    problems = []
    if not isinstance(password, str):
        return ["Password is required."]
    if len(password) < min_length:
        problems.append(f"Password must be at least {min_length} characters.")
    if len(password) > MAX_PASSWORD_LENGTH:
        problems.append(f"Password must be at most {MAX_PASSWORD_LENGTH} characters.")
    classes = sum([
        any(c.islower() for c in password),
        any(c.isupper() for c in password),
        any(c.isdigit() for c in password),
        any(not c.isalnum() for c in password),
    ])
    if classes < 3:
        problems.append(
            "Password must mix at least three of: lower case, upper case, digits, symbols."
        )
    if username and username.lower() in password.lower():
        problems.append("Password must not contain the username.")
    return problems


def generate_temporary_password() -> str:
    """One-time password shown once to the administrator who created it."""
    alphabet = string.ascii_letters + string.digits
    while True:
        core = "".join(secrets.choice(alphabet) for _ in range(14))
        candidate = f"{core[:7]}-{core[7:]}!"
        if not password_problems(candidate):
            return candidate


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def csrf_token(secret: bytes, session_token_digest: str) -> str:
    return hmac.new(secret, session_token_digest.encode("ascii"), hashlib.sha256).hexdigest()


def csrf_matches(secret: bytes, session_token_digest: str, presented: str) -> bool:
    if not presented:
        return False
    return hmac.compare_digest(csrf_token(secret, session_token_digest), presented)


def new_api_key() -> Tuple[str, str]:
    """Returns (full key shown once, display prefix)."""
    prefix = secrets.token_hex(4)
    return f"mua_{prefix}_{secrets.token_urlsafe(32)}", f"mua_{prefix}"
