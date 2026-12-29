"""Tests verifying Chart.js analytics API computes real numbers from the database."""

from app.models import utcnow
from tests.conftest import login_as


def test_analytics_api_matches_real_database_counts(client, db, make_user, make_staff, make_complaint):
    admin = make_user(email="analytics_admin@example.com", role="admin")
    u1 = make_user(email="analytics_u1@example.com")
    staff = make_staff(email="analytics_s1@example.com", employee_code="EMP-A1")

    c1 = make_complaint(user=u1, category="Electricity", priority="High")
    c2 = make_complaint(user=u1, category="Electricity", priority="Medium")
    c3 = make_complaint(user=u1, category="Internet/Wi-Fi", priority="Low")
    c4 = make_complaint(user=u1, category="Other", priority="High")

    c1.status = "Resolved"
    c1.assigned_staff = staff
    c1.resolved_at = utcnow()
    c2.status = "In Progress"
    c2.assigned_staff = staff
    c4.status = "Rejected"
    db.session.commit()

    login_as(client, admin.email)
    res = client.get("/admin/api/analytics")
    assert res.status_code == 200
    data = res.get_json()

    assert data["kpis"]["total"] == 4
    assert data["kpis"]["pending"] == 1
    assert data["kpis"]["in_progress"] == 1
    assert data["kpis"]["resolved"] == 1
    assert data["kpis"]["rejected"] == 1
    assert data["kpis"]["resolution_rate"] == 25.0
    assert data["kpis"]["total_users"] == 1
    assert data["kpis"]["total_staff"] == 1

    cat_map = dict(zip(data["by_category"]["labels"], data["by_category"]["values"]))
    assert cat_map["Electricity"] == 2
    assert cat_map["Internet/Wi-Fi"] == 1
    assert cat_map["Other"] == 1
    assert cat_map["Technical Issue"] == 0

    pri_map = dict(zip(data["by_priority"]["labels"], data["by_priority"]["values"]))
    assert pri_map["High"] == 2
    assert pri_map["Medium"] == 1
    assert pri_map["Low"] == 1

    assert len(data["monthly_trends"]["labels"]) == 6
    assert sum(data["monthly_trends"]["submitted"]) == 4
    assert sum(data["monthly_trends"]["resolved"]) == 1
    assert data["staff_performance"][0]["resolved"] == 1
    assert data["staff_performance"][0]["assigned"] == 2
