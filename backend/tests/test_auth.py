"""Tests for authentication, JWT rotation, logout, RBAC, and password validation."""

from tests.conftest import auth_headers, register_and_login


def test_register_login_refresh_logout_flow(client):
    # Register first user -> becomes admin
    token, reg_data = register_and_login(client, email="first@sentinel-ops.org")
    assert reg_data["user"]["role"] == "admin"
    assert "password_hash" not in reg_data["user"]

    # Second user -> developer
    dev_token, dev_data = register_and_login(
        client, email="dev@sentinel-ops.org", full_name="Dev User"
    )
    assert dev_data["user"]["role"] == "developer"

    # Duplicate email rejected
    dup = client.post(
        "/api/auth/register",
        json={"email": "first@sentinel-ops.org", "full_name": "Dup", "password": "StrongPass1!"},
    )
    assert dup.status_code == 409

    # Login with valid credentials
    login = client.post(
        "/api/auth/login",
        json={"email": "first@sentinel-ops.org", "password": "StrongPass1!"},
    )
    assert login.status_code == 200
    refresh = login.json()["refresh_token"]

    # Login with invalid password
    bad = client.post(
        "/api/auth/login",
        json={"email": "first@sentinel-ops.org", "password": "WrongPassword9!"},
    )
    assert bad.status_code == 401

    # Access protected endpoint
    me = client.get("/api/auth/me", headers=auth_headers(token))
    assert me.status_code == 200
    assert me.json()["email"] == "first@sentinel-ops.org"

    # Protected endpoint rejects missing token
    unauth = client.get("/api/auth/me")
    assert unauth.status_code == 401

    # Refresh rotates token
    refreshed = client.post("/api/auth/refresh", json={"refresh_token": refresh})
    assert refreshed.status_code == 200
    new_refresh = refreshed.json()["refresh_token"]
    assert new_refresh != refresh

    # Reusing old rotated token fails
    reused = client.post("/api/auth/refresh", json={"refresh_token": refresh})
    assert reused.status_code == 401

    # Logout revokes new refresh token
    out = client.post(
        "/api/auth/logout",
        json={"refresh_token": new_refresh},
        headers=auth_headers(token),
    )
    assert out.status_code == 200

    after_logout = client.post("/api/auth/refresh", json={"refresh_token": new_refresh})
    assert after_logout.status_code == 401

    # Non-admin cannot access admin audit logs
    audit_denied = client.get("/api/audit", headers=auth_headers(dev_token))
    assert audit_denied.status_code == 403


def test_weak_password_rejected(client):
    resp = client.post(
        "/api/auth/register",
        json={"email": "weak@sentinel-ops.org", "full_name": "Weak", "password": "password"},
    )
    assert resp.status_code == 422
