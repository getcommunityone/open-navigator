"""
Authentication utilities - JWT tokens, password hashing, OAuth helpers
"""
import os
import secrets
from datetime import UTC, datetime, timedelta
from typing import Optional, Dict, Any
from dotenv import load_dotenv

import jwt
from jwt import InvalidTokenError
from passlib.context import CryptContext
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from api.database import get_db, set_rls_user_id
from api.models import User

# Load environment variables
load_dotenv()

# Security configuration
_jwt_secret = os.getenv("JWT_SECRET_KEY")
if not _jwt_secret:
    if os.getenv("HF_SPACES") == "1":
        raise RuntimeError(
            "JWT_SECRET_KEY must be set in HuggingFace Space secrets; "
            "an ephemeral key invalidates all tokens on every restart."
        )
    print(
        "WARNING: JWT_SECRET_KEY not set; using an ephemeral key. "
        "Tokens will not survive a restart. Set JWT_SECRET_KEY for stable sessions."
    )
    _jwt_secret = secrets.token_urlsafe(32)
SECRET_KEY = _jwt_secret
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# HTTP Bearer token scheme
security = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Hash a password using bcrypt"""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash"""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """
    Create a JWT access token
    
    Args:
        data: Payload to encode (usually {"sub": user_id})
        expires_delta: Optional custom expiration time
    
    Returns:
        JWT token string
    """
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> Dict[str, Any]:
    """
    Decode and validate a JWT token
    
    Args:
        token: JWT token string
    
    Returns:
        Decoded payload
    
    Raises:
        HTTPException: If token is invalid or expired
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> Optional[User]:
    """
    Get current authenticated user from JWT token
    
    Usage:
        @app.get("/protected")
        def protected_route(user: User = Depends(get_current_user)):
            return {"message": f"Hello {user.email}"}
    
    Returns:
        User object if authenticated, None if optional auth
    """
    if not credentials:
        return None
    
    token = credentials.credentials
    payload = decode_access_token(token)
    
    raw_sub = payload.get("sub")
    if raw_sub is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials"
        )
    try:
        user_id = int(raw_sub)
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials"
        ) from exc

    # Set transaction-local app.user_id before reading `user`, so RLS fails closed cleanly (#4172).
    set_rls_user_id(db, user_id)

    user = db.query(User).filter(User.user_id == user_id).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )
    
    # Sign-in (api/routes/auth.py get_or_create_user) stamps last_login. Here, on every authenticated request, it is
    # refreshed at most once a day, so a signed-in visitor doesn't cost an UPDATE and a commit per request (#3539).
    now = datetime.now(UTC).replace(tzinfo=None)
    if should_refresh_last_login(user.last_login, now):
        user.last_login = now
        db.commit()

    return user


# How stale last_login may get before an authenticated request refreshes it (#3539).
LAST_LOGIN_REFRESH_INTERVAL = timedelta(hours=24)


def should_refresh_last_login(last_login: datetime | None, now: datetime) -> bool:
    """True when last_login is unset or older than LAST_LOGIN_REFRESH_INTERVAL.

    Both values are naive UTC, matching the naive SQLAlchemy ``DateTime`` column; an aware value is compared in UTC.
    """
    if last_login is None:
        return True
    if last_login.tzinfo is not None:
        last_login = last_login.astimezone(UTC).replace(tzinfo=None)
    if now.tzinfo is not None:
        now = now.astimezone(UTC).replace(tzinfo=None)
    return now - last_login >= LAST_LOGIN_REFRESH_INTERVAL


def require_auth(user: User = Depends(get_current_user)) -> User:
    """
    Require authentication (raises 401 if not authenticated)
    
    Usage:
        @app.get("/protected")
        def protected_route(user: User = Depends(require_auth)):
            return {"message": f"Hello {user.email}"}
    """
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def admin_emails() -> set[str]:
    """Emails granted admin, from the ADMIN_EMAILS env var (comma-separated).

    Read at call time (not import) so it can be changed without touching code.
    Comparison is case-insensitive and whitespace-trimmed.
    """
    raw = os.getenv("ADMIN_EMAILS", "")
    return {email.strip().lower() for email in raw.split(",") if email.strip()}


def is_admin_email(email: Optional[str]) -> bool:
    """True if `email` is in the ADMIN_EMAILS allowlist. Used to (de)provision
    `User.is_admin` on every OAuth login so admin status tracks the env."""
    return bool(email) and email.strip().lower() in admin_emails()


def require_admin(user: User = Depends(require_auth)) -> User:
    """
    Require an authenticated admin (401 if anonymous, 403 if non-admin).

    ``ADMIN_EMAILS`` is authoritative at request time: the persisted
    ``is_admin`` flag alone is not trusted, so dropping an email from the env
    (and restarting) revokes access immediately — without waiting for the
    user's 7-day JWT to expire or for them to log in again.

    Gate for the control-plane endpoints (pipeline launch/stop, prod deploys):
        @router.post("/launch", dependencies=[Depends(require_admin)])
    """
    if not (getattr(user, "is_admin", False) and is_admin_email(user.email)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return user


def generate_state_token() -> str:
    """Generate a secure random state token for OAuth CSRF protection"""
    return secrets.token_urlsafe(32)
