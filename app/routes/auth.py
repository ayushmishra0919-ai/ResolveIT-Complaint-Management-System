"""Authentication routes: register, login, logout, forgot/reset password, and profile."""

from urllib.parse import urlparse

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.extensions import db
from app.forms import (
    ChangePasswordForm,
    ForgotPasswordForm,
    LoginForm,
    ProfileForm,
    RegistrationForm,
    ResetPasswordForm,
)
from app.models import User
from app.services.email import (
    consume_reset_token_and_update_password,
    find_valid_reset_token,
    issue_password_reset_token,
    send_password_reset_email,
)
from app.services.security import check_rate_limit

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def _is_safe_next_url(target: str | None) -> bool:
    """Prevent open-redirect attacks on the `next` query parameter."""
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.netloc and not parsed.scheme and target.startswith("/")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for(current_user.dashboard_endpoint()))

    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(
            full_name=form.full_name.data.strip(),
            email=form.email.data.strip().lower(),
            role="user",  # Self-registration is always restricted to regular user role
            department=(form.department.data or "").strip() or None,
            phone=(form.phone.data or "").strip() or None,
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()

        flash("Account created successfully! Please sign in to continue.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for(current_user.dashboard_endpoint()))

    form = LoginForm()
    if form.validate_on_submit():
        max_attempts, window = current_app.config.get("LOGIN_RATE_LIMIT", (10, 300))
        client_key = request.remote_addr or "unknown"
        allowed, retry_after = check_rate_limit("login", client_key, max_attempts, window)
        if not allowed:
            flash(
                f"Too many login attempts. Please wait {retry_after} seconds before trying again.",
                "danger",
            )
            return render_template("auth/login.html", form=form), 429

        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()

        if not user or not user.check_password(form.password.data):
            flash("Invalid email address or password.", "danger")
            return render_template("auth/login.html", form=form), 401

        if not user.is_active_account:
            flash("Your account has been deactivated. Please contact an administrator.", "danger")
            return render_template("auth/login.html", form=form), 403

        login_user(user, remember=form.remember.data)
        flash(f"Welcome back, {user.full_name}!", "success")

        next_page = request.args.get("next")
        if _is_safe_next_url(next_page):
            return redirect(next_page)
        return redirect(url_for(user.dashboard_endpoint()))

    return render_template("auth/login.html", form=form)


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for(current_user.dashboard_endpoint()))

    form = ForgotPasswordForm()
    if form.validate_on_submit():
        max_attempts, window = current_app.config.get("RESET_RATE_LIMIT", (5, 900))
        client_key = request.remote_addr or "unknown"
        allowed, retry_after = check_rate_limit("reset", client_key, max_attempts, window)
        if not allowed:
            flash(
                f"Too many reset requests. Please try again in {max(retry_after // 60, 1)} minute(s).",
                "danger",
            )
            return render_template("auth/forgot_password.html", form=form), 429

        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email, is_active_account=True).first()
        if user:
            raw_token = issue_password_reset_token(user)
            send_password_reset_email(user, raw_token)

        # Always show the exact same message so attackers cannot enumerate registered emails
        flash(
            "If an active account matches that email address, a password reset link has been sent. "
            "The link expires in 15 minutes and can only be used once.",
            "info",
        )
        return redirect(url_for("auth.login"))

    return render_template("auth/forgot_password.html", form=form)


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token: str):
    if current_user.is_authenticated:
        logout_user()

    record, error_reason = find_valid_reset_token(token)
    if not record:
        if error_reason == "expired":
            flash("This password reset link has expired. Please request a new one.", "warning")
        elif error_reason == "used":
            flash("This password reset link has already been used. Please request a new one.", "warning")
        else:
            flash("This password reset link is invalid. Please request a new one.", "danger")
        return redirect(url_for("auth.forgot_password"))

    form = ResetPasswordForm()
    if form.validate_on_submit():
        consume_reset_token_and_update_password(record, form.new_password.data)
        flash("Your password has been reset successfully. Please sign in with your new password.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/reset_password.html", form=form, token=token)


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been signed out securely.", "info")
    return redirect(url_for("main.index"))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    profile_form = ProfileForm(obj=current_user)
    password_form = ChangePasswordForm()

    if "submit_profile" in request.form and profile_form.validate_on_submit():
        current_user.full_name = profile_form.full_name.data.strip()
        current_user.department = (profile_form.department.data or "").strip() or None
        current_user.phone = (profile_form.phone.data or "").strip() or None
        db.session.commit()
        flash("Your profile has been updated.", "success")
        return redirect(url_for("auth.profile"))

    if "submit_password" in request.form and password_form.validate_on_submit():
        if not current_user.check_password(password_form.current_password.data):
            flash("Current password is incorrect.", "danger")
        else:
            current_user.set_password(password_form.new_password.data)
            db.session.commit()
            flash("Password updated successfully.", "success")
            return redirect(url_for("auth.profile"))

    return render_template(
        "auth/profile.html",
        profile_form=profile_form,
        password_form=password_form,
    )
