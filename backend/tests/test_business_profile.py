import os

from app.database import SessionLocal
from app.models.business_profile import BusinessProfile


def login(client, email: str | None = None, password: str | None = None) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={
            "email": email or os.environ["ADMIN_EMAIL"],
            "password": password or os.environ["ADMIN_PASSWORD"],
        },
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def test_admin_saves_business_profile(client):
    admin = login(client)

    assert client.get("/api/v1/business-profile", headers=admin).json()["data"]["store_name"] == ""

    saved = client.put(
        "/api/v1/business-profile",
        json={"store_name": "My Store", "currency": "USD"},
        headers=admin,
    )
    assert saved.status_code == 200
    assert saved.json()["data"]["store_name"] == "My Store"
    assert saved.json()["data"]["currency"] == "USD"

    fetched = client.get("/api/v1/business-profile", headers=admin).json()["data"]
    assert fetched["store_name"] == "My Store"


def test_staff_cannot_save_business_profile(client):
    admin = login(client)
    created = client.post(
        "/api/v1/auth/users",
        json={"email": "staff@example.com", "password": "StaffPass123!"},
        headers=admin,
    )
    assert created.status_code == 201
    staff = login(client, "staff@example.com", "StaffPass123!")

    assert client.get("/api/v1/business-profile", headers=staff).status_code == 200
    forbidden = client.put(
        "/api/v1/business-profile",
        json={"store_name": "Staff Store", "currency": "IRT"},
        headers=staff,
    )
    assert forbidden.status_code == 403

    db = SessionLocal()
    try:
        assert db.get(BusinessProfile, 1) is None
    finally:
        db.close()
