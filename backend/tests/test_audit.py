"""Master-data changes must leave an audit trail.

Login/logout and financial writes were already audited; master data was not, so
"who renamed this product" or "who deleted this customer" had no answer.
"""
import os

from app.database import SessionLocal
from app.models.user import AuditLog


def login(client):
    resp = client.post("/api/v1/auth/login", json={"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def _audit_rows() -> list[AuditLog]:
    db = SessionLocal()
    try:
        return db.query(AuditLog).order_by(AuditLog.id).all()
    finally:
        db.close()


def test_master_data_crud_is_audited(client):
    headers = login(client)

    customer = client.post("/api/v1/customers", json={"name": "Cust"}, headers=headers).json()["meta"]["id"]
    assert client.patch(f"/api/v1/customers/{customer}", json={"name": "Cust 2"}, headers=headers).status_code == 200
    assert client.delete(f"/api/v1/customers/{customer}", headers=headers).status_code == 200

    supplier = client.post("/api/v1/suppliers", json={"name": "Sup"}, headers=headers).json()["meta"]["id"]
    assert client.patch(f"/api/v1/suppliers/{supplier}", json={"name": "Sup 2"}, headers=headers).status_code == 200
    assert client.delete(f"/api/v1/suppliers/{supplier}", headers=headers).status_code == 200

    category = client.post("/api/v1/categories", json={"name": "Cat"}, headers=headers).json()["meta"]["id"]
    assert client.patch(f"/api/v1/categories/{category}", json={"name": "Cat 2"}, headers=headers).status_code == 200
    assert client.delete(f"/api/v1/categories/{category}", headers=headers).status_code == 200

    product = client.post(
        "/api/v1/products",
        json={"name": "P1", "sale_price": 10, "cost_price": 5, "product_type": "physical"},
        headers=headers,
    ).json()["meta"]["id"]
    assert client.patch(f"/api/v1/products/{product}", json={"name": "P1b"}, headers=headers).status_code == 200
    assert client.delete(f"/api/v1/products/{product}", headers=headers).status_code == 200

    tag = client.post("/api/v1/tags", json={"name": "Tag"}, headers=headers).json()["meta"]["id"]
    assert client.patch(f"/api/v1/tags/{tag}", json={"name": "Tag 2"}, headers=headers).status_code == 200
    assert client.delete(f"/api/v1/tags/{tag}", headers=headers).status_code == 200

    bank = client.post("/api/v1/bank-accounts", json={"name": "Main"}, headers=headers).json()["meta"]["id"]
    assert client.patch(f"/api/v1/bank-accounts/{bank}", json={"name": "Main 2"}, headers=headers).status_code == 200
    assert client.delete(f"/api/v1/bank-accounts/{bank}", headers=headers).status_code == 200

    actions = [row.action for row in _audit_rows()]
    for entity in ("customer", "supplier", "category", "product", "tag", "bank_account"):
        for verb in ("created", "updated", "deleted"):
            assert f"{entity}_{verb}" in actions, f"missing {entity}_{verb}"

    # Rows name the actor, so the trail is attributable to a person.
    db = SessionLocal()
    try:
        admin_id = db.query(AuditLog).filter(AuditLog.action == "customer_created").one().actor_user_id
    finally:
        db.close()
    assert admin_id is not None


def test_manual_journal_entry_is_audited(client):
    headers = login(client)
    resp = client.post(
        "/api/v1/accounting/journal-entries",
        json={
            "date": "2026-06-30T00:00:00",
            "description": "Opening adjustment",
            "lines": [
                {"account_id": 1, "debit": 500, "credit": 0},
                {"account_id": 2, "debit": 0, "credit": 500},
            ],
        },
        headers=headers,
    )
    assert resp.status_code == 200
    assert "manual_journal_entry_created" in [row.action for row in _audit_rows()]
