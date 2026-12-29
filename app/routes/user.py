"""User dashboard and self-service complaint routes."""

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.decorators import user_required
from app.extensions import db
from app.forms import ComplaintCommentForm, ComplaintFeedbackForm, ComplaintForm
from app.models import CATEGORIES, PRIORITIES, STATUSES, Complaint
from app.services.analytics import get_status_counts
from app.services.complaints import create_complaint, filter_complaints_query, log_complaint_update
from app.services.uploads import save_attachment

user_bp = Blueprint("user", __name__, url_prefix="/user")


@user_bp.route("/dashboard")
@user_required
def dashboard():
    stats = get_status_counts(user_id=current_user.id)
    recent_complaints = (
        Complaint.query.filter_by(user_id=current_user.id)
        .order_by(Complaint.created_at.desc())
        .limit(6)
        .all()
    )
    return render_template(
        "user/dashboard.html",
        stats=stats,
        recent_complaints=recent_complaints,
    )


@user_bp.route("/complaints")
@user_required
def complaints():
    search = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    priority = request.args.get("priority", "").strip()
    status = request.args.get("status", "").strip()
    flag = request.args.get("flag", "").strip()
    sort = request.args.get("sort", "newest").strip()
    page = request.args.get("page", 1, type=int)

    query = Complaint.query.filter_by(user_id=current_user.id)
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
        "user/complaints.html",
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


@user_bp.route("/complaints/new", methods=["GET", "POST"])
@user_required
def submit_complaint():
    form = ComplaintForm()
    if form.validate_on_submit():
        complaint = create_complaint(
            user=current_user,
            title=form.title.data,
            description=form.description.data,
            category=form.category.data,
            priority=form.priority.data,
            location=form.location.data,
        )
        # Optional file/image attachment during submission
        file_obj = request.files.get("attachment")
        if file_obj and file_obj.filename:
            attachment, err = save_attachment(complaint, current_user, file_obj)
            if err:
                flash(f"Complaint created, but attachment was skipped: {err}", "warning")
            else:
                log_complaint_update(
                    complaint=complaint,
                    actor=current_user,
                    action="Attachment Added",
                    old_status=complaint.status,
                    new_status=complaint.status,
                    remarks=f"Attached file: {attachment.original_filename} ({attachment.human_size}).",
                )
                db.session.commit()

        flash(
            f"Complaint submitted successfully! Your ticket ID is {complaint.ticket_id}.",
            "success",
        )
        return redirect(url_for("user.complaint_detail", complaint_id=complaint.id))
    return render_template("user/submit_complaint.html", form=form, is_edit=False)


@user_bp.route("/complaints/<int:complaint_id>")
@user_required
def complaint_detail(complaint_id: int):
    complaint = db.session.get(Complaint, complaint_id)
    if not complaint:
        abort(404)
    if complaint.user_id != current_user.id:
        abort(403)
    visible_comments = [c for c in complaint.comments if not c.is_internal]
    return render_template(
        "user/complaint_detail.html",
        complaint=complaint,
        visible_comments=visible_comments,
        comment_form=ComplaintCommentForm(),
        feedback_form=ComplaintFeedbackForm(obj=complaint.feedback),
    )


@user_bp.route("/complaints/<int:complaint_id>/edit", methods=["GET", "POST"])
@user_required
def edit_complaint(complaint_id: int):
    complaint = db.session.get(Complaint, complaint_id)
    if not complaint:
        abort(404)
    if complaint.user_id != current_user.id:
        abort(403)
    if complaint.status != "Pending":
        flash("Only pending complaints can be edited.", "warning")
        return redirect(url_for("user.complaint_detail", complaint_id=complaint.id))

    form = ComplaintForm(obj=complaint)
    if form.validate_on_submit():
        complaint.title = form.title.data.strip()
        complaint.category = form.category.data
        complaint.priority = form.priority.data
        complaint.location = (form.location.data or "").strip() or None
        complaint.description = form.description.data.strip()
        log_complaint_update(
            complaint=complaint,
            actor=current_user,
            action="Updated",
            old_status=complaint.status,
            new_status=complaint.status,
            remarks="Complaint details updated by submitter.",
        )
        db.session.commit()
        flash("Complaint updated successfully.", "success")
        return redirect(url_for("user.complaint_detail", complaint_id=complaint.id))

    return render_template(
        "user/submit_complaint.html",
        form=form,
        is_edit=True,
        complaint=complaint,
    )


@user_bp.route("/complaints/<int:complaint_id>/delete", methods=["POST"])
@user_required
def delete_complaint(complaint_id: int):
    complaint = db.session.get(Complaint, complaint_id)
    if not complaint:
        abort(404)
    if complaint.user_id != current_user.id:
        abort(403)
    if complaint.status != "Pending":
        flash("Only pending complaints can be withdrawn.", "warning")
        return redirect(url_for("user.complaint_detail", complaint_id=complaint.id))

    ticket_id = complaint.ticket_id
    db.session.delete(complaint)
    db.session.commit()
    flash(f"Complaint {ticket_id} has been withdrawn.", "info")
    return redirect(url_for("user.complaints"))
