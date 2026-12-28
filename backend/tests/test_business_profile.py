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


def test_admin_saves_barcode_integration_key(client):
    admin = login(client)

    assert client.get("/api/v1/business-profile/integrations", headers=admin).json()["data"]["barcodenest_api_key_set"] is False

    saved = client.put("/api/v1/business-profile/integrations", json={"barcodenest_api_key": " secret-key "}, headers=admin)
    assert saved.status_code == 200
    assert saved.json()["data"] == {"barcodenest_api_key_set": True}

    # The key itself is never returned by either endpoint.
    fetched = client.get("/api/v1/business-profile", headers=admin).json()["data"]
    assert fetched["barcodenest_api_key_set"] is True
    assert "secret-key" not in str(fetched)

    removed = client.put("/api/v1/business-profile/integrations", json={"barcodenest_api_key": None}, headers=admin)
    assert removed.json()["data"]["barcodenest_api_key_set"] is False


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
    assert client.get("/api/v1/business-profile/integrations", headers=staff).status_code == 403

    db = SessionLocal()
    try:
        assert db.get(BusinessProfile, 1) is None
    finally:
        db.close()
