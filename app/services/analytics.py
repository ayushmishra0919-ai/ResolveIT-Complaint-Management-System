"""Database-backed analytics helpers feeding KPI cards and Chart.js endpoints."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import func

from app.extensions import db
from app.models import CATEGORIES, PRIORITIES, STATUSES, Complaint, Staff, User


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
    query = db.session.query(Complaint.status, func.count(Complaint.id))
    if user_id is not None:
        query = query.filter(Complaint.user_id == user_id)
    if staff_id is not None:
        query = query.filter(Complaint.assigned_staff_id == staff_id)

    rows = query.group_by(Complaint.status).all()
    counts = {status: 0 for status in STATUSES}
    for status, cnt in rows:
        if status in counts:
            counts[status] = int(cnt)

    total = sum(counts.values())
    resolution_rate = round((counts["Resolved"] / total) * 100, 1) if total > 0 else 0.0
    return {
        "total": total,
        "pending": counts["Pending"],
        "in_progress": counts["In Progress"],
        "resolved": counts["Resolved"],
        "rejected": counts["Rejected"],
        "resolution_rate": resolution_rate,
    }


def get_admin_analytics() -> dict:
    """Build complete analytics payload directly from PostgreSQL/SQLAlchemy rows."""
    kpis = get_status_counts()

    # Additional system totals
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

    # Monthly complaint trends (computed in Python so it is portable across Postgres & SQLite)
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
        if created_at:
            monthly_submitted[(created_at.year, created_at.month)] += 1
        if status == "Resolved" and resolved_at:
            monthly_resolved[(resolved_at.year, resolved_at.month)] += 1

    # Average resolution time (hours) across resolved tickets
    resolved_rows = Complaint.query.filter(
        Complaint.status == "Resolved",
        Complaint.resolved_at.isnot(None),
    ).all()
    durations = [c.resolution_hours for c in resolved_rows if c.resolution_hours is not None]
    avg_resolution_hours = round(sum(durations) / len(durations), 1) if durations else 0.0

    # Staff workload & resolution leaderboard
    staff_members = Staff.query.join(User).order_by(User.full_name.asc()).all()
    staff_stats = []
    for member in staff_members:
        assigned = len(member.assigned_complaints)
        resolved = sum(1 for c in member.assigned_complaints if c.status == "Resolved")
        active = sum(1 for c in member.assigned_complaints if c.status == "In Progress")
        rate = round((resolved / assigned) * 100, 1) if assigned > 0 else 0.0
        staff_stats.append(
            {
                "name": member.user.full_name,
                "employee_code": member.employee_code,
                "specialization": member.specialization,
                "assigned": assigned,
                "active": active,
                "resolved": resolved,
                "rate": rate,
            }
        )

    # Recent 30-day activity count
    thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)
    last_30_days = Complaint.query.filter(Complaint.created_at >= thirty_days_ago).count()

    return {
        "kpis": {
            **kpis,
            "total_users": total_users,
            "total_staff": total_staff,
            "avg_resolution_hours": avg_resolution_hours,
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
