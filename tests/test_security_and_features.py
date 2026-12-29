"""Tests for upgraded security, forgot/reset password, uploads, comments, SLA, feedback, and notifications."""

import io
from datetime import timedelta

from app.extensions import db as _db
from app.models import (
    Complaint,
    ComplaintAttachment,
    Notification,
    PasswordResetToken,
    utcnow,
)
from app.services.analytics import get_admin_analytics, get_staff_analytics
from app.services.email import hash_reset_token, issue_password_reset_token
from app.services.security import reset_rate_limits
from tests.conftest import login_as

VALID_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00"
    b"\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
)


def test_forgot_password_non_enumeration_and_reset_flow(client, db, make_user):
    user = make_user(email="resetme@example.com", password="OldPassword1!")

    # Unregistered email gives identical generic message & creates no token
    r_unknown = client.post("/auth/forgot-password", data={"email": "ghost@example.com"}, follow_redirects=True)
    assert r_unknown.status_code == 200
    assert b"If an active account matches that email address" in r_unknown.data
    assert PasswordResetToken.query.count() == 0

    # Registered email gives identical message & stores only SHA-256 hash
    r_known = client.post("/auth/forgot-password", data={"email": "resetme@example.com"}, follow_redirects=True)
    assert r_known.status_code == 200
    assert b"If an active account matches that email address" in r_known.data
    first_token = PasswordResetToken.query.filter_by(user_id=user.id).first()
    assert first_token is not None

    # Issue a second token -> first token must be invalidated immediately
    raw_token = issue_password_reset_token(user)
    db.session.refresh(first_token)
    assert first_token.used_at is not None
    stored_raw = PasswordResetToken.query.filter_by(token_hash=raw_token).first()
    assert stored_raw is None
    stored_hashed = PasswordResetToken.query.filter_by(token_hash=hash_reset_token(raw_token)).first()
    assert stored_hashed is not None

    # Weak password rejected
    r_weak = client.post(
        f"/auth/reset-password/{raw_token}",
        data={"new_password": "weak", "confirm_password": "weak"},
    )
    assert r_weak.status_code == 200
    assert b"Password must include" in r_weak.data

    # Valid reset updates password, consumes token, allows login with new password only
    r_ok = client.post(
        f"/auth/reset-password/{raw_token}",
        data={"new_password": "NewStrongPassword9!", "confirm_password": "NewStrongPassword9!"},
        follow_redirects=True,
    )
    assert r_ok.status_code == 200
    assert b"reset successfully" in r_ok.data
    assert user.check_password("NewStrongPassword9!") is True
    assert user.check_password("OldPassword1!") is False

    # Reusing the same token must fail
    r_reuse = client.post(
        f"/auth/reset-password/{raw_token}",
        data={"new_password": "AnotherPassword9!", "confirm_password": "AnotherPassword9!"},
        follow_redirects=True,
    )
    assert b"already been used" in r_reuse.data

    # Login with new password works
    r_login = login_as(client, user.email, "NewStrongPassword9!")
    assert r_login.status_code == 302 and "/user/dashboard" in r_login.headers["Location"]


def test_expired_and_invalid_reset_tokens_rejected(client, db, make_user):
    user = make_user(email="exp@example.com")
    raw_token = issue_password_reset_token(user)
    record = PasswordResetToken.query.filter_by(token_hash=hash_reset_token(raw_token)).first()
    record.expires_at = utcnow() - timedelta(minutes=1)
    db.session.commit()

    r_exp = client.get(f"/auth/reset-password/{raw_token}", follow_redirects=True)
    assert b"expired" in r_exp.data

    r_bad = client.get("/auth/reset-password/not-a-real-token-1234567890", follow_redirects=True)
    assert b"invalid" in r_bad.data


def test_password_strength_on_change_password(client, make_user):
    user = make_user(email="strength@example.com")
    login_as(client, user.email)
    res = client.post(
        "/auth/profile",
        data={
            "submit_password": "1",
            "current_password": "Password123!",
            "new_password": "alllowercasepassword",
            "confirm_new_password": "alllowercasepassword",
        },
    )
    assert res.status_code == 200
    assert b"Password must include" in res.data


def test_rate_limiting_login_and_forgot_password(app, client, make_user):
    reset_rate_limits()
    app.config.update({"RATELIMIT_ENABLED": True, "LOGIN_RATE_LIMIT": (2, 60), "RESET_RATE_LIMIT": (2, 60)})
    make_user(email="rl@example.com")

    assert client.post("/auth/login", data={"email": "rl@example.com", "password": "Bad!"}).status_code == 401
    assert client.post("/auth/login", data={"email": "rl@example.com", "password": "Bad!"}).status_code == 401
    assert client.post("/auth/login", data={"email": "rl@example.com", "password": "Bad!"}).status_code == 429

    assert client.post("/auth/forgot-password", data={"email": "rl@example.com"}).status_code == 302
    assert client.post("/auth/forgot-password", data={"email": "rl@example.com"}).status_code == 302
    assert client.post("/auth/forgot-password", data={"email": "rl@example.com"}).status_code == 429
    reset_rate_limits()


