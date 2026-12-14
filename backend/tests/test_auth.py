def test_admin_can_login_and_read_profile(client):
    login_response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "ChangeMe123!"},
    )

    assert login_response.status_code == 200
    token_data = login_response.json()["data"]
    assert token_data["access_token"]
    assert token_data["refresh_token"]

    profile_response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )

    assert profile_response.status_code == 200
    profile = profile_response.json()["data"]
    assert profile["email"] == "admin@example.com"
    assert profile["is_admin"] is True


def test_invalid_login_uses_error_envelope(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "wrong-password"},
    )

    assert response.status_code == 401
    body = response.json()
    assert body["success"] is False
    assert body["data"] is None
    assert body["error"]["code"] == "http_error"


def _login(client) -> dict:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "ChangeMe123!"},
    )
    assert response.status_code == 200
    return response.json()["data"]


def test_refresh_rotates_and_revokes_the_old_token(client):
    tokens = _login(client)
    old_refresh_token = tokens["refresh_token"]

    response = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh_token})

    assert response.status_code == 200
    refreshed = response.json()["data"]
    assert refreshed["access_token"]
    assert refreshed["refresh_token"] != old_refresh_token

    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh_token})
    assert replay.status_code == 401


def _auth_headers(client, email: str = "admin@example.com", password: str = "ChangeMe123!") -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


def test_admin_creates_a_staff_account(client):
    admin = _auth_headers(client)

    response = client.post(
        "/api/v1/auth/users",
        json={"email": "staff@example.com", "password": "StaffPass123!", "is_admin": False},
        headers=admin,
    )

    assert response.status_code == 201
    created = response.json()["data"]
    assert created["email"] == "staff@example.com"
    assert created["is_admin"] is False

    # The new account can sign in, and the administrator can list it.
    staff = client.post(
        "/api/v1/auth/login", json={"email": "staff@example.com", "password": "StaffPass123!"}
    )
    assert staff.status_code == 200
    users = client.get("/api/v1/auth/users", headers=admin).json()["data"]
    assert [user["email"] for user in users] == ["admin@example.com", "staff@example.com"]

    from app.database import SessionLocal
    from app.models.user import AuditLog

    db = SessionLocal()
    try:
        actions = [row.action for row in db.query(AuditLog).all()]
    finally:
        db.close()
    assert "user_created" in actions


def test_created_user_is_not_an_admin_unless_asked(client):
    response = client.post(
        "/api/v1/auth/users",
        json={"email": "clerk@example.com", "password": "ClerkPass123!"},
        headers=_auth_headers(client),
    )

    assert response.status_code == 201
    assert response.json()["data"]["is_admin"] is False



def test_duplicate_user_email_is_rejected(client):
    admin = _auth_headers(client)
    payload = {"email": "staff@example.com", "password": "StaffPass123!"}

    assert client.post("/api/v1/auth/users", json=payload, headers=admin).status_code == 201
    duplicate = client.post("/api/v1/auth/users", json=payload, headers=admin)

    assert duplicate.status_code == 409
    assert duplicate.json()["success"] is False


def test_staff_cannot_manage_users(client):
    admin = _auth_headers(client)
    client.post(
        "/api/v1/auth/users",
        json={"email": "staff@example.com", "password": "StaffPass123!"},
        headers=admin,
    )
    staff = _auth_headers(client, "staff@example.com", "StaffPass123!")

    assert client.get("/api/v1/auth/users", headers=staff).status_code == 403
    assert client.post(
        "/api/v1/auth/users",
        json={"email": "other@example.com", "password": "OtherPass123!"},
        headers=staff,
    ).status_code == 403


def test_a_short_new_password_is_rejected(client):
    response = client.post(
        "/api/v1/auth/me/password",
        json={"current_password": "ChangeMe123!", "new_password": "short"},
        headers=_auth_headers(client),
    )

    assert response.status_code == 422


def test_user_changes_own_password(client):
    admin = _auth_headers(client)
    client.post(
        "/api/v1/auth/users",
        json={"email": "staff@example.com", "password": "StaffPass123!"},
        headers=admin,
    )
    tokens = client.post(
        "/api/v1/auth/login", json={"email": "staff@example.com", "password": "StaffPass123!"}
    ).json()["data"]
    staff = {"Authorization": f"Bearer {tokens['access_token']}"}

    wrong = client.post(
        "/api/v1/auth/me/password",
        json={"current_password": "not-my-password", "new_password": "NewPass123!"},
        headers=staff,
    )
    assert wrong.status_code == 400

    changed = client.post(
        "/api/v1/auth/me/password",
        json={"current_password": "StaffPass123!", "new_password": "NewPass123!"},
        headers=staff,
    )
    assert changed.status_code == 200

    assert client.post(
        "/api/v1/auth/login", json={"email": "staff@example.com", "password": "StaffPass123!"}
    ).status_code == 401
    assert client.post(
        "/api/v1/auth/login", json={"email": "staff@example.com", "password": "NewPass123!"}
    ).status_code == 200

    # Changing the password ends the old sessions.
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}).status_code == 401


def test_refresh_rejects_expired_token(client):
    from datetime import UTC, datetime, timedelta

    from app.database import SessionLocal
    from app.models.user import RefreshToken
    from app.security import hash_token

    tokens = _login(client)
    db = SessionLocal()
    try:
        record = (
            db.query(RefreshToken)
            .filter(RefreshToken.token_hash == hash_token(tokens["refresh_token"]))
            .one()
        )
        record.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        db.commit()
    finally:
        db.close()

    response = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})

    assert response.status_code == 401

