"""Flask-WTF forms with built-in CSRF protection and server-side validation."""

from flask_wtf import FlaskForm
from flask_wtf.file import FileField
from wtforms import (
    BooleanField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import DataRequired, Email, EqualTo, Length, Optional, ValidationError

from app.models import ALLOWED_STAFF_STATUSES, CATEGORIES, PRIORITIES, STATUSES, User
from app.services.security import validate_password_strength


def _normalize_email(value: str | None) -> str | None:
    """Trim whitespace and lowercase emails before WTForms validators run."""
    return value.strip().lower() if isinstance(value, str) else value


class RegistrationForm(FlaskForm):
    """Self-service registration form for standard users."""

    full_name = StringField(
        "Full Name",
        validators=[DataRequired(), Length(min=2, max=120)],
    )
    email = StringField(
        "Email Address",
        filters=[_normalize_email],
        validators=[DataRequired(), Email(), Length(max=180)],
    )
    department = StringField(
        "Department / Section",
        validators=[Optional(), Length(max=100)],
    )
    phone = StringField(
        "Phone Number",
        validators=[Optional(), Length(max=30)],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(min=8, max=128), validate_password_strength],
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(),
            EqualTo("password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Create Account")

    def validate_email(self, field):
        existing = User.query.filter_by(email=field.data.strip().lower()).first()
        if existing:
            raise ValidationError("An account with this email address already exists.")


class LoginForm(FlaskForm):
    """Sign-in form shared by Users, Staff, and Administrators."""

    email = StringField(
        "Email Address",
        filters=[_normalize_email],
        validators=[DataRequired(), Email(), Length(max=180)],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired()],
    )
    remember = BooleanField("Keep me signed in")
    submit = SubmitField("Sign In")


class ForgotPasswordForm(FlaskForm):
    """Request a single-use password reset email."""

    email = StringField(
        "Registered Email Address",
        filters=[_normalize_email],
        validators=[DataRequired(), Email(), Length(max=180)],
    )
    submit = SubmitField("Send Reset Link")


class ResetPasswordForm(FlaskForm):
    """Set a new strong password using a validated reset token."""

    new_password = PasswordField(
        "New Password",
        validators=[DataRequired(), Length(min=8, max=128), validate_password_strength],
    )
    confirm_password = PasswordField(
        "Confirm New Password",
        validators=[
            DataRequired(),
            EqualTo("new_password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Reset Password")


class ProfileForm(FlaskForm):
    """Profile update form for authenticated users."""

    full_name = StringField(
        "Full Name",
        validators=[DataRequired(), Length(min=2, max=120)],
    )
    department = StringField(
        "Department / Section",
        validators=[Optional(), Length(max=100)],
    )
    phone = StringField(
        "Phone Number",
        validators=[Optional(), Length(max=30)],
    )
    submit = SubmitField("Save Profile")


class ChangePasswordForm(FlaskForm):
    """Password change form verifying current password and enforcing strength rules."""

    current_password = PasswordField(
        "Current Password",
        validators=[DataRequired()],
    )
    new_password = PasswordField(
        "New Password",
        validators=[DataRequired(), Length(min=8, max=128), validate_password_strength],
    )
    confirm_new_password = PasswordField(
        "Confirm New Password",
        validators=[
            DataRequired(),
            EqualTo("new_password", message="New passwords must match."),
        ],
    )
    submit = SubmitField("Update Password")


class ComplaintForm(FlaskForm):
    """Form used by users to submit or edit a pending complaint."""

    title = StringField(
        "Complaint Title",
        validators=[DataRequired(), Length(min=5, max=200)],
    )
    category = SelectField(
        "Category",
        choices=[(c, c) for c in CATEGORIES],
        validators=[DataRequired()],
    )
    priority = SelectField(
        "Priority",
        choices=[(p, p) for p in PRIORITIES],
        default="Medium",
        validators=[DataRequired()],
    )
    location = StringField(
        "Location (Building / Room / Floor)",
        validators=[Optional(), Length(max=150)],
    )
    description = TextAreaField(
        "Detailed Description",
        validators=[DataRequired(), Length(min=15, max=4000)],
    )
    attachment = FileField("Attachment / Screenshot (optional)")
    submit = SubmitField("Submit Complaint")


class AdminComplaintUpdateForm(FlaskForm):
    """Admin controls to assign staff, change status, and add remarks."""

    assigned_staff_id = SelectField(
        "Assign to Staff",
        coerce=int,
        validators=[Optional()],
    )
    status = SelectField(
        "Complaint Status",
        choices=[(s, s) for s in STATUSES],
        validators=[DataRequired()],
    )
    admin_remarks = TextAreaField(
        "Administrative Remarks",
        validators=[Optional(), Length(max=2000)],
    )
    submit = SubmitField("Save Changes")


class StaffCreateForm(FlaskForm):
    """Admin form to onboard a new staff member and create their login account."""

    full_name = StringField(
        "Full Name",
        validators=[DataRequired(), Length(min=2, max=120)],
    )
    email = StringField(
        "Work Email",
        filters=[_normalize_email],
        validators=[DataRequired(), Email(), Length(max=180)],
    )
    employee_code = StringField(
        "Employee Code",
        validators=[DataRequired(), Length(min=2, max=40)],
    )
    specialization = SelectField(
        "Specialization",
        choices=[(c, c) for c in CATEGORIES],
        validators=[DataRequired()],
    )
    department = StringField(
        "Department",
        validators=[DataRequired(), Length(min=2, max=100)],
    )
    phone = StringField(
        "Phone Number",
        validators=[Optional(), Length(max=30)],
    )
    password = PasswordField(
        "Temporary Password",
        validators=[DataRequired(), Length(min=8, max=128), validate_password_strength],
    )
    submit = SubmitField("Add Staff Member")

    def validate_email(self, field):
        if User.query.filter_by(email=field.data.strip().lower()).first():
            raise ValidationError("A user with this email already exists.")


class StaffComplaintUpdateForm(FlaskForm):
    """Staff controls to progress or resolve their assigned complaints."""

    status = SelectField(
        "Update Status",
        choices=[(s, s) for s in ALLOWED_STAFF_STATUSES],
        validators=[DataRequired()],
    )
    remarks = TextAreaField(
        "Work Remarks",
        validators=[DataRequired(), Length(min=5, max=2000)],
    )
    submit = SubmitField("Post Update")


class ComplaintCommentForm(FlaskForm):
    """Communication thread comment form."""

    body = TextAreaField(
        "Add a Comment",
        validators=[DataRequired(), Length(min=2, max=2000)],
    )
    is_internal = BooleanField("Internal note (visible to Admin & Staff only)")
    submit = SubmitField("Post Comment")


class ComplaintFeedbackForm(FlaskForm):
    """Post-resolution satisfaction feedback form."""

    rating = SelectField(
        "Rating",
        coerce=int,
        choices=[(5, "5 - Excellent"), (4, "4 - Good"), (3, "3 - Satisfactory"), (2, "2 - Poor"), (1, "1 - Very Poor")],
        validators=[DataRequired()],
    )
    comment = TextAreaField(
        "Feedback Comment (optional)",
        validators=[Optional(), Length(max=1000)],
    )
    submit = SubmitField("Submit Feedback")
