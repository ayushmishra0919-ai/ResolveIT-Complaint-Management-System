"""Shared pytest fixtures for ResolveIT tests."""

import re
import pytest

from app import create_app
from app.extensions import db as _db
from app.models import Complaint, Staff, User
from app.services.complaints import create_complaint


@pytest.fixture()
def app():
    app = create_app("testing")
    app.config.update(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,  # Disabled for convenience; CSRF explicitly tested in test_auth
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        }
    )
    with app.app_context():
        _db.create_all()
        yield app
        _db.session.remove()
        _db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def csrf_client():
    """Separate client with CSRF protection enabled for security verification."""
    app = create_app("testing")
    app.config.update(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        }
    )
    with app.app_context():
        _db.create_all()
        yield app.test_client(), app
        _db.session.remove()
        _db.drop_all()


@pytest.fixture()
def db(app):
    return _db


@pytest.fixture()
def make_user(db):
    def _create(
        full_name="Test User",
        email="user@test.local",
        password="Password123!",
        role="user",
        department="CS",
        is_active_account=True,
    ):
        user = User(
            full_name=full_name,
            email=email.lower(),
            role=role,
            department=department,
            is_active_account=is_active_account,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        return user

    return _create


@pytest.fixture()
def make_staff(db, make_user):
    def _create(
        full_name="Staff One",
        email="staff1@test.local",
        password="Password123!",
        employee_code="EMP-001",
        specialization="Technical Issue",
        department="IT Ops",
    ):
        user = make_user(
            full_name=full_name,
            email=email,
            password=password,
            role="staff",
            department=department,
        )
        staff = Staff(
            user_id=user.id,
            employee_code=employee_code,
            specialization=specialization,
            department=department,
        )
        db.session.add(staff)
        db.session.commit()
        return staff

    return _create


@pytest.fixture()
def make_complaint(db):
    def _create(
        user,
        title="Broken projector in Room 101",
        description="The ceiling projector does not power on during lectures.",
        category="Technical Issue",
        priority="High",
        location="Block A, Room 101",
    ):
        return create_complaint(
            user=user,
            title=title,
            description=description,
            category=category,
            priority=priority,
            location=location,
        )

    return _create


def login_as(client, email: str, password: str = "Password123!"):
    return client.post(
        "/auth/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )


def extract_csrf_token(html: str) -> str:
    match = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html)
    assert match, "CSRF token field not found in form HTML"
    return match.group(1)
