"""SQLAlchemy database models for ResolveIT."""

from datetime import datetime, timezone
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

    @property
    def resolution_hours(self) -> float | None:
        """Compute hours between submission and resolution if resolved."""
        if not self.resolved_at or not self.created_at:
            return None
        created = self.created_at
        resolved = self.resolved_at
        # Handle naive datetimes returned by SQLite during tests
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        if resolved.tzinfo is None:
            resolved = resolved.replace(tzinfo=timezone.utc)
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
