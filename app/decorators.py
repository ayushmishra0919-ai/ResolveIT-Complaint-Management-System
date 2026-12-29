"""Role-based access control decorators."""

from functools import wraps
from flask import abort
from flask_login import current_user, login_required


def role_required(*allowed_roles: str):
    """Restrict a route to authenticated users possessing one of the given roles."""

    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapped_view(*args, **kwargs):
            if current_user.role not in allowed_roles:
                abort(403)
            return view_func(*args, **kwargs)

        return wrapped_view

    return decorator


def admin_required(view_func):
    return role_required("admin")(view_func)


def staff_required(view_func):
    return role_required("staff")(view_func)


def user_required(view_func):
    return role_required("user")(view_func)
