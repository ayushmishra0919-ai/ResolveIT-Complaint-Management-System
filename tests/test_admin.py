"""Admin complaint management, staff creation/assignment, and user controls tests."""

from app.models import Complaint, Staff, User
from tests.conftest import login_as


def test_admin_can_create_staff_and_assign_complaint(client, db, make_user, make_complaint):
    admin = make_user(email="admin@example.com", role="admin")
    reporter = make_user(email="reporter@example.com", role="user")
    complaint = make_complaint(user=reporter, title="Power outage in Block B", category="Electricity")

    login_as(client, admin.email)

    # Create staff member
    r_staff = client.post(
        "/admin/staff",
        data={
            "full_name": "Meera Nair",
            "email": "meera@example.com",
            "employee_code": "EMP-201",
            "specialization": "Electricity",
            "department": "Electrical Ops",
            "phone": "9000000000",
            "password": "StaffPassword1!",
        },
        follow_redirects=True,
    )
    assert r_staff.status_code == 200
    assert b"Meera Nair" in r_staff.data
    staff = Staff.query.filter_by(employee_code="EMP-201").first()
    assert staff is not None

    # Assign complaint & add admin remarks (auto Pending -> In Progress)
    r_assign = client.post(
        f"/admin/complaints/{complaint.id}",
        data={
            "assigned_staff_id": str(staff.id),
            "status": "Pending",
            "admin_remarks": "Please inspect MCB panel immediately.",
        },
        follow_redirects=True,
    )
    assert r_assign.status_code == 200
    updated = db.session.get(Complaint, complaint.id)
    assert updated.assigned_staff_id == staff.id
    assert updated.status == "In Progress"
    assert updated.admin_remarks == "Please inspect MCB panel immediately."
    assert any(u.action == "Assigned" for u in updated.updates)


def test_admin_can_resolve_and_reject_complaints(client, db, make_user, make_complaint):
    admin = make_user(email="adm2@example.com", role="admin")
    user = make_user(email="usr2@example.com")
    c = make_complaint(user=user)
    login_as(client, admin.email)

    client.post(
        f"/admin/complaints/{c.id}",
        data={"assigned_staff_id": "0", "status": "Resolved", "admin_remarks": "Fixed by admin."},
    )
    c_reloaded = db.session.get(Complaint, c.id)
    assert c_reloaded.status == "Resolved"
    assert c_reloaded.resolved_at is not None

    client.post(
        f"/admin/complaints/{c.id}",
        data={"assigned_staff_id": "0", "status": "Rejected", "admin_remarks": "Duplicate ticket."},
    )
    c_reloaded = db.session.get(Complaint, c.id)
    assert c_reloaded.status == "Rejected"
    assert c_reloaded.resolved_at is None


def test_admin_can_search_users_and_toggle_active_status(client, db, make_user):
    admin = make_user(email="adm3@example.com", role="admin")
    target = make_user(email="target@example.com", role="user")
    login_as(client, admin.email)

    r_users = client.get("/admin/users?q=target@example.com")
    assert b"target@example.com" in r_users.data

    client.post(f"/admin/users/{target.id}/toggle-status")
    assert db.session.get(User, target.id).is_active_account is False

    # Admin cannot disable own account
    client.post(f"/admin/users/{admin.id}/toggle-status")
    assert db.session.get(User, admin.id).is_active_account is True
