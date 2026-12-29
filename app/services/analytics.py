"""Database-backed analytics helpers feeding KPI cards and Chart.js endpoints."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import func

from app.extensions import db
from app.models import (
    CATEGORIES,
    PRIORITIES,
    STATUSES,
    Complaint,
    ComplaintFeedback,
    Staff,
    User,
    ensure_utc,
)


def _last_six_months() -> list[tuple[int, int, str]]:
    """Return ordered list of (year, month, label) covering the last 6 months."""
    now = datetime.now(timezone.utc)
    months: list[tuple[int, int, str]] = []
    year, month = now.year, now.month
    for _ in range(6):
        label = datetime(year, month, 1, tzinfo=timezone.utc).strftime("%b %Y")
        months.append((year, month, label))
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    months.reverse()
    return months


def get_status_counts(user_id: int | None = None, staff_id: int | None = None) -> dict:
    """Compute real KPI counts optionally scoped to a single user or staff member."""
    query = Complaint.query
    if user_id is not None:
        query = query.filter(Complaint.user_id == user_id)
    if staff_id is not None:
        query = query.filter(Complaint.assigned_staff_id == staff_id)

    all_rows = query.all()
    counts = {status: 0 for status in STATUSES}
    overdue = 0
    escalated = 0
    high_priority_open = 0

    for c in all_rows:
        if c.status in counts:
            counts[c.status] += 1
        if c.is_overdue:
            overdue += 1
        if c.is_escalated and c.status in ("Pending", "In Progress"):
            escalated += 1
        if c.priority == "High" and c.status in ("Pending", "In Progress"):
            high_priority_open += 1

    total = sum(counts.values())
    resolution_rate = round((counts["Resolved"] / total) * 100, 1) if total > 0 else 0.0
    return {
        "total": total,
        "pending": counts["Pending"],
        "in_progress": counts["In Progress"],
        "resolved": counts["Resolved"],
        "rejected": counts["Rejected"],
        "overdue": overdue,
        "escalated": escalated,
        "high_priority_open": high_priority_open,
        "resolution_rate": resolution_rate,
    }


def get_staff_analytics(staff_id: int) -> dict:
    """Compute performance overview metrics scoped strictly to one staff member."""
    kpis = get_status_counts(staff_id=staff_id)
    assigned_tickets = Complaint.query.filter_by(assigned_staff_id=staff_id).all()

    durations = [c.resolution_hours for c in assigned_tickets if c.status == "Resolved" and c.resolution_hours is not None]
    avg_hours = round(sum(durations) / len(durations), 1) if durations else 0.0

    ratings = [c.feedback.rating for c in assigned_tickets if c.feedback is not None]
    avg_rating = round(sum(ratings) / len(ratings), 1) if ratings else 0.0

    return {
        **kpis,
        "avg_resolution_hours": avg_hours,
        "avg_rating": avg_rating,
        "total_ratings": len(ratings),
    }


def get_admin_analytics() -> dict:
    """Build complete analytics payload directly from PostgreSQL/SQLAlchemy rows."""
    kpis = get_status_counts()

    total_users = User.query.filter_by(role="user").count()
    total_staff = Staff.query.count()

    # Complaints by category
    cat_rows = (
        db.session.query(Complaint.category, func.count(Complaint.id))
        .group_by(Complaint.category)
        .all()
    )
    by_category = {cat: 0 for cat in CATEGORIES}
    for cat, cnt in cat_rows:
        if cat in by_category:
            by_category[cat] = int(cnt)

    # Complaints by priority
    pri_rows = (
        db.session.query(Complaint.priority, func.count(Complaint.id))
        .group_by(Complaint.priority)
        .all()
    )
    by_priority = {pri: 0 for pri in PRIORITIES}
    for pri, cnt in pri_rows:
        if pri in by_priority:
            by_priority[pri] = int(cnt)

    # Monthly complaint trends
    month_slots = _last_six_months()
    first_year, first_month, _ = month_slots[0]
    cutoff = datetime(first_year, first_month, 1, tzinfo=timezone.utc)
    recent_complaints = (
        db.session.query(Complaint.created_at, Complaint.status, Complaint.resolved_at)
        .filter(Complaint.created_at >= cutoff)
        .all()
    )

    monthly_submitted: dict[tuple[int, int], int] = defaultdict(int)
    monthly_resolved: dict[tuple[int, int], int] = defaultdict(int)
    for created_at, status, resolved_at in recent_complaints:
        created = ensure_utc(created_at)
        resolved = ensure_utc(resolved_at)
        if created:
            monthly_submitted[(created.year, created.month)] += 1
        if status == "Resolved" and resolved:
            monthly_resolved[(resolved.year, resolved.month)] += 1

    # Average resolution time (hours)
    resolved_rows = Complaint.query.filter(
        Complaint.status == "Resolved",
        Complaint.resolved_at.isnot(None),
    ).all()
    durations = [c.resolution_hours for c in resolved_rows if c.resolution_hours is not None]
    avg_resolution_hours = round(sum(durations) / len(durations), 1) if durations else 0.0

    # Satisfaction rating average
    fb_rows = db.session.query(ComplaintFeedback.rating).all()
    rating_values = [r[0] for r in fb_rows]
    avg_rating = round(sum(rating_values) / len(rating_values), 1) if rating_values else 0.0

    # Staff workload & resolution leaderboard
    staff_members = Staff.query.join(User).order_by(User.full_name.asc()).all()
    staff_stats = []
    for member in staff_members:
        tickets = member.assigned_complaints
        assigned = len(tickets)
        resolved = sum(1 for c in tickets if c.status == "Resolved")
        active = sum(1 for c in tickets if c.status == "In Progress")
        overdue = sum(1 for c in tickets if c.is_overdue)
        member_ratings = [c.feedback.rating for c in tickets if c.feedback is not None]
        member_avg_rating = (
            round(sum(member_ratings) / len(member_ratings), 1) if member_ratings else 0.0
        )
        rate = round((resolved / assigned) * 100, 1) if assigned > 0 else 0.0
        staff_stats.append(
            {
                "name": member.user.full_name,
                "employee_code": member.employee_code,
                "specialization": member.specialization,
                "assigned": assigned,
                "active": active,
                "overdue": overdue,
                "resolved": resolved,
                "avg_rating": member_avg_rating,
                "rate": rate,
            }
        )

    thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)
    last_30_days = Complaint.query.filter(Complaint.created_at >= thirty_days_ago).count()

    return {
        "kpis": {
            **kpis,
            "total_users": total_users,
            "total_staff": total_staff,
            "avg_resolution_hours": avg_resolution_hours,
            "avg_rating": avg_rating,
            "total_feedback": len(rating_values),
            "last_30_days": last_30_days,
        },
        "status_distribution": {
            "labels": ["Pending", "In Progress", "Resolved", "Rejected"],
            "values": [
                kpis["pending"],
                kpis["in_progress"],
                kpis["resolved"],
                kpis["rejected"],
            ],
        },
        "by_category": {
            "labels": list(by_category.keys()),
            "values": list(by_category.values()),
        },
        "by_priority": {
            "labels": list(by_priority.keys()),
            "values": list(by_priority.values()),
        },
        "monthly_trends": {
            "labels": [label for _, _, label in month_slots],
            "submitted": [monthly_submitted[(y, m)] for y, m, _ in month_slots],
            "resolved": [monthly_resolved[(y, m)] for y, m, _ in month_slots],
        },
        "staff_performance": staff_stats,
    }
