from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    PasswordChangeRequest,
    RefreshRequest,
    UserCreate,
    UserResponse,
    UserUpdate,
)
from app.schemas.common import ok
from app.security import hash_password, verify_password
from app.services.auth import (
    audit_event,
    authenticate_user,
    clear_login_failures,
    get_current_admin,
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


def _user_payload(user: User) -> dict:
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        is_admin=user.is_admin,
    ).model_dump(mode="json")


@router.get("/me")
def me(current_user: User = Depends(get_current_user)) -> dict:
    return ok(_user_payload(current_user))


@router.patch("/me")
def update_me(
    payload: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    changes = payload.model_dump(exclude_unset=True)

    if "email" in changes and changes["email"] is not None and changes["email"] != current_user.email:
        if db.query(User).filter(User.email == changes["email"]).first() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A user with this email already exists",
            )
        current_user.email = changes["email"]

    if "full_name" in changes:
        current_user.full_name = (changes["full_name"] or "").strip() or None

    db.commit()
    db.refresh(current_user)
    audit_event(db, "profile_updated", actor_user_id=current_user.id)
    return ok(_user_payload(current_user))


@router.get("/users")
def list_users(
    _admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> dict:
    query = db.query(User).order_by(User.id)
    total = query.count()
    users = query.offset((page - 1) * page_size).limit(page_size).all()
    return ok([_user_payload(user) for user in users], meta={"page": page, "page_size": page_size, "total": total})


@router.post("/users", status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> dict:
    if db.query(User).filter(User.email == payload.email).first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        )
    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        is_active=True,
        is_admin=payload.is_admin,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    audit_event(db, "user_created", actor_user_id=admin.id, details=f"user_id={user.id} is_admin={user.is_admin}")
    return ok(_user_payload(user))


@router.post("/me/password")
def change_password(
    payload: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")

    current_user.password_hash = hash_password(payload.new_password)
    # A password change ends every existing session: revoke the refresh tokens.
    now = datetime.now(UTC)
    for token in current_user.refresh_tokens:
        if token.revoked_at is None:
            token.revoked_at = now
    db.commit()
    audit_event(db, "password_changed", actor_user_id=current_user.id)
    return ok({"status": "password_changed"})