def test_attachment_upload_validation_and_access_control(client, tmp_path, app, make_user, make_complaint):
    app.config["UPLOAD_FOLDER"] = str(tmp_path)
    owner = make_user(email="up_owner@example.com")
    other = make_user(email="up_other@example.com")
    complaint = make_complaint(user=owner)

    login_as(client, owner.email)

    # Disallowed extension blocked
    r_exe = client.post(
        f"/tickets/{complaint.id}/attachments",
        data={"attachment": (io.BytesIO(b"MZbad"), "malware.exe")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert b"Unsupported file type" in r_exe.data
    assert ComplaintAttachment.query.count() == 0

    # Spoofed extension (non-PNG content inside .png) blocked
    r_fake = client.post(
        f"/tickets/{complaint.id}/attachments",
        data={"attachment": (io.BytesIO(b"NOT A PNG"), "fake.png")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert b"does not match its extension" in r_fake.data

    # Valid PNG succeeds & owner can download
    r_ok = client.post(
        f"/tickets/{complaint.id}/attachments",
        data={"attachment": (io.BytesIO(VALID_PNG), "evidence.png")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert b"uploaded successfully" in r_ok.data
    att = ComplaintAttachment.query.first()
    assert att is not None
    assert client.get(f"/tickets/{complaint.id}/attachments/{att.id}").status_code == 200

    # Unrelated user cannot download or upload
    client.post("/auth/logout")
    login_as(client, other.email)
    assert client.get(f"/tickets/{complaint.id}/attachments/{att.id}").status_code == 403


def test_comments_internal_isolation_escalation_reopen_feedback_and_notifications(
    client, db, make_user, make_staff, make_complaint
):
    admin = make_user(email="feat_admin@example.com", role="admin")
    owner = make_user(email="feat_user@example.com", role="user")
    staff = make_staff(email="feat_staff@example.com", employee_code="EMP-F1")

    login_as(client, owner.email)
    complaint = make_complaint(user=owner, priority="Medium")
    # Admin receives notification on new submission
    assert Notification.query.filter_by(user_id=admin.id, is_read=False).count() >= 1

    # User escalates open complaint
    r_esc = client.post(
        f"/tickets/{complaint.id}/escalate",
        data={"reason": "Affecting entire exam lab urgently."},
        follow_redirects=True,
    )
    assert r_esc.status_code == 200
    reloaded = db.session.get(Complaint, complaint.id)
    assert reloaded.is_escalated is True
    assert reloaded.priority == "High"

    # Public comment by user
    client.post(f"/tickets/{complaint.id}/comments", data={"body": "Please check rack B as well."})
    client.post("/auth/logout")

    # Admin assigns staff & posts INTERNAL comment
    login_as(client, admin.email)
    client.post(
        f"/admin/complaints/{complaint.id}",
        data={"assigned_staff_id": str(staff.id), "status": "In Progress", "admin_remarks": "Urgent."},
    )
    client.post(
        f"/tickets/{complaint.id}/comments",
        data={"body": "SECRET_INTERNAL_NOTE_123", "is_internal": "y"},
    )
    client.post("/auth/logout")

    # User must NOT see internal note
    login_as(client, owner.email)
    user_html = client.get(f"/user/complaints/{complaint.id}").get_data(as_text=True)
    assert "Please check rack B as well." in user_html
    assert "SECRET_INTERNAL_NOTE_123" not in user_html
    client.post("/auth/logout")

    # Staff DOES see internal note, resolves complaint
    login_as(client, staff.user.email)
    staff_html = client.get(f"/staff/complaints/{complaint.id}").get_data(as_text=True)
    assert "SECRET_INTERNAL_NOTE_123" in staff_html
    client.post(
        f"/staff/complaints/{complaint.id}",
        data={"status": "Resolved", "remarks": "Replaced faulty switch port."},
    )
    client.post("/auth/logout")

    # User submits 5-star feedback after resolution & tests notifications mark-all-read
    login_as(client, owner.email)
    r_fb = client.post(
        f"/tickets/{complaint.id}/feedback",
        data={"rating": "5", "comment": "Very fast response!"},
        follow_redirects=True,
    )
    assert r_fb.status_code == 200
    assert db.session.get(Complaint, complaint.id).feedback.rating == 5

    # Notifications page & mark all read
    assert Notification.query.filter_by(user_id=owner.id, is_read=False).count() >= 1
    client.post("/notifications/read-all")
    assert Notification.query.filter_by(user_id=owner.id, is_read=False).count() == 0

    # Reopen resolved complaint
    client.post(
        f"/tickets/{complaint.id}/reopen",
        data={"reason": "Issue came back after power cycle."},
    )
    reopened = db.session.get(Complaint, complaint.id)
    assert reopened.status == "In Progress"
    assert reopened.reopened_count == 1

    # Verify overdue & analytics helpers
    reopened.due_at = utcnow() - timedelta(hours=3)
    db.session.commit()
    adm_stats = get_admin_analytics()
    st_stats = get_staff_analytics(staff.id)
    assert adm_stats["kpis"]["overdue"] == 1
    assert adm_stats["kpis"]["avg_rating"] == 5.0
    assert st_stats["overdue"] == 1
    assert st_stats["high_priority_open"] == 1
    assert st_stats["avg_rating"] == 5.0
