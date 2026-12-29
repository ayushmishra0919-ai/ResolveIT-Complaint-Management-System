"""Authentication, password hashing, CSRF, and role guard tests."""

from app.models import User
from tests.conftest import extract_csrf_token, login_as


def test_user_registration_and_password_hashing(client, db):
    res = client.post(
        "/auth/register",
        data={
            "full_name": "Priya Verma",
            "email": "priya@example.com",
            "department": "IT",
            "phone": "9999999999",
            "password": "StrongPassword1!",
            "confirm_password": "StrongPassword1!",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Account created successfully" in res.data

    user = User.query.filter_by(email="priya@example.com").first()
    assert user is not None
    assert user.role == "user"
    assert user.password_hash != "StrongPassword1!"
    assert user.check_password("StrongPassword1!") is True
    assert user.check_password("WrongPassword") is False


def test_duplicate_email_registration_rejected(client, make_user):
    make_user(email="dup@example.com")
    res = client.post(
        "/auth/register",
        data={
            "full_name": "Another User",
            "email": "dup@example.com",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
    )
    assert res.status_code == 200
    assert b"already exists" in res.data


def test_login_logout_and_role_redirects(client, make_user, make_staff):
    make_user(email="u@example.com", role="user")
    make_user(email="a@example.com", role="admin")
    staff = make_staff(email="s@example.com")

    # Regular user
    r = login_as(client, "u@example.com")
    assert r.status_code == 302 and "/user/dashboard" in r.headers["Location"]
    assert client.post("/auth/logout").status_code == 302

    # Admin
    r = login_as(client, "a@example.com")
    assert r.status_code == 302 and "/admin/dashboard" in r.headers["Location"]
    client.post("/auth/logout")

    # Staff
    r = login_as(client, staff.user.email)
    assert r.status_code == 302 and "/staff/dashboard" in r.headers["Location"]


def test_invalid_login_and_inactive_account(client, make_user):
    make_user(email="active@example.com", is_active_account=True)
    make_user(email="disabled@example.com", is_active_account=False)

    r_bad = login_as(client, "active@example.com", "WrongPass!")
    assert r_bad.status_code == 401
    assert b"Invalid email address or password" in r_bad.data

    r_disabled = login_as(client, "disabled@example.com", "Password123!")
    assert r_disabled.status_code == 403
    assert b"deactivated" in r_disabled.data


def test_role_based_access_control(client, make_user, make_staff):
    make_user(email="user@example.com", role="user")
    login_as(client, "user@example.com")
    assert client.get("/admin/dashboard").status_code == 403
    assert client.get("/admin/api/analytics").status_code == 403
    assert client.get("/staff/dashboard").status_code == 403


def test_csrf_protection_enforced(csrf_client):
    client, _app = csrf_client
    # POST without CSRF token must be rejected with 400
    bad = client.post(
        "/auth/register",
        data={
            "full_name": "No CSRF",
            "email": "nocsrf@example.com",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
    )
    assert bad.status_code == 400

    # Valid CSRF token succeeds
    page = client.get("/auth/register")
    token = extract_csrf_token(page.get_data(as_text=True))
    good = client.post(
        "/auth/register",
        data={
            "csrf_token": token,
            "full_name": "Valid CSRF",
            "email": "validcsrf@example.com",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
        follow_redirects=False,
    )
    assert good.status_code == 302


def test_open_redirect_prevented(client, make_user):
    make_user(email="safe@example.com")
    r = client.post(
        "/auth/login?next=https://evil.example.com/phish",
        data={"email": "safe@example.com", "password": "Password123!"},
        follow_redirects=False,
    )
    assert r.status_code == 302
    assert "evil.example.com" not in r.headers["Location"]
    assert "/user/dashboard" in r.headers["Location"]


def test_profile_and_password_change(client, make_user):
    user = make_user(email="prof@example.com")
    login_as(client, user.email)

    r_prof = client.post(
        "/auth/profile",
        data={
            "submit_profile": "1",
            "full_name": "Updated Name",
            "department": "Data Science",
            "phone": "8888888888",
        },
        follow_redirects=True,
    )
    assert r_prof.status_code == 200
    assert b"Updated Name" in r_prof.data

    r_pwd = client.post(
        "/auth/profile",
        data={
            "submit_password": "1",
            "current_password": "Password123!",
            "new_password": "NewPassword456!",
            "confirm_new_password": "NewPassword456!",
        },
        follow_redirects=True,
    )
    assert r_pwd.status_code == 200
    assert b"Password updated successfully" in r_pwd.data
    assert user.check_password("NewPassword456!") is True


def test_health_endpoint(client):
    res = client.get("/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"
