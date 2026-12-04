from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, LogoutRequest, RefreshRequest, UserResponse
from app.schemas.common import ok
from app.services.auth import (
    audit_event,
    authenticate_user,
    clear_login_failures,
    get_current_user,
    issue_token_pair,
    login_throttle_key,
    login_throttled,
    record_login_failure,
    refresh_token_pair,
    revoke_refresh_token,
)


router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> dict:
    key = login_throttle_key(payload.email, request.client.host if request.client else None)
    if login_throttled(key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts, try again later",
        )
    user = authenticate_user(db, payload.email, payload.password)
    if user is None:
        record_login_failure(key)
        audit_event(db, "login_failed", details=f"email={payload.email}")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    clear_login_failures(key)
    audit_event(db, "login", actor_user_id=user.id, details=f"email={user.email}")
    return ok(issue_token_pair(db, user).model_dump(mode="json"))


@router.post("/refresh")
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> dict:
    token_pair = refresh_token_pair(db, payload.refresh_token)
    if token_pair is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    return ok(token_pair.model_dump(mode="json"))


@router.post("/logout")
def logout(payload: LogoutRequest, db: Session = Depends(get_db)) -> dict:
    if payload.refresh_token:
        user_id = revoke_refresh_token(db, payload.refresh_token)
        if user_id is not None:
            audit_event(db, "logout", actor_user_id=user_id)
    return ok({"status": "logged_out"})


@router.get("/me")
def me(current_user: User = Depends(get_current_user)) -> dict:
    user = UserResponse(
        id=current_user.id,
        email=current_user.email,
        is_active=current_user.is_active,
        is_admin=current_user.is_admin,
    )
    return ok(user.model_dump(mode="json"))

