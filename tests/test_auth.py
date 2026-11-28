
"""Step 4: registration, login, logout, protected routes."""
import pytest

GOOD = {"username": "alice_1", "email": "Alice@Example.com", "password": "Secret123"}


def register(client, **overrides):
    return client.post("/api/auth/register", json={**GOOD, **overrides})


def test_register_success_hides_password_and_logs_in(client):
    res = register(client)
    assert res.status_code == 201
    body = res.get_json()
    assert body["user"]["email"] == "alice@example.com"
    assert "password" not in str(body).lower()
    assert client.get("/api/auth/me").status_code == 200


def test_duplicate_email_rejected_ignoring_case(client):
    assert register(client).status_code == 201
    res = register(client, username="other_user", email="ALICE@example.COM")
    assert res.status_code == 409


@pytest.mark.parametrize("field,value", [
    ("username", "ab"), ("username", "bad name!"), ("email", "not-an-email"),
    ("password", "short1"), ("password", "allletters"), ("password", "12345678"),
])
def test_invalid_registration_rejected(client, field, value):
    res = register(client, **{field: value})
    assert res.status_code == 422
    assert field in res.get_json()["details"]


def test_non_json_body_rejected(client):
    res = client.post("/api/auth/register", data="username=x")
    assert res.status_code == 415


def test_login_success(client):
    register(client)
    client.post("/api/auth/logout", json={})
    res = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "Secret123"})
    assert res.status_code == 200
    assert client.get("/api/auth/me").status_code == 200


def test_login_wrong_password_and_unknown_email_look_identical(client):
    register(client)
    client.post("/api/auth/logout", json={})
    wrong_pw = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "Nope12345"})
    unknown = client.post("/api/auth/login", json={"email": "ghost@example.com", "password": "Nope12345"})
    assert wrong_pw.status_code == unknown.status_code == 401
    assert wrong_pw.get_json() == unknown.get_json()


def test_protected_route_requires_login(client):
    res = client.get("/api/auth/me")
    assert res.status_code == 401
    assert res.get_json()["error"] == "unauthorized"


def test_logout_ends_session(client):
    register(client)
    assert client.post("/api/auth/logout", json={}).status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_logout_requires_login(client):
    assert client.post("/api/auth/logout", json={}).status_code == 401


def test_password_stored_hashed(client, app):
    from app.models import User
    register(client)
    user = User.query.filter_by(email="alice@example.com").one()
    assert user.password_hash != "Secret123"
    assert user.password_hash.startswith(("scrypt:", "pbkdf2:"))


def test_unknown_api_route_returns_json_404(client):
    res = client.get("/api/nope")
    assert res.status_code == 404
    assert res.get_json()["error"] == "not_found"
