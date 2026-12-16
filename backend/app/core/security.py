"""Password hashing (scrypt) and opaque session token utilities."""

from __future__ import annotations

import hashlib
import hmac
import secrets

# scrypt parameters: N=2^14, r=8, p=1 (~16 MiB per derivation).
# Chosen intentionally to prevent OOM on 512 MiB starter containers under concurrent logins,
# paired with sliding-window rate limiting and account lockout in AuthRateLimiter.
SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32
MIN_PASSWORD_LEN = 8
MAX_PASSWORD_LEN = 128


def hash_password(password: str) -> str:
    """Hash a password using scrypt with a random 16-byte salt."""
    if len(password) < MIN_PASSWORD_LEN:
        raise ValueError("Password must be at least 8 characters long.")
    if len(password) > MAX_PASSWORD_LEN:
        raise ValueError("Password must not exceed 128 characters.")
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
    )
    return f"scrypt${salt.hex()}${derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored scrypt hash in constant time."""
    if not password or len(password) > MAX_PASSWORD_LEN:
        return False
    if not stored_hash or not stored_hash.startswith("scrypt$"):
        return False
    parts = stored_hash.split("$")
    if len(parts) != 3:
        return False
    _, salt_hex, expected_hex = parts
    try:
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(expected_hex)
    except ValueError:
        return False
    if len(salt) != 16 or len(expected) != SCRYPT_DKLEN:
        return False
    candidate = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
    )
    return hmac.compare_digest(candidate, expected)


def generate_session_token() -> str:
    """Generate a high-entropy opaque bearer token."""
    return f"or_tok_{secrets.token_urlsafe(32)}"


def hash_token(token: str) -> str:
    """Return SHA-256 hex digest of a bearer token for safe database storage."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
