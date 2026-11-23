from tests.conftest import register


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_register_login_me(client):
    headers = register(client, email="  Alice@Example.COM ")
    me = client.get("/auth/me", headers=headers)
    assert me.status_code == 200
    body = me.json()
    assert body["email"] == "alice@example.com"
    assert "password_hash" not in body

    r = client.post("/auth/login", json={"email": "alice@example.com", "password": "password123"})
    assert r.status_code == 200
    assert r.json()["access_token"]


def test_duplicate_email_conflict(client):
    register(client)
    r = client.post("/auth/register", json={"name": "A", "email": "ALICE@example.com", "password": "password123"})
    assert r.status_code == 409


def test_bad_login(client):
    register(client)
    assert client.post("/auth/login", json={"email": "alice@example.com", "password": "wrongpass1"}).status_code == 401
    assert client.post("/auth/login", json={"email": "nobody@example.com", "password": "wrongpass1"}).status_code == 401


def test_short_password_rejected(client):
    r = client.post("/auth/register", json={"name": "A", "email": "a@example.com", "password": "short"})
    assert r.status_code == 422


def test_protected_routes_require_auth(client):
    assert client.get("/courses").status_code == 401
    assert client.get("/courses", headers={"Authorization": "Bearer garbage"}).status_code == 401
