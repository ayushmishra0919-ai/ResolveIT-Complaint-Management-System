"""Public landing page and health check endpoints."""

from flask import Blueprint, jsonify, redirect, render_template, url_for
from flask_login import current_user
from sqlalchemy import text

from app.extensions import db
from app.services.analytics import get_status_counts

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    """Public landing page displaying live aggregate system stats."""
    if current_user.is_authenticated:
        return redirect(url_for(current_user.dashboard_endpoint()))
    stats = get_status_counts()
    return render_template("main/index.html", stats=stats)


@main_bp.route("/health")
def health():
    """Lightweight health check endpoint used by Render and uptime monitors."""
    try:
        db.session.execute(text("SELECT 1"))
        return jsonify({"status": "ok", "database": "connected"}), 200
    except Exception:
        return jsonify({"status": "error", "database": "disconnected"}), 500
