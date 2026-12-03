from app.core.config import settings

FOREIGN_ORIGIN = "https://evil.example"
PROPERTY = {"name": "Beach House", "address": "123 Ocean Ave"}


def register(client, email="user@example.com", password="secret123"):
    return client.post("/auth/register", json={"email": email, "password": password})


def login(client, email="user@example.com", password="secret123", headers=None):
    return client.post(
        "/auth/login",
        data={"username": email, "password": password},
        headers=headers,
    )


def register_and_login(client, email):
    register(client, email=email)
    token = login(client, email=email).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# --- Email case ---


def test_register_stores_email_lowercased(client):
    response = register(client, email="User@Example.com")

    assert response.status_code == 201
    assert response.json()["email"] == "user@example.com"


def test_register_duplicate_email_with_different_case_rejected(client):
    register(client, email="user@example.com")
    response = register(client, email="USER@example.com")

    assert response.status_code == 400


def test_login_ignores_email_case(client):
    register(client, email="user@example.com")
    response = login(client, email="User@Example.COM")

    assert response.status_code == 200


# --- Session cookie in production ---


def test_login_cookie_is_cross_site_capable_in_production(client, monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")
    register(client)

    set_cookie_header = login(client).headers.get("set-cookie", "").lower()

    assert "httponly" in set_cookie_header
    assert "secure" in set_cookie_header
    assert "samesite=none" in set_cookie_header


def test_logout_clears_cookie_with_production_attributes(client, monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")

    response = client.post("/auth/logout")

    set_cookie_header = response.headers.get("set-cookie", "").lower()
    assert "max-age=0" in set_cookie_header
    assert "secure" in set_cookie_header
    assert "samesite=none" in set_cookie_header


# --- Origin check ---


def test_login_rejects_foreign_origin(client):
    register(client)
    response = login(client, headers={"Origin": FOREIGN_ORIGIN})

    assert response.status_code == 403


def test_create_property_rejects_foreign_origin(client):
    headers = register_and_login(client, "owner1@example.com")

    response = client.post(
        "/properties", json=PROPERTY, headers={**headers, "Origin": FOREIGN_ORIGIN}
    )

    assert response.status_code == 403
    assert client.get("/properties", headers=headers).json() == []


def test_create_property_accepts_allowed_origin(client):
    headers = register_and_login(client, "owner1@example.com")
    allowed_origin = settings.cors_origin_list[0]

    response = client.post(
        "/properties", json=PROPERTY, headers={**headers, "Origin": allowed_origin}
    )

    assert response.status_code == 201


def test_ledger_writes_reject_foreign_origin(client):
    headers = register_and_login(client, "owner1@example.com")
    prop = client.post("/properties", json=PROPERTY, headers=headers).json()
    foreign = {**headers, "Origin": FOREIGN_ORIGIN}

    income = client.post(
        f"/properties/{prop['id']}/incomes",
        json={"date": "2026-01-15", "amount": 150.0, "source": "x"},
        headers=foreign,
    )
    expense = client.post(
        f"/properties/{prop['id']}/expenses",
        json={"date": "2026-01-15", "amount": 50.0, "category": "cleaning"},
        headers=foreign,
    )
    delete = client.delete(f"/properties/{prop['id']}", headers=foreign)

    assert income.status_code == 403
    assert expense.status_code == 403
    assert delete.status_code == 403


# --- Properties ---


def test_update_property_ignores_explicit_null(client):
    headers = register_and_login(client, "owner1@example.com")
    created = client.post("/properties", json=PROPERTY, headers=headers).json()

    response = client.patch(
        f"/properties/{created['id']}",
        json={"name": None, "address": "456 New St"},
        headers=headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Beach House"
    assert body["address"] == "456 New St"


def test_delete_property_with_ledger_entries(client):
    headers = register_and_login(client, "owner1@example.com")
    prop = client.post("/properties", json=PROPERTY, headers=headers).json()
    client.post(
        f"/properties/{prop['id']}/incomes",
        json={"date": "2026-01-15", "amount": 150.0, "source": "x"},
        headers=headers,
    )
    client.post(
        f"/properties/{prop['id']}/expenses",
        json={"date": "2026-01-15", "amount": 50.0, "category": "cleaning"},
        headers=headers,
    )

    response = client.delete(f"/properties/{prop['id']}", headers=headers)

    assert response.status_code == 204
    assert client.get(f"/properties/{prop['id']}", headers=headers).status_code == 404
    summary = client.get("/reports/summary", headers=headers).json()
    assert summary == {"total_income": 0.0, "total_expenses": 0.0, "net_balance": 0.0}
