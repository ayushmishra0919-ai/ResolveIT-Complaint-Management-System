"""Shared complaint interaction routes with strict role & ownership checks."""

from flask import Blueprint, abort, flash, redirect, request, send_from_directory, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.forms import ComplaintCommentForm, ComplaintFeedbackForm
from app.models import Complaint, ComplaintAttachment
from app.services.complaints import (
    add_comment,
    escalate_complaint,
    log_complaint_update,
    reopen_complaint,
    submit_feedback,
)
from app.services.uploads import get_upload_dir, save_attachment

tickets_bp = Blueprint("tickets", __name__, url_prefix="/tickets")


def _can_access_complaint(complaint: Complaint) -> bool:
    if current_user.is_admin:
        return True
    if current_user.is_staff and current_user.staff_profile:
        return complaint.assigned_staff_id == current_user.staff_profile.id
    return complaint.user_id == current_user.id


def _redirect_to_detail(complaint_id: int):
    if current_user.is_admin:
        return redirect(url_for("admin.complaint_detail", complaint_id=complaint_id))
    if current_user.is_staff:
        return redirect(url_for("staff.complaint_detail", complaint_id=complaint_id))
    return redirect(url_for("user.complaint_detail", complaint_id=complaint_id))


@tickets_bp.route("/<int:complaint_id>/comments", methods=["POST"])
@login_required
def post_comment(complaint_id: int):
    complaint = db.session.get(Complaint, complaint_id)
    if not complaint:
        abort(404)
    if not _can_access_complaint(complaint):
        abort(403)

    form = ComplaintCommentForm()
    if form.validate_on_submit():
        add_comment(
            complaint=complaint,
            author=current_user,
            body=form.body.data,
            is_internal=bool(form.is_internal.data),
        )
        flash("Comment posted.", "success")
    else:
        flash("Comment must be between 2 and 2,000 characters.", "danger")
    return _redirect_to_detail(complaint.id)


@tickets_bp.route("/<int:complaint_id>/attachments", methods=["POST"])
@login_required
def upload_attachment(complaint_id: int):
    complaint = db.session.get(Complaint, complaint_id)
    if not complaint:
        abort(404)
    if not _can_access_complaint(complaint):
        abort(403)

    file_obj = request.files.get("attachment")
    attachment, err = save_attachment(complaint, current_user, file_obj)
    if err:
        flash(err, "danger")
        return _redirect_to_detail(complaint.id)

    log_complaint_update(
        complaint=complaint,
        actor=current_user,
        action="Attachment Added",
        old_status=complaint.status,
        new_status=complaint.status,
        remarks=f"Uploaded file: {attachment.original_filename} ({attachment.human_size}).",
    )
    db.session.commit()
    flash(f"Attachment '{attachment.original_filename}' uploaded successfully.", "success")
    return _redirect_to_detail(complaint.id)


@tickets_bp.route("/<int:complaint_id>/attachments/<int:attachment_id>")
@login_required
def download_attachment(complaint_id: int, attachment_id: int):
    complaint = db.session.get(Complaint, complaint_id)
    if not complaint:
        abort(404)
    if not _can_access_complaint(complaint):
        abort(403)

    attachment = db.session.get(ComplaintAttachment, attachment_id)
    if not attachment or attachment.complaint_id != complaint.id:
        abort(404)

    return send_from_directory(
        directory=str(get_upload_dir()),
        path=attachment.stored_filename,
        download_name=attachment.original_filename,
        as_attachment=(not attachment.is_image),
    )


@tickets_bp.route("/<int:complaint_id>/escalate", methods=["POST"])
@login_required
def escalate(complaint_id: int):
    complaint = db.session.get(Complaint, complaint_id)
    if not complaint:
        abort(404)
    if not (current_user.is_admin or complaint.user_id == current_user.id):
        abort(403)

    reason = (request.form.get("reason") or "").strip()
    if len(reason) < 5:
        flash("Please provide a brief escalation reason (at least 5 characters).", "danger")
        return _redirect_to_detail(complaint.id)

    try:
        escalate_complaint(complaint, current_user, reason)
        flash(f"Complaint {complaint.ticket_id} has been escalated to High priority.", "warning")
    except ValueError as exc:
        flash(str(exc), "warning")
    return _redirect_to_detail(complaint.id)


@tickets_bp.route("/<int:complaint_id>/reopen", methods=["POST"])
@login_required
def reopen(complaint_id: int):
    complaint = db.session.get(Complaint, complaint_id)
    if not complaint:
        abort(404)
    if not (current_user.is_admin or complaint.user_id == current_user.id):
        abort(403)

    reason = (request.form.get("reason") or "").strip()
    if len(reason) < 5:
        flash("Please explain why you are reopening this ticket (at least 5 characters).", "danger")
        return _redirect_to_detail(complaint.id)

    try:
        reopen_complaint(complaint, current_user, reason)
        flash(f"Complaint {complaint.ticket_id} has been reopened.", "info")
    except ValueError as exc:
        flash(str(exc), "warning")
    return _redirect_to_detail(complaint.id)


@tickets_bp.route("/<int:complaint_id>/feedback", methods=["POST"])
@login_required
def feedback(complaint_id: int):
    complaint = db.session.get(Complaint, complaint_id)
    if not complaint:
        abort(404)
    if complaint.user_id != current_user.id:
        abort(403)

    form = ComplaintFeedbackForm()
    if form.validate_on_submit():
        try:
            submit_feedback(complaint, current_user, form.rating.data, form.comment.data)
            flash("Thank you for your feedback! Your rating has been recorded.", "success")
        except ValueError as exc:
            flash(str(exc), "warning")
    else:
        flash("Please select a valid rating between 1 and 5 stars.", "danger")
    return _redirect_to_detail(complaint.id)
