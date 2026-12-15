from datetime import UTC, datetime

import pytest
from jose import jwt

from app.config import get_settings
from app.database import SessionLocal
from app.models.user import AuditLog, User
from app.security import hash_password
from app.services import auth as auth_service


@pytest.fixture(autouse=True)
def reset_login_throttle():
    auth_service._login_failures.clear()
    yield
    auth_service._login_failures.clear()


def _login(client, password: str = "ChangeMe123!"):
    return client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": password},
    )


def _headers(client) -> dict[str, str]:
    response = _login(client)
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


def _create_user(email: str, password: str, is_admin: bool) -> None:
    db = SessionLocal()
    try:
        db.add(User(email=email, password_hash=hash_password(password), is_active=True, is_admin=is_admin))
        db.commit()
    finally:
        db.close()


def _audit_actions() -> list[str]:
    db = SessionLocal()
    try:
        return [row.action for row in db.query(AuditLog).all()]
    finally:
        db.close()


def test_repeated_failures_lock_the_account_even_for_the_right_password(client):
    for _ in range(get_settings().login_max_failures):
        assert _login(client, "wrong-password").status_code == 401

    blocked = _login(client)
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "http_error"

    # Clearing the throttle (what the lockout expiry does) restores access.
    auth_service.clear_login_failures(
        auth_service.login_throttle_key("admin@example.com", "testclient")
    )
    assert _login(client).status_code == 200


def test_login_failure_table_stays_bounded(client, monkeypatch):
    monkeypatch.setattr(auth_service, "_MAX_TRACKED_KEYS", 5)

    for i in range(20):
        auth_service.record_login_failure(f"user{i}@example.com|1.2.3.4")
    assert len(auth_service._login_failures) <= 5

    key = auth_service.login_throttle_key("target@example.com", "1.2.3.4")
    for _ in range(get_settings().login_max_failures):
        auth_service.record_login_failure(key)
    assert auth_service.login_throttled(key)


def test_successful_login_resets_the_failure_counter(client):
    for _ in range(get_settings().login_max_failures - 1):
        _login(client, "wrong-password")
    assert _login(client).status_code == 200
    assert _login(client, "wrong-password").status_code == 401


def test_login_and_logout_are_audited(client):
    tokens = _login(client).json()["data"]
    assert "login" in _audit_actions()

    assert client.post("/api/v1/auth/logout", json={"refresh_token": tokens["refresh_token"]}).status_code == 200
    assert "logout" in _audit_actions()

    _login(client, "wrong-password")
    assert "login_failed" in _audit_actions()


def test_access_token_lifetime_is_one_hour(client):
    tokens = _login(client).json()["data"]
    settings = get_settings()
    claims = jwt.decode(tokens["access_token"], settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    lifetime = datetime.fromtimestamp(claims["exp"], UTC) - datetime.now(UTC)
    assert 59 <= lifetime.total_seconds() / 60 <= 60


def test_non_admin_cannot_post_journal_entries(client):
    _create_user("staff@example.com", "StaffPass123!", is_admin=False)
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "staff@example.com", "password": "StaffPass123!"},
    )
    assert login.status_code == 200
    staff_headers = {"Authorization": f"Bearer {login.json()['data']['access_token']}"}

    entry = {
        "date": "2026-01-15",
        "description": "manual",
        "lines": [
            {"account_id": 1, "debit": "10.00", "credit": "0"},
            {"account_id": 2, "debit": "0", "credit": "10.00"},
        ],
    }
    forbidden = client.post("/api/v1/accounting/journal-entries", json=entry, headers=staff_headers)
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["message"] == "Administrator privileges required"

    # Read access is still available to ordinary users.
    assert client.get("/api/v1/accounting/trial-balance", headers=staff_headers).status_code == 200
    # Administrators are unaffected.
    assert client.post("/api/v1/accounting/journal-entries", json=entry, headers=_headers(client)).status_code == 200
