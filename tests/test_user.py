"""User dashboard, complaint submission, tracking, filter, and isolation tests."""

from app.models import Complaint
from tests.conftest import login_as


def test_user_can_submit_view_edit_and_delete_pending_complaint(client, make_user):
    user = make_user(email="u1@example.com")
    login_as(client, user.email)

    # Submit
    res = client.post(
        "/user/complaints/new",
        data={
            "title": "Wi-Fi down in Room 302",
            "category": "Internet/Wi-Fi",
            "priority": "High",
            "location": "Block A, 302",
            "description": "Campus wireless network has no internet connectivity since morning.",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Complaint submitted successfully" in res.data

    complaint = Complaint.query.filter_by(user_id=user.id).first()
    assert complaint is not None
    assert complaint.ticket_id.encode() in res.data
    assert complaint.status == "Pending"

    # Edit while pending
    edit_res = client.post(
        f"/user/complaints/{complaint.id}/edit",
        data={
            "title": "Wi-Fi completely down in Lab 302",
            "category": "Internet/Wi-Fi",
            "priority": "High",
            "location": "Block A, Lab 302",
            "description": "Updated description with more details about affected PCs.",
        },
        follow_redirects=True,
    )
    assert edit_res.status_code == 200
    assert b"Lab 302" in edit_res.data
    assert len(complaint.updates) == 2

    # Withdraw pending complaint
    del_res = client.post(f"/user/complaints/{complaint.id}/delete", follow_redirects=True)
    assert del_res.status_code == 200
    assert b"withdrawn" in del_res.data
    assert Complaint.query.count() == 0


def test_user_cannot_access_other_users_complaint(client, make_user, make_complaint):
    alice = make_user(email="alice@example.com")
    bob = make_user(email="bob@example.com")
    bob_ticket = make_complaint(user=bob, title="Bob secret issue")

    login_as(client, alice.email)
    assert client.get(f"/user/complaints/{bob_ticket.id}").status_code == 403
    assert client.post(f"/user/complaints/{bob_ticket.id}/delete").status_code == 403


def test_user_search_and_filter_complaints(client, make_user, make_complaint):
    user = make_user(email="filter@example.com")
    c1 = make_complaint(user=user, title="Flickering lights", category="Electricity", priority="Medium")
    c2 = make_complaint(user=user, title="Router offline", category="Internet/Wi-Fi", priority="High")

    login_as(client, user.email)
    res_cat = client.get("/user/complaints?category=Electricity")
    assert b"Flickering lights" in res_cat.data
    assert b"Router offline" not in res_cat.data

    res_ticket = client.get(f"/user/complaints?q={c2.ticket_id}")
    assert c2.ticket_id.encode() in res_ticket.data
    assert c1.ticket_id.encode() not in res_ticket.data
