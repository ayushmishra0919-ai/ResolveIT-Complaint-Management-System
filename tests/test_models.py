"""Database model constraints, relationships, and cascade tests."""

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Complaint, ComplaintUpdate, Staff, User


def test_user_complaint_staff_update_relationships(db, make_user, make_staff, make_complaint):
    user = make_user(email="rel@example.com")
    staff = make_staff(email="relstaff@example.com", employee_code="EMP-900")
    complaint = make_complaint(user=user)
    complaint.assigned_staff = staff
    db.session.commit()

    assert complaint.ticket_id.startswith("RIT-")
    assert len(complaint.updates) == 1
    assert complaint.updates[0].action == "Submitted"
    assert staff.assigned_complaints == [complaint]
    assert user.complaints == [complaint]


def test_deleting_complaint_cascades_updates(db, make_user, make_complaint):
    user = make_user(email="casc@example.com")
    complaint = make_complaint(user=user)
    cid = complaint.id
    assert ComplaintUpdate.query.filter_by(complaint_id=cid).count() == 1

    db.session.delete(complaint)
    db.session.commit()
    assert db.session.get(Complaint, cid) is None
    assert ComplaintUpdate.query.filter_by(complaint_id=cid).count() == 0


def test_unique_email_and_employee_code_constraints(db, make_user, make_staff):
    make_user(email="unique@example.com")
    dup_user = User(full_name="Dup", email="unique@example.com", password_hash="x", role="user")
    db.session.add(dup_user)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()

    make_staff(email="st1@example.com", employee_code="EMP-DUP")
    u2 = make_user(email="st2@example.com", role="staff")
    dup_staff = Staff(user_id=u2.id, employee_code="EMP-DUP", specialization="Other", department="Ops")
    db.session.add(dup_staff)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_invalid_role_check_constraint(db):
    bad_user = User(full_name="Bad", email="badrole@example.com", password_hash="x", role="superhacker")
    db.session.add(bad_user)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()
