def _login(client) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "ChangeMe123!"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


def _create(client, headers, **overrides) -> dict:
    payload = {"code": "5210", "name": "Rent", "account_type": "EXPENSE", **overrides}
    return client.post("/api/v1/accounts", json=payload, headers=headers).json()


def test_create_a_child_account_under_a_top_level_account(client):
    headers = _login(client)
    parent = _create(client, headers, code="5000", name="Operating costs")["data"]
    child = client.post(
        "/api/v1/accounts",
        json={"code": "5010", "name": "Rent", "account_type": "EXPENSE", "parent_id": parent["id"]},
        headers=headers,
    )

    assert child.status_code == 201
    assert child.json()["data"]["parent_id"] == parent["id"]


def test_three_levels_are_rejected(client):
    headers = _login(client)
    parent = _create(client, headers, code="5000", name="Operating costs")["data"]
    child = client.post(
        "/api/v1/accounts",
        json={"code": "5010", "name": "Rent", "account_type": "EXPENSE", "parent_id": parent["id"]},
        headers=headers,
    ).json()["data"]

    grandchild = client.post(
        "/api/v1/accounts",
        json={"code": "5011", "name": "Depot rent", "account_type": "EXPENSE", "parent_id": child["id"]},
        headers=headers,
    )

    assert grandchild.status_code == 400
    assert "two levels" in grandchild.json()["error"]["message"]


def test_the_parent_type_must_match(client):
    headers = _login(client)
    asset = client.get("/api/v1/accounts", headers=headers).json()["data"][0]

    response = client.post(
        "/api/v1/accounts",
        json={"code": "5999", "name": "Odd", "account_type": "EXPENSE", "parent_id": asset["id"]},
        headers=headers,
    )

    assert response.status_code == 400


def test_duplicate_codes_are_rejected(client):
    headers = _login(client)
    _create(client, headers)

    duplicate = _create(client, headers, name="Rent again")

    assert duplicate["success"] is False
    assert "already exists" in duplicate["error"]["message"]


def test_a_system_account_cannot_be_moved_or_deactivated(client):
    headers = _login(client)
    cash = next(
        a for a in client.get("/api/v1/accounts", headers=headers).json()["data"] if a["code"] == "1110"
    )
    parent = _create(client, headers, code="5000", name="Operating costs")["data"]

    moved = client.patch(
        f"/api/v1/accounts/{cash['id']}", json={"parent_id": parent["id"]}, headers=headers
    )
    deactivated = client.patch(
        f"/api/v1/accounts/{cash['id']}", json={"is_active": False}, headers=headers
    )

    assert moved.status_code == 400
    assert deactivated.status_code == 400

    # A plain rename is still allowed, so a translation can be corrected.
    renamed = client.patch(
        f"/api/v1/accounts/{cash['id']}", json={"name": "Cash on hand"}, headers=headers
    )
    assert renamed.status_code == 200
    assert renamed.json()["data"]["name"] == "Cash on hand"


def test_staff_cannot_manage_accounts(client):
    admin = _login(client)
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

    assert client.post(
        "/api/v1/accounts",
        json={"code": "5999", "name": "Nope", "account_type": "EXPENSE"},
        headers=staff,
    ).status_code == 403
    assert client.patch(
        "/api/v1/accounts/1", json={"name": "Nope"}, headers=staff
    ).status_code == 403
