"""Staff dashboard and assigned-complaint resolution routes."""

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.decorators import staff_required
from app.extensions import db
from app.forms import ComplaintCommentForm, StaffComplaintUpdateForm
from app.models import CATEGORIES, PRIORITIES, STATUSES, Complaint
from app.services.analytics import get_staff_analytics
from app.services.complaints import apply_staff_update, filter_complaints_query

staff_bp = Blueprint("staff", __name__, url_prefix="/staff")


def _require_staff_profile():
    if not current_user.staff_profile:
        abort(403)
    return current_user.staff_profile


@staff_bp.route("/dashboard")
@staff_required
def dashboard():
    staff_profile = _require_staff_profile()
    stats = get_staff_analytics(staff_profile.id)
    assigned_complaints = (
        Complaint.query.filter_by(assigned_staff_id=staff_profile.id)
        .order_by(Complaint.is_escalated.desc(), Complaint.updated_at.desc())
        .limit(8)
        .all()
    )
    high_priority_tickets = (
        Complaint.query.filter_by(assigned_staff_id=staff_profile.id, priority="High")
        .filter(Complaint.status.in_(("Pending", "In Progress")))
        .order_by(Complaint.due_at.asc(), Complaint.created_at.asc())
        .limit(5)
        .all()
    )
    return render_template(
        "staff/dashboard.html",
        staff_profile=staff_profile,
        stats=stats,
        assigned_complaints=assigned_complaints,
        high_priority_tickets=high_priority_tickets,
    )


@staff_bp.route("/complaints")
@staff_required
def complaints():
    staff_profile = _require_staff_profile()
    search = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    priority = request.args.get("priority", "").strip()
    status = request.args.get("status", "").strip()
    flag = request.args.get("flag", "").strip()
    sort = request.args.get("sort", "updated").strip()
    page = request.args.get("page", 1, type=int)

    query = Complaint.query.filter_by(assigned_staff_id=staff_profile.id)
    query = filter_complaints_query(
        query,
        search=search,
        category=category,
        priority=priority,
        status=status,
        flag=flag,
        sort=sort,
    )
    pagination = query.paginate(
        page=page,
        per_page=current_app.config["ITEMS_PER_PAGE"],
        error_out=False,
    )
    return render_template(
        "staff/complaints.html",
        staff_profile=staff_profile,
        complaints=pagination.items,
        pagination=pagination,
        categories=CATEGORIES,
        priorities=PRIORITIES,
        statuses=STATUSES,
        filters={
            "q": search,
            "category": category,
            "priority": priority,
            "status": status,
            "flag": flag,
            "sort": sort,
        },
    )


@staff_bp.route("/complaints/<int:complaint_id>", methods=["GET", "POST"])
@staff_required
def complaint_detail(complaint_id: int):
    staff_profile = _require_staff_profile()
    complaint = db.session.get(Complaint, complaint_id)
    if not complaint:
        abort(404)
    if complaint.assigned_staff_id != staff_profile.id:
        abort(403)

    form = StaffComplaintUpdateForm()
    if request.method == "GET":
        form.status.data = (
            complaint.status if complaint.status in ("In Progress", "Resolved") else "In Progress"
        )

    if form.validate_on_submit():
        if complaint.status == "Rejected":
            flash("Rejected complaints cannot be modified by staff.", "warning")
            return redirect(url_for("staff.complaint_detail", complaint_id=complaint.id))

        apply_staff_update(
            complaint=complaint,
            staff_user=current_user,
            new_status=form.status.data,
            remarks=form.remarks.data,
        )
        flash(f"Update saved for {complaint.ticket_id}.", "success")
        return redirect(url_for("staff.complaint_detail", complaint_id=complaint.id))

    return render_template(
        "staff/complaint_detail.html",
        staff_profile=staff_profile,
        complaint=complaint,
        form=form,
        visible_comments=complaint.comments,
        comment_form=ComplaintCommentForm(),
    )
