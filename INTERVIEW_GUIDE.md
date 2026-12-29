# ResolveIT — Interview Preparation Guide (Updated)

Simple, confident explanations for Python, Flask, Security, and Full-Stack interviews.

---

## 1. What is ResolveIT and what real-world problem does it solve?
ResolveIT is a full-stack Complaint & Issue Management System built with **Python Flask** and **PostgreSQL**. It replaces scattered emails, paper registers, and WhatsApp complaints with a structured portal featuring unique ticket tracking, SLA deadlines, escalation, attachments, comments, post-resolution ratings, notifications, and live Chart.js analytics.

## 2. How does the Forgot Password & Reset Password workflow stay secure?
1. User clicks **Forgot password?** on `/auth/login` and submits their email.
2. Regardless of whether the email exists, the app returns the **same generic message** (prevents *user enumeration*).
3. If the account exists and is active, we generate a random token with `secrets.token_urlsafe(32)`.
4. We store **only the SHA-256 hash** in `password_reset_tokens` — never the raw token — so even a database leak cannot expose usable reset links.
5. Previous unused tokens for that user are immediately invalidated.
6. The token expires after **15 minutes** and is **single-use** (`used_at` timestamp).
7. On reset, the new password passes strength validation, is hashed with Werkzeug `scrypt`, and all open tokens for that user are marked consumed.
8. In production, the link is emailed via environment-based SMTP (`smtplib`). In local dev without `MAIL_SERVER`, it prints **only to the local server terminal**.

## 3. How does Rate Limiting work?
I implemented a thread-safe sliding-window rate limiter in `app/services/security.py`:
- Tracks recent attempts per IP and endpoint (`login`: 10 attempts per 5 min; `reset`: 5 requests per 15 min).
- Returns **HTTP 429 Too Many Requests** when exceeded, slowing down brute-force and reset-spam attacks.
- *(Interview bonus:)* In a multi-server cloud setup, you would swap the in-memory `deque` store for **Redis** so counters are shared across workers.

## 4. How are File Uploads secured?
In `app/services/uploads.py`:
- **Extension allowlist:** Only `png, jpg, jpeg, gif, webp, pdf, txt, doc, docx` are accepted.
- **Size limit:** Enforced both by Flask (`MAX_CONTENT_LENGTH = 5 MB`) and server-side byte checks.
- **Magic-byte verification:** Reads the first bytes of images/PDFs to block spoofed files (e.g., an `.exe` renamed to `.png`).
- **Safe filenames:** Original filenames are sanitized with `secure_filename`, and disk files use random UUID names (`uuid.uuid4().hex.<ext>`) to prevent **path traversal** and filename collisions.
- **Authorized downloads:** Served through `/tickets/<id>/attachments/<att_id>` only after verifying the caller owns the ticket, is assigned to it, or is an Admin — never exposed as a public static folder.

## 5. How does the Notification System work?
Every key lifecycle event (new complaint, staff assignment, status change, admin remark, resolution, escalation, reopen, comment, feedback) calls helpers in `app/services/notifications.py` to insert rows into the `notifications` table.
A Flask `context_processor` injects `unread_notifications_count` and `recent_notifications` into every authenticated page's topbar bell dropdown. Clicking a notification marks it read and redirects straight to the ticket for that user's role.

## 6. Explain the new Complaint Management features
- **Comments (`complaint_comments`):** Users, Staff, and Admins communicate inside a ticket thread. Admins and Staff can toggle **Internal Note** so private triage notes stay hidden from regular users.
- **SLA & Overdue Tracking:** Each ticket gets `due_at` based on priority (`High`: 24h, `Medium`: 72h, `Low`: 120h). Open tickets past `due_at` automatically show an **Overdue** badge and feed Admin/Staff KPI cards.
- **Escalation:** Users or Admins can escalate an open ticket with a reason, automatically boosting priority to `High`, flagging `is_escalated=True`, and notifying Admins/Staff.
- **Reopen:** Users or Admins can reopen a `Resolved` or `Rejected` ticket if the issue recurs, incrementing `reopened_count` and resetting its SLA target.
- **Feedback & Ratings (`complaint_feedback`):** After resolution, the submitter can rate 1–5 stars with an optional comment (enforced by a SQL `CHECK (rating >= 1 AND rating <= 5)` constraint and `UNIQUE` on `complaint_id`).

## 7. How did you upgrade the database without losing existing data?
Using **additive Flask-Migrate (Alembic) migrations**:
- New tables (`password_reset_tokens`, `notifications`, `complaint_attachments`, `complaint_comments`, `complaint_feedback`) are created alongside existing tables.
- New columns on `complaints` (`due_at`, `is_escalated`, `escalated_at`, `escalation_reason`, `reopened_count`) are either nullable or have safe defaults (`false` / `0`), so existing users, staff, admins, and historical complaints remain untouched.

## 8. How do you explain Role-Based Access Control (RBAC) + Object-Level Security?
- **Role checks (`app/decorators.py`):** `@admin_required`, `@staff_required`, and `@user_required` prevent cross-portal access (`403 Forbidden`).
- **Object-level checks:** Every ticket, attachment, comment, escalation, reopen, and notification route verifies the record actually belongs to (or is assigned to) `current_user`.
- Staff cannot view unassigned tickets, other staff members' tickets, or admin-only analytics.

## 9. How are tests organized?
**28 automated `pytest` tests** across 7 files:
- `test_auth.py` — registration, hashing, login/logout, CSRF, open-redirect, profile, health
- `test_security_and_features.py` — forgot/reset password, expired/reused/invalid tokens, rate limiting (`429`), password strength, file uploads, internal comment isolation, escalation, reopen, feedback, notifications, overdue analytics
- `test_user.py`, `test_admin.py`, `test_staff.py`, `test_models.py`, `test_analytics.py`
