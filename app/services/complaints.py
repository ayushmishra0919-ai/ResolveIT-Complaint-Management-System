"""Complaint lifecycle business logic and audit logging."""

import secrets
from datetime import datetime, timezone

from sqlalchemy import or_

from app.extensions import db
from app.models import (
    ALLOWED_STAFF_STATUSES,
    Complaint,
    ComplaintUpdate,
    Staff,
    User,
    utcnow,
)


def generate_ticket_id() -> str:
    """Generate a unique human-readable ticket ID such as RIT-2026-A3F9C2."""
    year = datetime.now(timezone.utc).year
    for _ in range(25):
        suffix = secrets.token_hex(3).upper()
        candidate = f"RIT-{year}-{suffix}"
        if not Complaint.query.filter_by(ticket_id=candidate).first():
            return candidate
    # Fallback using microsecond entropy (practically unreachable)
    return f"RIT-{year}-{secrets.token_hex(5).upper()}"


def log_complaint_update(
    complaint: Complaint,
    actor: User | None,
    action: str,
    remarks: str,
    old_status: str | None = None,
    new_status: str | None = None,
) -> ComplaintUpdate:
    """Append an audit history record to a complaint."""
    entry = ComplaintUpdate(
        complaint_id=complaint.id,
        updated_by_id=actor.id if actor else None,
        action=action,
        old_status=old_status,
        new_status=new_status,
        remarks=remarks.strip(),
    )
    db.session.add(entry)
    return entry


def create_complaint(
    user: User,
    title: str,
    description: str,
    category: str,
    priority: str,
    location: str | None = None,
) -> Complaint:
    """Create a new complaint and log its initial submission event."""
    complaint = Complaint(
        ticket_id=generate_ticket_id(),
        title=title.strip(),
        description=description.strip(),
        category=category,
        priority=priority,
        status="Pending",
        location=location.strip() if location else None,
        user_id=user.id,
    )
    db.session.add(complaint)
    db.session.flush()  # Assign complaint.id before writing history entry

    log_complaint_update(
        complaint=complaint,
        actor=user,
        action="Submitted",
        old_status=None,
        new_status="Pending",
        remarks=f"Complaint submitted under {category} ({priority} priority).",
    )
    db.session.commit()
    return complaint


def apply_admin_update(
    complaint: Complaint,
    admin_user: User,
    new_status: str,
    staff_id: int | None,
    admin_remarks: str | None,
) -> list[str]:
    """Apply staff assignment, status update, and admin remarks atomically.

    Returns a list of human-readable change descriptions for flash feedback.
    """
    changes: list[str] = []
    old_status = complaint.status
    old_staff_id = complaint.assigned_staff_id
    cleaned_remarks = (admin_remarks or "").strip()

    # Handle staff assignment change
    if staff_id and staff_id != old_staff_id:
        staff_member = db.session.get(Staff, staff_id)
        if staff_member:
            complaint.assigned_staff_id = staff_member.id
            note = (
                f"Assigned to {staff_member.user.full_name} "
                f"({staff_member.employee_code} - {staff_member.specialization})."
            )
            if cleaned_remarks:
                note = f"{note} Note: {cleaned_remarks}"
            log_complaint_update(
                complaint=complaint,
                actor=admin_user,
                action="Assigned",
                old_status=old_status,
                new_status=new_status,
                remarks=note,
            )
            changes.append(f"assigned to {staff_member.user.full_name}")
            # Automatically advance Pending -> In Progress when assigning if unchanged
            if old_status == "Pending" and new_status == "Pending":
                new_status = "In Progress"
    elif not staff_id and old_staff_id is not None:
        complaint.assigned_staff_id = None
        log_complaint_update(
            complaint=complaint,
            actor=admin_user,
            action="Unassigned",
            old_status=old_status,
            new_status=new_status,
            remarks=cleaned_remarks or "Staff assignment removed by administrator.",
        )
        changes.append("unassigned staff")

    # Handle status transition
    if new_status != old_status:
        complaint.status = new_status
        if new_status == "Resolved":
            complaint.resolved_at = utcnow()
            action = "Resolved"
        elif new_status == "Rejected":
            complaint.resolved_at = None
            action = "Rejected"
        else:
            complaint.resolved_at = None
            action = "Status Changed"

        remark_text = cleaned_remarks or f"Status changed from {old_status} to {new_status}."
        log_complaint_update(
            complaint=complaint,
            actor=admin_user,
            action=action,
            old_status=old_status,
            new_status=new_status,
            remarks=remark_text,
        )
        changes.append(f"status updated to {new_status}")

    # Persist admin remarks even if neither status nor assignee changed
    if cleaned_remarks and cleaned_remarks != (complaint.admin_remarks or "").strip():
        complaint.admin_remarks = cleaned_remarks
        if not changes:
            log_complaint_update(
                complaint=complaint,
                actor=admin_user,
                action="Admin Remark",
                old_status=complaint.status,
                new_status=complaint.status,
                remarks=cleaned_remarks,
            )
            changes.append("administrative remark added")

    complaint.updated_at = utcnow()
    db.session.commit()
    return changes


def apply_staff_update(
    complaint: Complaint,
    staff_user: User,
    new_status: str,
    remarks: str,
) -> None:
    """Allow assigned staff member to update progress or resolve a complaint."""
    if new_status not in ALLOWED_STAFF_STATUSES:
        raise ValueError("Staff members may only set status to In Progress or Resolved.")

    old_status = complaint.status
    complaint.status = new_status
    if new_status == "Resolved":
        complaint.resolved_at = utcnow()
        action = "Resolved"
    else:
        complaint.resolved_at = None
        action = "Work Remark" if old_status == new_status else "Status Changed"

    log_complaint_update(
        complaint=complaint,
        actor=staff_user,
        action=action,
        old_status=old_status,
        new_status=new_status,
        remarks=remarks,
    )
    complaint.updated_at = utcnow()
    db.session.commit()


def filter_complaints_query(
    query,
    search: str = "",
    category: str = "",
    priority: str = "",
    status: str = "",
):
    """Apply reusable search and filter predicates to a Complaint SQLAlchemy query."""
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Complaint.ticket_id.ilike(term),
                Complaint.title.ilike(term),
                Complaint.description.ilike(term),
                Complaint.location.ilike(term),
            )
        )
    if category:
        query = query.filter(Complaint.category == category)
    if priority:
        query = query.filter(Complaint.priority == priority)
    if status:
        query = query.filter(Complaint.status == status)
    return query
