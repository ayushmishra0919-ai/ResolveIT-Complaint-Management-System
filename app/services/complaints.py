"""Complaint lifecycle business logic, audit logging, and notification triggers."""

import secrets
from datetime import datetime, timedelta, timezone

from flask import current_app
from sqlalchemy import case, or_

from app.extensions import db
from app.models import (
    ALLOWED_STAFF_STATUSES,
    DEFAULT_SLA_HOURS,
    Complaint,
    ComplaintComment,
    ComplaintFeedback,
    ComplaintUpdate,
    Staff,
    User,
    utcnow,
)
from app.services.notifications import (
    notify_admins,
    notify_ticket_participants,
    notify_user,
)


def compute_due_at(priority: str, created_at: datetime | None = None) -> datetime:
    base = created_at or utcnow()
    sla_map = current_app.config.get("SLA_HOURS", DEFAULT_SLA_HOURS)
    hours = int(sla_map.get(priority, 72))
    return base + timedelta(hours=hours)


def generate_ticket_id() -> str:
    """Generate a unique human-readable ticket ID such as RIT-2026-A3F9C2."""
    year = datetime.now(timezone.utc).year
    for _ in range(25):
        suffix = secrets.token_hex(3).upper()
        candidate = f"RIT-{year}-{suffix}"
        if not Complaint.query.filter_by(ticket_id=candidate).first():
            return candidate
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
    """Create a new complaint, stamp its SLA target, log submission, and notify admins."""
    now = utcnow()
    complaint = Complaint(
        ticket_id=generate_ticket_id(),
        title=title.strip(),
        description=description.strip(),
        category=category,
        priority=priority,
        status="Pending",
        location=location.strip() if location else None,
        user_id=user.id,
        due_at=compute_due_at(priority, now),
        created_at=now,
        updated_at=now,
    )
    db.session.add(complaint)
    db.session.flush()

    log_complaint_update(
        complaint=complaint,
        actor=user,
        action="Submitted",
        old_status=None,
        new_status="Pending",
        remarks=f"Complaint submitted under {category} ({priority} priority).",
    )
    notify_admins(
        title=f"New {priority}-Priority Complaint",
        message=f"{user.full_name} submitted {complaint.ticket_id}: {complaint.title}",
        category="submission",
        complaint_id=complaint.id,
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
    """Apply staff assignment, status update, and admin remarks atomically."""
    changes: list[str] = []
    old_status = complaint.status
    old_staff_id = complaint.assigned_staff_id
    cleaned_remarks = (admin_remarks or "").strip()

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
            notify_user(
                user_id=staff_member.user_id,
                title=f"New Ticket Assigned: {complaint.ticket_id}",
                message=f"You have been assigned '{complaint.title}' ({complaint.priority} priority).",
                category="assignment",
                complaint_id=complaint.id,
            )
            notify_user(
                user_id=complaint.user_id,
                title=f"Staff Assigned to {complaint.ticket_id}",
                message=f"{staff_member.user.full_name} has been assigned to resolve your complaint.",
                category="assignment",
                complaint_id=complaint.id,
            )
            changes.append(f"assigned to {staff_member.user.full_name}")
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

    if new_status != old_status:
        complaint.status = new_status
        if new_status == "Resolved":
            complaint.resolved_at = utcnow()
            complaint.is_escalated = False
            action = "Resolved"
            note_cat = "resolution"
        elif new_status == "Rejected":
            complaint.resolved_at = None
            complaint.is_escalated = False
            action = "Rejected"
            note_cat = "status"
        else:
            complaint.resolved_at = None
            action = "Status Changed"
            note_cat = "status"

        remark_text = cleaned_remarks or f"Status changed from {old_status} to {new_status}."
        log_complaint_update(
            complaint=complaint,
            actor=admin_user,
            action=action,
            old_status=old_status,
            new_status=new_status,
            remarks=remark_text,
        )
        notify_ticket_participants(
            complaint=complaint,
            title=f"{complaint.ticket_id} Marked {new_status}",
            message=remark_text,
            category=note_cat,
            actor_id=admin_user.id,
        )
        changes.append(f"status updated to {new_status}")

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
            notify_ticket_participants(
                complaint=complaint,
                title=f"Admin Remark on {complaint.ticket_id}",
                message=cleaned_remarks,
                category="remark",
                actor_id=admin_user.id,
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
        complaint.is_escalated = False
        action = "Resolved"
        note_cat = "resolution"
        title = f"{complaint.ticket_id} Resolved"
    else:
        complaint.resolved_at = None
        action = "Work Remark" if old_status == new_status else "Status Changed"
        note_cat = "status"
        title = f"Progress Update on {complaint.ticket_id}"

    log_complaint_update(
        complaint=complaint,
        actor=staff_user,
        action=action,
        old_status=old_status,
        new_status=new_status,
        remarks=remarks,
    )
    notify_ticket_participants(
        complaint=complaint,
        title=title,
        message=remarks,
        category=note_cat,
        actor_id=staff_user.id,
        include_admins=(new_status == "Resolved"),
    )
    complaint.updated_at = utcnow()
    db.session.commit()


def escalate_complaint(complaint: Complaint, actor: User, reason: str) -> None:
    """Escalate an open ticket for urgent administrative attention."""
    if complaint.status not in ("Pending", "In Progress"):
        raise ValueError("Only pending or in-progress complaints can be escalated.")

    now = utcnow()
    complaint.is_escalated = True
    complaint.escalated_at = now
    complaint.escalation_reason = reason.strip()
    complaint.priority = "High"
    complaint.updated_at = now

    log_complaint_update(
        complaint=complaint,
        actor=actor,
        action="Escalated",
        old_status=complaint.status,
        new_status=complaint.status,
        remarks=f"Escalated to High priority: {reason.strip()}",
    )
    notify_ticket_participants(
        complaint=complaint,
        title=f"ESCALATED: {complaint.ticket_id}",
        message=f"{actor.full_name} escalated this ticket: {reason.strip()}",
        category="escalation",
        actor_id=actor.id,
        include_admins=True,
    )
    db.session.commit()


def reopen_complaint(complaint: Complaint, actor: User, reason: str) -> None:
    """Reopen a resolved or rejected complaint for further investigation."""
    if complaint.status not in ("Resolved", "Rejected"):
        raise ValueError("Only resolved or rejected complaints can be reopened.")

    old_status = complaint.status
    now = utcnow()
    complaint.status = "In Progress" if complaint.assigned_staff_id else "Pending"
    complaint.resolved_at = None
    complaint.reopened_count = (complaint.reopened_count or 0) + 1
    complaint.due_at = compute_due_at(complaint.priority, now)
    complaint.updated_at = now

    log_complaint_update(
        complaint=complaint,
        actor=actor,
        action="Reopened",
        old_status=old_status,
        new_status=complaint.status,
        remarks=f"Reopened (#{complaint.reopened_count}): {reason.strip()}",
    )
    notify_ticket_participants(
        complaint=complaint,
        title=f"Ticket Reopened: {complaint.ticket_id}",
        message=f"{actor.full_name} reopened this complaint: {reason.strip()}",
        category="status",
        actor_id=actor.id,
        include_admins=True,
    )
    db.session.commit()


def add_comment(
    complaint: Complaint,
    author: User,
    body: str,
    is_internal: bool = False,
) -> ComplaintComment:
    """Post a message to the complaint's communication thread."""
    # Only admins and staff can post internal-only notes
    internal_flag = bool(is_internal) and author.role in ("admin", "staff")
    comment = ComplaintComment(
        complaint_id=complaint.id,
        author_id=author.id,
        body=body.strip(),
        is_internal=internal_flag,
    )
    db.session.add(comment)
    complaint.updated_at = utcnow()

    if internal_flag:
        if complaint.assigned_staff and complaint.assigned_staff.user_id != author.id:
            notify_user(
                complaint.assigned_staff.user_id,
                f"Internal Note on {complaint.ticket_id}",
                body.strip()[:140],
                category="comment",
                complaint_id=complaint.id,
            )
        notify_admins(
            f"Internal Note on {complaint.ticket_id}",
            f"{author.full_name}: {body.strip()[:140]}",
            category="comment",
            complaint_id=complaint.id,
            exclude_user_id=author.id,
        )
    else:
        notify_ticket_participants(
            complaint=complaint,
            title=f"New Comment on {complaint.ticket_id}",
            message=f"{author.full_name}: {body.strip()[:140]}",
            category="comment",
            actor_id=author.id,
            include_admins=(author.role != "admin"),
        )
    db.session.commit()
    return comment


def submit_feedback(
    complaint: Complaint,
    user: User,
    rating: int,
    comment: str | None = None,
) -> ComplaintFeedback:
    """Save or update post-resolution star rating and feedback from the submitter."""
    if complaint.status != "Resolved":
        raise ValueError("Feedback can only be submitted after a complaint is resolved.")

    existing = ComplaintFeedback.query.filter_by(complaint_id=complaint.id).first()
    if existing:
        existing.rating = rating
        existing.comment = (comment or "").strip() or None
        fb = existing
    else:
        fb = ComplaintFeedback(
            complaint_id=complaint.id,
            user_id=user.id,
            rating=rating,
            comment=(comment or "").strip() or None,
        )
        db.session.add(fb)

    log_complaint_update(
        complaint=complaint,
        actor=user,
        action="Feedback",
        old_status=complaint.status,
        new_status=complaint.status,
        remarks=f"Rated {rating}/5 stars" + (f" — {(comment or '').strip()}" if (comment or "").strip() else "."),
    )
    notify_ticket_participants(
        complaint=complaint,
        title=f"Feedback Received: {complaint.ticket_id}",
        message=f"{user.full_name} rated resolution {rating}/5 stars.",
        category="feedback",
        actor_id=user.id,
        include_admins=True,
    )
    db.session.commit()
    return fb


def filter_complaints_query(
    query,
    search: str = "",
    category: str = "",
    priority: str = "",
    status: str = "",
    flag: str = "",
    sort: str = "newest",
):
    """Apply reusable search, filter, SLA flag, and sorting to a Complaint query."""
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
    if flag == "escalated":
        query = query.filter(Complaint.is_escalated.is_(True))
    elif flag == "overdue":
        now = utcnow()
        query = query.filter(
            Complaint.status.in_(("Pending", "In Progress")),
            Complaint.due_at.isnot(None),
            Complaint.due_at < now,
        )

    priority_rank = case(
        (Complaint.priority == "High", 3),
        (Complaint.priority == "Medium", 2),
        (Complaint.priority == "Low", 1),
        else_=0,
    )
    if sort == "oldest":
        query = query.order_by(Complaint.created_at.asc())
    elif sort == "priority_high":
        query = query.order_by(priority_rank.desc(), Complaint.created_at.desc())
    elif sort == "priority_low":
        query = query.order_by(priority_rank.asc(), Complaint.created_at.desc())
    elif sort == "updated":
        query = query.order_by(Complaint.updated_at.desc())
    elif sort == "due_soon":
        query = query.order_by(Complaint.due_at.asc(), Complaint.created_at.asc())
    else:
        query = query.order_by(Complaint.created_at.desc())
    return query
