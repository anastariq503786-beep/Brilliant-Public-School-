import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any, Dict, Iterable, Optional

from backend.config import ROLES, SESSION_COOKIE_NAME, SESSION_TTL_SECONDS, get_secret_key

PBKDF2_ITERATIONS = 200_000


def hash_password(password: str) -> str:
    """Hash a plaintext password using salted PBKDF2-HMAC-SHA256."""
    if not password or len(password) < 4:
        raise ValueError("Password must be at least 4 characters long.")
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash."""
    if not password or not stored_hash:
        return False
    try:
        scheme, iter_str, salt, digest_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        dk = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            iterations,
        )
        return hmac.compare_digest(dk.hex(), digest_hex)
    except Exception:
        return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode((data + padding).encode("ascii"))


def create_session_token(user: Dict[str, Any]) -> str:
    """Create a signed HMAC-SHA256 session token for an authenticated user."""
    payload = {
        "uid": user["id"],
        "username": user["username"],
        "role": user["role"],
        "full_name": user["full_name"],
        "exp": int(time.time()) + SESSION_TTL_SECONDS,
    }
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    secret = get_secret_key().encode("utf-8")
    sig = hmac.new(secret, payload_b64.encode("ascii"), hashlib.sha256).digest()
    return f"{payload_b64}.{_b64url_encode(sig)}"


def verify_session_token(token: str) -> Optional[Dict[str, Any]]:
    """Validate and decode a signed session token; returns None if invalid or expired."""
    if not token or "." not in token:
        return None
    try:
        payload_b64, sig_b64 = token.split(".", 1)
        secret = get_secret_key().encode("utf-8")
        expected_sig = hmac.new(secret, payload_b64.encode("ascii"), hashlib.sha256).digest()
        actual_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        if payload.get("role") not in ROLES:
            return None
        return payload
    except Exception:
        return None


def parse_cookies(cookie_header: Optional[str]) -> Dict[str, str]:
    """Parse HTTP Cookie header into key-value dictionary."""
    cookies: Dict[str, str] = {}
    if not cookie_header:
        return cookies
    for part in cookie_header.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            cookies[k.strip()] = v.strip()
    return cookies


def build_session_cookie(token: str, max_age: int = SESSION_TTL_SECONDS) -> str:
    """Build Set-Cookie header value for session token."""
    return (
        f"{SESSION_COOKIE_NAME}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={max_age}"
    )


def build_clear_cookie() -> str:
    """Build Set-Cookie header value that clears the session cookie."""
    return f"{SESSION_COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0"


class AuthError(Exception):
    """Raised on authentication or authorization failure."""

    def __init__(self, message: str, status_code: int = 401):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def assert_roles(user: Optional[Dict[str, Any]], allowed_roles: Iterable[str]) -> Dict[str, Any]:
    """Ensure a valid user is present and holds one of the allowed roles."""
    if not user:
        raise AuthError("Authentication required. Please sign in.", 401)
    if user.get("role") not in allowed_roles:
        raise AuthError("You do not have permission to access this resource.", 403)
    return user
