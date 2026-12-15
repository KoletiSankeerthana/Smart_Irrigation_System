from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from typing import Optional, Dict, Any, Tuple
import bcrypt
import jwt

from app.config import settings


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    if not plain_password or not hashed_password:
        return False
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Generate a signed JWT access token for a farmer."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({
        "exp": expire,
        "iat": now,
        "sub": str(data.get("sub", "")),
    })
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and validate a JWT access token."""
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        return payload
    except (jwt.PyJWTError, Exception):
        return None


def generate_device_key() -> Tuple[str, str, str]:
    """Generate a high-entropy IoT device API key.
    Returns (raw_key_shown_once, sha256_hash, safe_prefix).
    """
    raw = f"kjdev_{secrets.token_urlsafe(24)}"
    key_hash = hash_device_key(raw)
    prefix = raw[:12]
    return raw, key_hash, prefix


def hash_device_key(raw_key: str) -> str:
    """Hash an IoT device API key deterministically with SHA-256."""
    cleaned = (raw_key or "").strip().encode("utf-8")
    return hashlib.sha256(cleaned).hexdigest()


def verify_device_key(raw_key: Optional[str], stored_hash: Optional[str]) -> bool:
    """Constant-time verification of a device API key against its stored hash."""
    if not raw_key or not stored_hash:
        return False
    candidate = hash_device_key(raw_key)
    return hmac.compare_digest(candidate, stored_hash)
