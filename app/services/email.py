"""Password reset token management and environment-driven SMTP email delivery."""

import hashlib
import secrets
import smtplib
from datetime import timedelta
from email.message import EmailMessage

from flask import current_app, url_for

from app.extensions import db
from app.models import PasswordResetToken, User, utcnow


def hash_reset_token(raw_token: str) -> str:
    """Hash a raw reset token with SHA-256 so plaintext tokens are never stored."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def issue_password_reset_token(user: User) -> str:
    """Invalidate existing unused tokens for a user and issue a fresh 15-min token."""
    now = utcnow()
    ttl_minutes = int(current_app.config.get("PASSWORD_RESET_EXPIRES_MINUTES", 15))

    # Invalidate any previously issued unused tokens for this account
    PasswordResetToken.query.filter_by(user_id=user.id, used_at=None).update(
        {"used_at": now}, synchronize_session=False
    )

    raw_token = secrets.token_urlsafe(32)
    record = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_reset_token(raw_token),
        expires_at=now + timedelta(minutes=ttl_minutes),
    )
    db.session.add(record)
    db.session.commit()
    return raw_token


def find_valid_reset_token(raw_token: str) -> tuple[PasswordResetToken | None, str | None]:
    """Return `(token_record, error_reason)` for a candidate reset token."""
    if not raw_token or len(raw_token) < 20:
        return None, "invalid"
    record = PasswordResetToken.query.filter_by(token_hash=hash_reset_token(raw_token)).first()
    if not record:
        return None, "invalid"
    if record.used_at is not None:
        return None, "used"
    if record.is_expired:
        return None, "expired"
    return record, None


def consume_reset_token_and_update_password(record: PasswordResetToken, new_password: str) -> None:
    """Update password securely and invalidate all reset tokens for the user."""
    now = utcnow()
    user = record.user
    user.set_password(new_password)
    # Mark this token and any other open tokens for this user as consumed
    PasswordResetToken.query.filter_by(user_id=user.id, used_at=None).update(
        {"used_at": now}, synchronize_session=False
    )
    db.session.commit()


def send_password_reset_email(user: User, raw_token: str) -> bool:
    """Send a password reset link via configured SMTP, or print to terminal in local dev."""
    reset_url = url_for("auth.reset_password", token=raw_token, _external=True)
    ttl_minutes = int(current_app.config.get("PASSWORD_RESET_EXPIRES_MINUTES", 15))
    mail_server = current_app.config.get("MAIL_SERVER", "")

    if mail_server:
        msg = EmailMessage()
        msg["Subject"] = "ResolveIT — Reset Your Password"
        msg["From"] = current_app.config.get("MAIL_DEFAULT_SENDER", "no-reply@resolveit.example")
        msg["To"] = user.email

        text_body = (
            f"Hello {user.full_name},\n\n"
            f"We received a request to reset your ResolveIT password.\n"
            f"Use the link below within {ttl_minutes} minutes:\n\n"
            f"{reset_url}\n\n"
            f"This link can only be used once. If you did not request this change, "
            f"you can safely ignore this email.\n\n"
            f"— ResolveIT Security Team"
        )
        html_body = f"""
        <div style="font-family:Inter,Arial,sans-serif;max-width:560px;margin:0 auto;padding:24px;border:1px solid #e2e8f0;border-radius:12px;">
          <h2 style="color:#0f172a;margin-top:0;">Reset your ResolveIT password</h2>
          <p style="color:#334155;">Hello {user.full_name},</p>
          <p style="color:#334155;">We received a request to reset the password for your account. Click the button below within <strong>{ttl_minutes} minutes</strong>:</p>
          <p style="margin:24px 0;">
            <a href="{reset_url}" style="background:#4f46e5;color:#ffffff;padding:12px 24px;border-radius:999px;text-decoration:none;font-weight:600;display:inline-block;">Reset Password</a>
          </p>
          <p style="color:#64748b;font-size:13px;">Or copy and paste this URL into your browser:<br><a href="{reset_url}" style="color:#4f46e5;">{reset_url}</a></p>
          <hr style="border:none;border-top:1px solid #e2e8f0;margin:20px 0;">
          <p style="color:#94a3b8;font-size:12px;margin-bottom:0;">This link is single-use and expires in {ttl_minutes} minutes. If you did not request a password reset, please ignore this email.</p>
        </div>
        """
        msg.set_content(text_body)
        msg.add_alternative(html_body, subtype="html")

        port = int(current_app.config.get("MAIL_PORT", 587))
        username = current_app.config.get("MAIL_USERNAME", "")
        password = current_app.config.get("MAIL_PASSWORD", "")
        use_ssl = current_app.config.get("MAIL_USE_SSL", False)
        use_tls = current_app.config.get("MAIL_USE_TLS", True)

        try:
            if use_ssl:
                with smtplib.SMTP_SSL(mail_server, port, timeout=15) as server:
                    if username and password:
                        server.login(username, password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(mail_server, port, timeout=15) as server:
                    if use_tls:
                        server.starttls()
                    if username and password:
                        server.login(username, password)
                    server.send_message(msg)
            return True
        except Exception as exc:
            current_app.logger.error("Failed to send password reset email: %s", exc)
            return False

    # Safe local development fallback: print ONLY to the local terminal (never in web response or prod)
    if (
        current_app.config.get("MAIL_DEV_CONSOLE_MODE", False)
        and not current_app.config.get("TESTING", False)
        and current_app.config.get("DEBUG", False)
    ):
        banner = "=" * 72
        print(
            f"\n{banner}\n"
            f"[ResolveIT DEV MODE] Password Reset Link (valid {ttl_minutes} min, single-use)\n"
            f"Account: {user.email}\n"
            f"Link:    {reset_url}\n"
            f"{banner}\n",
            flush=True,
        )
        return True

    # In production without MAIL_SERVER configured, log a config warning without leaking tokens
    if not current_app.config.get("TESTING", False):
        current_app.logger.warning(
            "MAIL_SERVER is not configured; password reset email could not be delivered."
        )
    return False
