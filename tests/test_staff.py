"""Staff workspace isolation, progress updates, and unauthorized access tests."""

from app.models import Complaint
from tests.conftest import login_as


def test_staff_sees_only_assigned_complaints_and_can_resolve(client, db, make_user, make_staff, make_complaint):
    reporter = make_user(email="rep@example.com")
    staff1 = make_staff(email="s1@example.com", employee_code="EMP-01")
    staff2 = make_staff(email="s2@example.com", employee_code="EMP-02")

    mine = make_complaint(user=reporter, title="Assigned to Staff 1")
    others = make_complaint(user=reporter, title="Assigned to Staff 2")
    unassigned = make_complaint(user=reporter, title="Nobody owns this")

    mine.assigned_staff = staff1
    mine.status = "In Progress"
    others.assigned_staff = staff2
    db.session.commit()

    login_as(client, staff1.user.email)

    # Dashboard & list show only `mine`
    dash = client.get("/staff/dashboard")
    assert b"Assigned to Staff 1" in dash.data
    assert b"Assigned to Staff 2" not in dash.data
    assert b"Nobody owns this" not in dash.data

    # Unauthorized direct URLs return 403
    assert client.get(f"/staff/complaints/{others.id}").status_code == 403
    assert client.get(f"/staff/complaints/{unassigned.id}").status_code == 403
    assert client.get("/admin/dashboard").status_code == 403
    assert client.get("/user/dashboard").status_code == 403

    # Post progress and resolve assigned ticket
    res = client.post(
        f"/staff/complaints/{mine.id}",
        data={
            "status": "Resolved",
            "remarks": "Replaced faulty power cable and verified projection works.",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    reloaded = db.session.get(Complaint, mine.id)
    assert reloaded.status == "Resolved"
    assert reloaded.resolved_at is not None
    assert any("faulty power cable" in u.remarks for u in reloaded.updates)


def test_admin_created_staff_can_login_with_normalized_email(client, make_user):
    admin = make_user(email="adm_staff_login@example.com", role="admin")
    login_as(client, admin.email)

    create_res = client.post(
        "/admin/staff",
        data={
            "full_name": "Nitesh Sharma",
            "email": "  Nitesh.Tech@Example.COM  ",
            "employee_code": "emp-777",
            "specialization": "Technical Issue",
            "department": "Computer Science",
            "phone": "9876543210",
            "password": "Staff#Login@2026!",
        },
        follow_redirects=False,
    )
    assert create_res.status_code == 302
    client.post("/auth/logout")

    # Log in with mixed case and extra whitespace
    login_res = client.post(
        "/auth/login",
        data={
            "email": "  NITESH.TECH@example.com ",
            "password": "Staff#Login@2026!",
        },
        follow_redirects=False,
    )
    assert login_res.status_code == 302
    assert "/staff/dashboard" in login_res.headers["Location"]
    assert client.get("/staff/dashboard").status_code == 200
