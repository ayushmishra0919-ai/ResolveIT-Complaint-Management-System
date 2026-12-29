"""Administrator dashboard, complaint triage, staff management, and analytics API."""

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user

from app.decorators import admin_required
from app.extensions import db
from app.forms import AdminComplaintUpdateForm, ComplaintCommentForm, StaffCreateForm
from app.models import CATEGORIES, PRIORITIES, STATUSES, Complaint, Staff, User
from app.services.analytics import get_admin_analytics
from app.services.complaints import apply_admin_update, filter_complaints_query

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@admin_required
def dashboard():
    analytics = get_admin_analytics()
    recent_complaints = (
        Complaint.query.order_by(Complaint.is_escalated.desc(), Complaint.created_at.desc())
        .limit(8)
        .all()
    )
    return render_template(
        "admin/dashboard.html",
        stats=analytics["kpis"],
        analytics=analytics,
        recent_complaints=recent_complaints,
    )


@admin_bp.route("/analytics")
@admin_required
def analytics_page():
    analytics = get_admin_analytics()
    return render_template("admin/analytics.html", analytics=analytics)


@admin_bp.route("/api/analytics")
@admin_required
def analytics_api():
    """JSON endpoint consumed by Chart.js to render live database statistics."""
    return jsonify(get_admin_analytics()), 200


@admin_bp.route("/complaints")
@admin_required
def complaints():
    search = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    priority = request.args.get("priority", "").strip()
    status = request.args.get("status", "").strip()
    assigned = request.args.get("assigned", "").strip()
    flag = request.args.get("flag", "").strip()
    sort = request.args.get("sort", "newest").strip()
    page = request.args.get("page", 1, type=int)

    query = Complaint.query
    if assigned == "unassigned":
        query = query.filter(Complaint.assigned_staff_id.is_(None))
    elif assigned.isdigit():
        query = query.filter(Complaint.assigned_staff_id == int(assigned))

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
    staff_members = Staff.query.join(User).order_by(User.full_name.asc()).all()
    return render_template(
        "admin/complaints.html",
        complaints=pagination.items,
        pagination=pagination,
        categories=CATEGORIES,
        priorities=PRIORITIES,
        statuses=STATUSES,
        staff_members=staff_members,
        filters={
            "q": search,
            "category": category,
            "priority": priority,
            "status": status,
            "assigned": assigned,
            "flag": flag,
            "sort": sort,
        },
    )


@admin_bp.route("/complaints/<int:complaint_id>", methods=["GET", "POST"])
@admin_required
def complaint_detail(complaint_id: int):
    complaint = db.session.get(Complaint, complaint_id)
    if not complaint:
        abort(404)

    staff_members = Staff.query.join(User).order_by(User.full_name.asc()).all()
    form = AdminComplaintUpdateForm()
    form.assigned_staff_id.choices = [(0, "— Unassigned —")] + [
        (s.id, f"{s.user.full_name} ({s.specialization})") for s in staff_members
    ]

    if request.method == "GET":
        form.assigned_staff_id.data = complaint.assigned_staff_id or 0
        form.status.data = complaint.status
        form.admin_remarks.data = complaint.admin_remarks or ""

    if form.validate_on_submit():
        selected_staff_id = form.assigned_staff_id.data or None
        if selected_staff_id == 0:
            selected_staff_id = None

        changes = apply_admin_update(
            complaint=complaint,
            admin_user=current_user,
            new_status=form.status.data,
            staff_id=selected_staff_id,
            admin_remarks=form.admin_remarks.data,
        )
        if changes:
            flash(f"Updated {complaint.ticket_id}: {', '.join(changes)}.", "success")
        else:
            flash("No changes were detected.", "info")
        return redirect(url_for("admin.complaint_detail", complaint_id=complaint.id))

    return render_template(
        "admin/complaint_detail.html",
        complaint=complaint,
        form=form,
        visible_comments=complaint.comments,
        comment_form=ComplaintCommentForm(),
    )


@admin_bp.route("/complaints/<int:complaint_id>/delete", methods=["POST"])
@admin_required
def delete_complaint(complaint_id: int):
    complaint = db.session.get(Complaint, complaint_id)
    if not complaint:
        abort(404)
    ticket_id = complaint.ticket_id
    db.session.delete(complaint)
    db.session.commit()
    flash(f"Complaint {ticket_id} deleted permanently.", "info")
    return redirect(url_for("admin.complaints"))


@admin_bp.route("/users")
@admin_required
def users():
    search = request.args.get("q", "").strip()
    role_filter = request.args.get("role", "").strip()

    query = User.query
    if search:
        term = f"%{search}%"
        query = query.filter(
            (User.full_name.ilike(term))
            | (User.email.ilike(term))
            | (User.department.ilike(term))
        )
    if role_filter in ("user", "staff", "admin"):
        query = query.filter(User.role == role_filter)

    user_list = query.order_by(User.created_at.desc()).all()
    return render_template(
        "admin/users.html",
        users=user_list,
        filters={"q": search, "role": role_filter},
    )


@admin_bp.route("/users/<int:user_id>/toggle-status", methods=["POST"])
@admin_required
def toggle_user_status(user_id: int):
    target = db.session.get(User, user_id)
    if not target:
        abort(404)
    if target.id == current_user.id:
        flash("You cannot deactivate your own administrator account.", "warning")
        return redirect(url_for("admin.users"))

    target.is_active_account = not target.is_active_account
    db.session.commit()
    state = "activated" if target.is_active_account else "deactivated"
    flash(f"Account {target.email} has been {state}.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/staff", methods=["GET", "POST"])
@admin_required
def staff():
    form = StaffCreateForm()
    if form.validate_on_submit():
        code = form.employee_code.data.strip().upper()
        if Staff.query.filter_by(employee_code=code).first():
            flash(f"Employee code {code} is already assigned.", "danger")
        else:
            user = User(
                full_name=form.full_name.data.strip(),
                email=form.email.data.strip().lower(),
                role="staff",
                department=form.department.data.strip(),
                phone=(form.phone.data or "").strip() or None,
            )
            user.set_password(form.password.data)
            db.session.add(user)
            db.session.flush()

            member = Staff(
                user_id=user.id,
                employee_code=code,
                specialization=form.specialization.data,
                department=form.department.data.strip(),
                is_available=True,
            )
            db.session.add(member)
            db.session.commit()
            flash(f"Staff member {user.full_name} ({code}) added successfully.", "success")
            return redirect(url_for("admin.staff"))

    staff_members = Staff.query.join(User).order_by(User.full_name.asc()).all()
    return render_template("admin/staff.html", staff_members=staff_members, form=form)


@admin_bp.route("/staff/<int:staff_id>/toggle-availability", methods=["POST"])
@admin_required
def toggle_staff_availability(staff_id: int):
    member = db.session.get(Staff, staff_id)
    if not member:
        abort(404)
    member.is_available = not member.is_available
    db.session.commit()
    status_label = "available" if member.is_available else "unavailable"
    flash(f"{member.user.full_name} is now marked {status_label}.", "info")
    return redirect(url_for("admin.staff"))
