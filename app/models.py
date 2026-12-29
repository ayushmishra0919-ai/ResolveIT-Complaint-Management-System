"""SQLAlchemy database models for ResolveIT."""

from datetime import datetime, timedelta, timezone
from flask_login import UserMixin
from sqlalchemy import CheckConstraint
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db

# Shared domain constants used by models, forms, services, and templates
ROLES = ("user", "admin", "staff")

CATEGORIES = (
    "Technical Issue",
    "Electricity",
    "Internet/Wi-Fi",
    "Infrastructure",
    "Other",
)

PRIORITIES = ("Low", "Medium", "High")

STATUSES = ("Pending", "In Progress", "Resolved", "Rejected")

ALLOWED_STAFF_STATUSES = ("In Progress", "Resolved")

DEFAULT_SLA_HOURS = {"High": 24, "Medium": 72, "Low": 120}


def ensure_utc(dt: datetime | None) -> datetime | None:
    """Normalize naive SQLite datetimes to timezone-aware UTC."""
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def utcnow() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    """Registered accounts for regular users, staff members, and admins."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('user', 'admin', 'staff')",
            name="ck_users_valid_role",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user", index=True)
    department = db.Column(db.String(100), nullable=True)
    phone = db.Column(db.String(30), nullable=True)
    is_active_account = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    # Relationships
    staff_profile = db.relationship(
        "Staff",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    complaints = db.relationship(
        "Complaint",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="Complaint.created_at.desc()",
    )
    updates_authored = db.relationship(
        "ComplaintUpdate",
        back_populates="updated_by",
    )
    notifications = db.relationship(
        "Notification",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="Notification.created_at.desc()",
    )
    reset_tokens = db.relationship(
        "PasswordResetToken",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    @property
    def is_active(self) -> bool:
        """Flask-Login hook controlling whether this account may authenticate."""
        return bool(self.is_active_account)

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_staff(self) -> bool:
        return self.role == "staff"

    @property
    def is_regular_user(self) -> bool:
        return self.role == "user"

    @property
    def initials(self) -> str:
        parts = [p for p in self.full_name.strip().split() if p]
        if not parts:
            return "U"
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()

    def set_password(self, raw_password: str) -> None:
        """Hash and store a plaintext password using Werkzeug PBKDF2/scrypt."""
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        """Verify a candidate plaintext password against the stored hash."""
        return check_password_hash(self.password_hash, raw_password)

    def dashboard_endpoint(self) -> str:
        if self.role == "admin":
            return "admin.dashboard"
        if self.role == "staff":
            return "staff.dashboard"
        return "user.dashboard"

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role})>"


class Staff(db.Model):
    """Staff profile extending a User account with specialization details."""

    __tablename__ = "staff"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    employee_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    specialization = db.Column(db.String(80), nullable=False, default="Technical Issue")
    department = db.Column(db.String(100), nullable=False, default="General Maintenance")
    is_available = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    # Relationships
    user = db.relationship("User", back_populates="staff_profile")
    assigned_complaints = db.relationship(
        "Complaint",
        back_populates="assigned_staff",
        order_by="Complaint.updated_at.desc()",
    )

    def __repr__(self) -> str:
        return f"<Staff {self.employee_code} - {self.specialization}>"


class Complaint(db.Model):
    """Complaint ticket submitted by a user and tracked through resolution."""

    __tablename__ = "complaints"
    __table_args__ = (
        CheckConstraint(
            "category IN ('Technical Issue', 'Electricity', 'Internet/Wi-Fi', 'Infrastructure', 'Other')",
            name="ck_complaints_valid_category",
        ),
        CheckConstraint(
            "priority IN ('Low', 'Medium', 'High')",
            name="ck_complaints_valid_priority",
        ),
        CheckConstraint(
            "status IN ('Pending', 'In Progress', 'Resolved', 'Rejected')",
            name="ck_complaints_valid_status",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(db.String(30), unique=True, nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), nullable=False, index=True)
    priority = db.Column(db.String(20), nullable=False, default="Medium", index=True)
    status = db.Column(db.String(20), nullable=False, default="Pending", index=True)
    location = db.Column(db.String(150), nullable=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assigned_staff_id = db.Column(
        db.Integer,
        db.ForeignKey("staff.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    admin_remarks = db.Column(db.Text, nullable=True)
    due_at = db.Column(db.DateTime(timezone=True), nullable=True, index=True)
    is_escalated = db.Column(db.Boolean, nullable=False, default=False, server_default=db.text("false"))
    escalated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    escalation_reason = db.Column(db.Text, nullable=True)
    reopened_count = db.Column(db.Integer, nullable=False, default=0, server_default=db.text("0"))
    resolved_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    # Relationships
    user = db.relationship("User", back_populates="complaints")
    assigned_staff = db.relationship("Staff", back_populates="assigned_complaints")
    updates = db.relationship(
        "ComplaintUpdate",
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="ComplaintUpdate.created_at.desc()",
    )
    attachments = db.relationship(
        "ComplaintAttachment",
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="ComplaintAttachment.created_at.desc()",
    )
    comments = db.relationship(
        "ComplaintComment",
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="ComplaintComment.created_at.asc()",
    )
    feedback = db.relationship(
        "ComplaintFeedback",
        back_populates="complaint",
        uselist=False,
        cascade="all, delete-orphan",
    )

    @property
    def effective_due_at(self) -> datetime | None:
        """Return stored due_at or compute SLA target from created_at for legacy rows."""
        if self.due_at:
            return ensure_utc(self.due_at)
        created = ensure_utc(self.created_at)
        if not created:
            return None
        hours = DEFAULT_SLA_HOURS.get(self.priority, 72)
        return created + timedelta(hours=hours)

    @property
    def is_overdue(self) -> bool:
        """True when an open ticket has passed its SLA target timestamp."""
        if self.status not in ("Pending", "In Progress"):
            return False
        due = self.effective_due_at
        return bool(due and utcnow() > due)

    @property
    def resolution_hours(self) -> float | None:
        """Compute hours between submission and resolution if resolved."""
        if not self.resolved_at or not self.created_at:
            return None
        created = ensure_utc(self.created_at)
        resolved = ensure_utc(self.resolved_at)
        delta = (resolved - created).total_seconds()
        return round(max(delta / 3600.0, 0.0), 1)

    def __repr__(self) -> str:
        return f"<Complaint {self.ticket_id} [{self.status}]>"


class ComplaintUpdate(db.Model):
    """Immutable audit timeline entry for every action on a complaint."""

    __tablename__ = "complaint_updates"

    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(
        db.Integer,
        db.ForeignKey("complaints.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    updated_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action = db.Column(db.String(60), nullable=False)
    old_status = db.Column(db.String(20), nullable=True)
    new_status = db.Column(db.String(20), nullable=True)
    remarks = db.Column(db.Text, nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )

    # Relationships
    complaint = db.relationship("Complaint", back_populates="updates")
    updated_by = db.relationship("User", back_populates="updates_authored")

    def __repr__(self) -> str:
        return f"<ComplaintUpdate #{self.id} {self.action} on complaint={self.complaint_id}>"


class PasswordResetToken(db.Model):
    """Single-use, time-limited password reset tokens stored only as SHA-256 hashes."""

    __tablename__ = "password_reset_tokens"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash = db.Column(db.String(64), unique=True, nullable=False, index=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    used_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="reset_tokens")

    @property
    def is_expired(self) -> bool:
        expires = ensure_utc(self.expires_at)
        return expires is None or utcnow() >= expires

    @property
    def is_valid(self) -> bool:
        return self.used_at is None and not self.is_expired

    def __repr__(self) -> str:
        return f"<PasswordResetToken user={self.user_id} used={self.used_at is not None}>"


class Notification(db.Model):
    """In-app notifications for Users, Staff, and Administrators."""

    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    complaint_id = db.Column(
        db.Integer,
        db.ForeignKey("complaints.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title = db.Column(db.String(140), nullable=False)
    message = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(40), nullable=False, default="status")
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    user = db.relationship("User", back_populates="notifications")
    complaint = db.relationship("Complaint")

    def __repr__(self) -> str:
        return f"<Notification #{self.id} user={self.user_id} read={self.is_read}>"


class ComplaintAttachment(db.Model):
    """Validated file or image attachment uploaded to a complaint ticket."""

    __tablename__ = "complaint_attachments"

    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(
        db.Integer,
        db.ForeignKey("complaints.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    uploaded_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), unique=True, nullable=False)
    mime_type = db.Column(db.String(120), nullable=False, default="application/octet-stream")
    file_size = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    complaint = db.relationship("Complaint", back_populates="attachments")
    uploaded_by = db.relationship("User")

    @property
    def is_image(self) -> bool:
        return self.mime_type.startswith("image/")

    @property
    def human_size(self) -> str:
        if self.file_size < 1024:
            return f"{self.file_size} B"
        if self.file_size < 1024 * 1024:
            return f"{self.file_size / 1024:.1f} KB"
        return f"{self.file_size / (1024 * 1024):.1f} MB"


class ComplaintComment(db.Model):
    """Communication thread comment attached to a complaint."""

    __tablename__ = "complaint_comments"

    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(
        db.Integer,
        db.ForeignKey("complaints.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    body = db.Column(db.Text, nullable=False)
    is_internal = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    complaint = db.relationship("Complaint", back_populates="comments")
    author = db.relationship("User")


class ComplaintFeedback(db.Model):
    """Post-resolution rating (1-5 stars) and optional feedback comment."""

    __tablename__ = "complaint_feedback"
    __table_args__ = (
        CheckConstraint("rating >= 1 AND rating <= 5", name="ck_feedback_rating_range"),
    )

    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(
        db.Integer,
        db.ForeignKey("complaints.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    complaint = db.relationship("Complaint", back_populates="feedback")
    user = db.relationship("User")
