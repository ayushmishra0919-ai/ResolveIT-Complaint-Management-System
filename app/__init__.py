"""ResolveIT Flask application factory."""

import os
from pathlib import Path

import click
from flask import Flask, flash, redirect, render_template, request
from flask_login import current_user

from app.config import CONFIG_MAP
from app.extensions import csrf, db, login_manager, migrate
from app.models import User


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure a Flask application instance."""
    app = Flask(__name__, instance_relative_config=True)

    env = config_name or os.environ.get("FLASK_ENV", "development").lower()
    config_class = CONFIG_MAP.get(env, CONFIG_MAP["development"])
    app.config.from_object(config_class)

    if env == "production" and hasattr(config_class, "validate"):
        config_class.validate()

    # Ensure instance and upload folders exist
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    # Initialize Flask extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    @login_manager.user_loader
    def load_user(user_id: str) -> User | None:
        if user_id and user_id.isdigit():
            return db.session.get(User, int(user_id))
        return None

    # Register blueprints
    from app.routes.admin import admin_bp
    from app.routes.auth import auth_bp
    from app.routes.main import main_bp
    from app.routes.notifications import notifications_bp
    from app.routes.staff import staff_bp
    from app.routes.tickets import tickets_bp
    from app.routes.user import user_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(staff_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(tickets_bp)

    # Inject live in-app notification state for authenticated users
    @app.context_processor
    def inject_notifications():
        if current_user.is_authenticated:
            from app.services.notifications import get_recent_notifications, get_unread_count

            return {
                "unread_notifications_count": get_unread_count(current_user.id),
                "recent_notifications": get_recent_notifications(current_user.id, limit=6),
            }
        return {"unread_notifications_count": 0, "recent_notifications": []}

    # Security response headers
    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    # Template helper for clean date formatting
    @app.template_filter("fmt_dt")
    def format_datetime(value, fmt="%d %b %Y, %I:%M %p"):
        if not value:
            return "—"
        return value.strftime(fmt)

    # Error handlers
    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(413)
    def file_too_large(_error):
        max_mb = int(app.config.get("MAX_CONTENT_LENGTH", 5 * 1024 * 1024)) // (1024 * 1024)
        flash(f"Uploaded file is too large. Maximum allowed size is {max_mb} MB.", "danger")
        return redirect(request.referrer or "/")

    @app.errorhandler(500)
    def server_error(_error):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    # CLI commands
    @app.cli.command("init-admin")
    @click.option("--name", envvar="ADMIN_NAME", prompt="Admin full name")
    @click.option("--email", envvar="ADMIN_EMAIL", prompt="Admin email")
    @click.option(
        "--password",
        envvar="ADMIN_PASSWORD",
        prompt=True,
        hide_input=True,
        confirmation_prompt=True,
    )
    def init_admin(name: str, email: str, password: str) -> None:
        """Create or verify an administrator account from environment/prompts."""
        normalized_email = email.strip().lower()
        existing = User.query.filter_by(email=normalized_email).first()
        if existing:
            if existing.role != "admin":
                click.echo(f"Error: {normalized_email} exists with role '{existing.role}'.")
                raise SystemExit(1)
            click.echo(f"Admin account {normalized_email} already exists.")
            return

        if len(password) < 8:
            click.echo("Error: Admin password must be at least 8 characters.")
            raise SystemExit(1)

        admin = User(
            full_name=name.strip(),
            email=normalized_email,
            role="admin",
            department="Administration",
        )
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        click.echo(f"Administrator account created for {normalized_email}.")

    return app
