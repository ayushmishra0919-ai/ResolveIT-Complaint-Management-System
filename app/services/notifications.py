"""In-app notification helpers."""

from app.extensions import db
from app.models import Complaint, Notification, User


def notify_user(
    user_id: int | None,
    title: str,
    message: str,
    category: str = "status",
    complaint_id: int | None = None,
    commit: bool = False,
) -> Notification | None:
    """Queue an in-app notification for a single user."""
    if not user_id:
        return None
    note = Notification(
        user_id=user_id,
        complaint_id=complaint_id,
        title=title[:140],
        message=message.strip(),
        category=category[:40],
        is_read=False,
    )
    db.session.add(note)
    if commit:
        db.session.commit()
    return note


def notify_admins(
    title: str,
    message: str,
    category: str = "submission",
    complaint_id: int | None = None,
    exclude_user_id: int | None = None,
) -> None:
    """Send an in-app notification to every active administrator."""
    admins = User.query.filter_by(role="admin", is_active_account=True).all()
    for admin in admins:
        if exclude_user_id and admin.id == exclude_user_id:
            continue
        notify_user(admin.id, title, message, category=category, complaint_id=complaint_id)


def notify_ticket_participants(
    complaint: Complaint,
    title: str,
    message: str,
    category: str,
    actor_id: int | None = None,
    include_admins: bool = False,
) -> None:
    """Notify ticket owner and assigned staff (excluding the actor who made the change)."""
    targets: set[int] = set()
    if complaint.user_id and complaint.user_id != actor_id:
        targets.add(complaint.user_id)
    if complaint.assigned_staff and complaint.assigned_staff.user_id != actor_id:
        targets.add(complaint.assigned_staff.user_id)
    for uid in targets:
        notify_user(uid, title, message, category=category, complaint_id=complaint.id)
    if include_admins:
        notify_admins(
            title,
            message,
            category=category,
            complaint_id=complaint.id,
            exclude_user_id=actor_id,
        )


def get_unread_count(user_id: int) -> int:
    return Notification.query.filter_by(user_id=user_id, is_read=False).count()


def get_recent_notifications(user_id: int, limit: int = 8) -> list[Notification]:
    return (
        Notification.query.filter_by(user_id=user_id)
        .order_by(Notification.created_at.desc())
        .limit(limit)
        .all()
    )
