from datetime import UTC, datetime, timedelta

from app.database import SessionLocal
from app.models.user import AuditLog, User
from app.services.audit import prune_audit_logs


def _admin_headers(client) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "ChangeMe123!"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


def _add_log(action: str, details: str, age_days: int = 0) -> None:
    db = SessionLocal()
    try:
        db.add(
            AuditLog(
                action=action,
                details=details,
                created_at=datetime.now(UTC) - timedelta(days=age_days),
            )
        )
        db.commit()
    finally:
        db.close()


def test_admin_reads_audit_logs_newest_first_with_filters(client):
    _add_log("login", "email=admin@example.com")
    _add_log("customer_created", "customer_id=7 name=Acme")

    response = client.get("/api/v1/audit/logs?page_size=1", headers=_admin_headers(client))

    assert response.status_code == 200
    body = response.json()
    # The login used to reach this endpoint is the newest row.
    assert [row["action"] for row in body["data"]] == ["login"]
    assert body["meta"]["total"] >= 3

    filtered = client.get(
        "/api/v1/audit/logs?action=login", headers=_admin_headers(client)
    ).json()
    assert {row["action"] for row in filtered["data"]} == {"login"}
    assert filtered["meta"]["total"] >= 2

    searched = client.get(
        "/api/v1/audit/logs?search=Acme", headers=_admin_headers(client)
    ).json()
    assert [row["action"] for row in searched["data"]] == ["customer_created"]


def test_audit_log_shows_the_actor_email(client):
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "admin@example.com").one()
        db.add(AuditLog(actor_user_id=user.id, action="login", created_at=datetime.now(UTC)))
        db.commit()
    finally:
        db.close()

    row = client.get("/api/v1/audit/logs", headers=_admin_headers(client)).json()["data"][0]

    assert row["actor_email"] == "admin@example.com"


def test_audit_rejects_invalid_dates(client):
    headers = _admin_headers(client)
    assert client.get("/api/v1/audit/logs?from_date=nope", headers=headers).status_code == 400
    assert client.get("/api/v1/audit/logs?to_date=nope", headers=headers).status_code == 400


def test_audit_to_date_filter_includes_the_whole_last_day(client):
    db = SessionLocal()
    try:
        db.add(AuditLog(action="late_log", details="at ten", created_at=datetime(2026, 3, 21, 10, 0, tzinfo=UTC)))
        db.commit()
    finally:
        db.close()

    body = client.get(
        "/api/v1/audit/logs?from_date=2026-03-21&to_date=2026-03-21", headers=_admin_headers(client)
    ).json()

    assert [row["action"] for row in body["data"]] == ["late_log"]


def test_staff_cannot_read_audit_logs(client):
    admin = _admin_headers(client)
    created = client.post(
        "/api/v1/auth/users",
        json={"email": "staff@example.com", "password": "StaffPass123!"},
        headers=admin,
    )
    assert created.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "staff@example.com", "password": "StaffPass123!"},
    )
    staff = {"Authorization": f"Bearer {login.json()['data']['access_token']}"}

    assert client.get("/api/v1/audit/logs", headers=staff).status_code == 403


def test_prune_removes_rows_older_than_the_retention_window(client):
    _add_log("ancient", "old", age_days=91)
    _add_log("recent", "new", age_days=89)

    db = SessionLocal()
    try:
        before = db.query(AuditLog).count()
        removed = prune_audit_logs(db, 90)
        actions = [row.action for row in db.query(AuditLog).all()]
    finally:
        db.close()

    assert removed == 1
    assert "ancient" not in actions
    assert "recent" in actions
    assert len(actions) == before - 1


def test_prune_refuses_a_negative_window(client):
    _add_log("login", "keep me")

    db = SessionLocal()
    try:
        before = db.query(AuditLog).count()
        assert prune_audit_logs(db, -1) == 0
        assert db.query(AuditLog).count() == before
    finally:
        db.close()
