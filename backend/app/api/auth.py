"""Authentication and session lifecycle endpoints."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import generate_session_token, hash_password, hash_token, verify_password
from app.db.models import AuthSession, User
from app.security.audit import record_audit_event
from app.security.rbac import Principal, get_current_principal, get_db

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    display_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: str
    email: str
    display_name: str
    is_local_default: bool


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserResponse


class MeResponse(BaseModel):
    user: UserResponse
    auth_method: str
    auth_mode: str


def _client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register_user(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> UserResponse:
    """Register a new user with scrypt-hashed password and audit event."""
    limiter = request.app.state.rate_limiter
    client_key = _client_key(request)
    retry_after = limiter.check_register(client_key)
    if retry_after is not None:
        record_audit_event(
            db,
            action="auth.rate_limited",
            target_type="endpoint",
            target_id="auth.register",
            outcome="denied",
            detail=f"Registration rate limit exceeded for {client_key}.",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many registration attempts. Please try again later.",
            headers={"Retry-After": str(retry_after)},
        )

    normalized_email = payload.email.strip().lower()
    existing = db.execute(select(User).where(User.email == normalized_email)).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email is already registered."
        )

    user = User(
        email=normalized_email,
        display_name=payload.display_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
        is_local_default=False,
    )
    db.add(user)
    db.flush()
    record_audit_event(
        db,
        action="auth.register",
        target_type="user",
        target_id=user.id,
        outcome="success",
        actor_user_id=user.id,
        detail=f"Registered user {normalized_email}",
    )
    db.commit()
    return UserResponse(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        is_local_default=user.is_local_default,
    )


@router.post("/login", response_model=LoginResponse)
def login_user(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> LoginResponse:
    """Authenticate credentials and issue an opaque bearer session token."""
    normalized_email = payload.email.strip().lower()
    limiter = request.app.state.rate_limiter
    client_key = _client_key(request)
    retry_after = limiter.check_login(client_key, normalized_email)
    if retry_after is not None:
        record_audit_event(
            db,
            action="auth.rate_limited",
            target_type="user",
            target_id=normalized_email,
            outcome="denied",
            detail=f"Login throttled or locked for {client_key}.",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts. Please try again later.",
            headers={"Retry-After": str(retry_after)},
        )

    user = db.execute(select(User).where(User.email == normalized_email)).scalar_one_or_none()
    if (
        user is None
        or not user.is_active
        or not user.password_hash
        or not verify_password(payload.password, user.password_hash)
    ):
        locked = limiter.record_login_failure(normalized_email)
        record_audit_event(
            db,
            action="auth.account_locked" if locked else "auth.login_failed",
            target_type="user",
            target_id=normalized_email,
            outcome="denied",
            actor_user_id=user.id if user else None,
            detail="Invalid credentials." + (" Lockout triggered." if locked else ""),
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password."
        )

    limiter.record_login_success(normalized_email)

    raw_token = generate_session_token()
    expires_at = datetime.now(UTC) + timedelta(
        seconds=request.app.state.settings.session_ttl_seconds
    )
    session = AuthSession(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=expires_at,
    )
    db.add(session)
    db.flush()
    record_audit_event(
        db,
        action="auth.login",
        target_type="session",
        target_id=session.id,
        outcome="success",
        actor_user_id=user.id,
        detail="Issued bearer session.",
    )
    db.commit()
    return LoginResponse(
        access_token=raw_token,
        expires_at=expires_at,
        user=UserResponse(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            is_local_default=user.is_local_default,
        ),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout_user(
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
) -> None:
    """Revoke the active bearer session."""
    if principal.session_id is not None:
        sess = db.execute(
            select(AuthSession).where(AuthSession.id == principal.session_id)
        ).scalar_one_or_none()
        if sess is not None and sess.revoked_at is None:
            sess.revoked_at = datetime.now(UTC)
            record_audit_event(
                db,
                action="auth.logout",
                target_type="session",
                target_id=sess.id,
                outcome="success",
                actor_user_id=principal.user.id,
                detail="Session revoked.",
            )
            db.commit()


@router.get("/me", response_model=MeResponse)
def current_user(
    request: Request,
    principal: Principal = Depends(get_current_principal),
) -> MeResponse:
    """Return the active principal and deployment auth mode."""
    return MeResponse(
        user=UserResponse(
            id=principal.user.id,
            email=principal.user.email,
            display_name=principal.user.display_name,
            is_local_default=principal.user.is_local_default,
        ),
        auth_method=principal.auth_method,
        auth_mode=request.app.state.settings.auth_mode,
    )
