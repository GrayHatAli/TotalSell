from app.config import get_settings
from app.models.user import User
from app.database import SessionLocal
from app.security import hash_password


def _login(client, email: str = "admin@example.com", password: str = "ChangeMe123!") -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


def _create_user(email: str, password: str) -> None:
    db = SessionLocal()
    try:
        db.add(User(email=email, password_hash=hash_password(password), is_active=True, is_admin=False))
        db.commit()
    finally:
        db.close()


def test_report_exports_are_limited_per_user(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "export_max_per_minute", 2)
    headers = _login(client)

    assert client.get("/api/v1/reports/inventory/csv", headers=headers).status_code == 200
    assert client.get("/api/v1/reports/inventory/excel", headers=headers).status_code == 200

    blocked = client.get("/api/v1/reports/inventory/csv", headers=headers)
    assert blocked.status_code == 429
    assert blocked.json()["error"]["message"] == "Too many downloads, try again in a minute"

    # The counter belongs to one user, so a colleague can still export.
    _create_user("exporter@example.com", "ExporterPass123!")
    colleague = _login(client, "exporter@example.com", "ExporterPass123!")
    assert client.get("/api/v1/reports/inventory/csv", headers=colleague).status_code == 200


def test_invoice_pdf_uses_the_same_limit(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "export_max_per_minute", 1)
    headers = _login(client)

    assert client.get("/api/v1/reports/invoices/999/pdf", headers=headers).status_code == 404
    assert client.get("/api/v1/reports/invoices/999/pdf", headers=headers).status_code == 429


def test_plain_report_reads_are_not_limited(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "export_max_per_minute", 1)
    headers = _login(client)

    for _ in range(3):
        assert client.get("/api/v1/reports/inventory", headers=headers).status_code == 200
