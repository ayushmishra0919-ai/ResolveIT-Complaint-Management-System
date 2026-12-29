"""In-app notification center routes."""

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Notification

notifications_bp = Blueprint("notifications", __name__, url_prefix="/notifications")


def _complaint_detail_url(complaint_id: int) -> str:
    if current_user.is_admin:
        return url_for("admin.complaint_detail", complaint_id=complaint_id)
    if current_user.is_staff:
        return url_for("staff.complaint_detail", complaint_id=complaint_id)
    return url_for("user.complaint_detail", complaint_id=complaint_id)


@notifications_bp.route("/")
@login_required
def index():
    mode = request.args.get("filter", "all").strip()
    query = Notification.query.filter_by(user_id=current_user.id)
    if mode == "unread":
        query = query.filter_by(is_read=False)
    items = query.order_by(Notification.created_at.desc()).limit(100).all()
    unread_total = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
    return render_template(
        "notifications/index.html",
        notifications=items,
        unread_total=unread_total,
        filter_mode=mode,
    )


@notifications_bp.route("/<int:notification_id>/read", methods=["POST"])
@login_required
def mark_read(notification_id: int):
    note = db.session.get(Notification, notification_id)
    if not note:
        abort(404)
    if note.user_id != current_user.id:
        abort(403)
    note.is_read = True
    db.session.commit()
    return redirect(request.referrer or url_for("notifications.index"))


@notifications_bp.route("/read-all", methods=["POST"])
@login_required
def mark_all_read():
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update(
        {"is_read": True}, synchronize_session=False
    )
    db.session.commit()
    flash("All notifications marked as read.", "success")
    return redirect(request.referrer or url_for("notifications.index"))


@notifications_bp.route("/<int:notification_id>/open")
@login_required
def open_notification(notification_id: int):
    note = db.session.get(Notification, notification_id)
    if not note:
        abort(404)
    if note.user_id != current_user.id:
        abort(403)
    note.is_read = True
    db.session.commit()
    if note.complaint_id:
        return redirect(_complaint_detail_url(note.complaint_id))
    return redirect(url_for("notifications.index"))
