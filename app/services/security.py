"""Security helpers: password strength validation and sliding-window rate limiting."""

import re
import threading
import time
from collections import defaultdict, deque

from flask import current_app
from wtforms.validators import ValidationError

_LOCK = threading.Lock()
_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def validate_password_strength(_form, field) -> None:
    """Enforce strong password rules across registration, change, and reset forms."""
    password = field.data or ""
    errors: list[str] = []
    if len(password) < 8:
        errors.append("at least 8 characters")
    if not re.search(r"[A-Z]", password):
        errors.append("an uppercase letter")
    if not re.search(r"[a-z]", password):
        errors.append("a lowercase letter")
    if not re.search(r"\d", password):
        errors.append("a number")
    if not re.search(r"[^A-Za-z0-9]", password):
        errors.append("a special character")

    if errors:
        raise ValidationError(f"Password must include {', '.join(errors)}.")


def check_rate_limit(bucket: str, identifier: str, max_attempts: int, window_seconds: int) -> tuple[bool, int]:
    """Check and record an attempt inside a sliding time window.

    Returns `(allowed, retry_after_seconds)`.
    """
    if not current_app.config.get("RATELIMIT_ENABLED", True):
        return True, 0

    key = f"{bucket}:{identifier}"
    now = time.monotonic()
    cutoff = now - window_seconds

    with _LOCK:
        dq = _BUCKETS[key]
        while dq and dq[0] <= cutoff:
            dq.popleft()
        if len(dq) >= max_attempts:
            retry_after = max(int(window_seconds - (now - dq[0])), 1)
            return False, retry_after
        dq.append(now)
        return True, 0


def reset_rate_limits() -> None:
    """Clear in-memory rate-limit counters (used by automated tests)."""
    with _LOCK:
        _BUCKETS.clear()
