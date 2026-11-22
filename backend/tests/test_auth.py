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

