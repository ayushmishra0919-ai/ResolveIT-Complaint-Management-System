# ResolveIT — Smart Complaint & Issue Management System

A full-stack, role-based complaint and issue tracking web application built with **Python 3, Flask, PostgreSQL, SQLAlchemy, Flask-Login, Flask-WTF, Bootstrap 5, and Chart.js**.

Designed for colleges, offices, and organizations to streamline reporting, assignment, communication, SLA tracking, resolution, feedback, and real-time analytics of technical, electrical, internet/Wi-Fi, infrastructure, and general issues.

---

## Key Features

### Authentication & Password Security
- User self-registration and secure login/logout across **User**, **Admin**, and **Staff** roles
- **Forgot Password & Reset Password**
  - Secure random token (`secrets.token_urlsafe(32)`) stored only as a **SHA-256 hash**
  - Time-limited (**15 minutes**) and **single-use** (invalidates all previous open tokens on reset)
  - Never reveals whether an email address is registered (non-enumerating responses)
  - Environment-based SMTP delivery (`MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, etc.)
  - Safe local development console mode prints reset links **only to the local server terminal** when `MAIL_SERVER` is blank
- **Change Password** inside Profile & Security settings for all roles
- **Password strength validation** (8+ chars, uppercase, lowercase, digit, special character) with live UI strength meter & show/hide toggle
- **Rate limiting** on Login (`10 / 5 min`) and Forgot Password (`5 / 15 min`) returning HTTP `429`

### Role-Based Portals
- **User Dashboard**
  - Submit complaints with optional **image/document attachment upload**
  - Automatic unique Ticket ID (`RIT-2026-A3F9C2`) and SLA target deadline
  - Search, filter (category, priority, status), and sort (newest, oldest, priority, recently updated)
  - Upload additional evidence, post comments, track activity timeline
  - **Escalate** urgent open complaints to High priority
  - **Reopen** resolved or rejected complaints with a reason
  - Submit **1–5 star feedback & comments** after resolution
  - Edit or withdraw complaints while `Pending`
- **Admin Dashboard**
  - Real-time KPI cards: Total, Pending, In Progress, Resolved, **Overdue**, **Average Resolution Time**, and **Average Rating**
  - Live **Chart.js** visualizations sourced directly from PostgreSQL/SQLAlchemy
  - **Staff Performance Overview** table (assigned, active, overdue, resolved, avg rating, rate)
  - Advanced search, assignment filter, **SLA Flag filter** (Overdue / Escalated), and sorting
  - Post public comments or **internal-only notes** (hidden from regular users)
  - Onboard staff, toggle availability, manage users (enable/disable)
- **Staff Dashboard**
  - Strictly isolated view showing **only assigned complaints**
  - KPIs for Assigned, **High Priority**, **Overdue Tasks**, In Progress, Resolved, and **Avg Rating**
  - Urgent High-Priority Queue sorted by SLA due date
  - View attachments, participate in comments (including internal notes), post progress updates, and resolve tickets

### In-App Notification System
- Real-time topbar **Notification Bell Dropdown** with unread counter + full `/notifications/` center
- Automatic notifications for new submissions, staff assignments, status updates, admin remarks, resolutions, escalations, reopens, comments, and feedback
- Mark single or all notifications as read, with one-click deep link directly to the ticket

---

## Security Architecture

- Werkzeug `scrypt` password hashing (never stores plaintext passwords)
- SHA-256 hashed, 15-minute, single-use password reset tokens
- Global **CSRF protection** via Flask-WTF on all state-changing forms
- Sliding-window **rate limiting** on authentication and password reset endpoints
- Strict **Role-Based Access Control** (`@admin_required`, `@staff_required`, `@user_required`) + object-level ownership checks
- **Secure file uploads**: extension allowlist (`png, jpg, jpeg, gif, webp, pdf, txt, doc, docx`), 5 MB size cap, UUID storage filenames (prevents path traversal), magic-byte validation for images/PDFs, RBAC-gated download route
- Secure session cookies (`HttpOnly`, `SameSite=Lax`, `Secure` in production)
- SQL injection protection via SQLAlchemy parameterized ORM queries
- Open-redirect protection and security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`)

---

## Database Schema (9 Tables)

All migrations are managed via **Flask-Migrate (Alembic)** under `migrations/versions/`:

1. `users` — User, Staff, and Admin accounts
2. `staff` — Staff profiles (`1:1` with `users`)
3. `complaints` — Complaint tickets + SLA `due_at`, `is_escalated`, `escalated_at`, `escalation_reason`, `reopened_count`
4. `complaint_updates` — Immutable audit timeline entries
5. `password_reset_tokens` — SHA-256 hashed single-use reset tokens (`expires_at`, `used_at`)
6. `notifications` — In-app user notifications (`is_read`, `category`, optional `complaint_id`)
7. `complaint_attachments` — Validated file metadata & UUID disk filenames
8. `complaint_comments` — Communication thread (`is_internal` flag)
9. `complaint_feedback` — Unique post-resolution rating (`1–5` `CHECK` constraint) & comment

---

## Local Setup & Installation

### 1. Create virtual environment & install dependencies
```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure environment variables
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```

#### Configuring Real Email (SMTP) for Production
Leave `MAIL_SERVER` empty locally to print password reset links cleanly in your terminal.  
For production (e.g., Gmail App Password, Brevo, SendGrid, or Mailgun), set:
```env
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=true
MAIL_USE_SSL=false
MAIL_USERNAME=your-email@gmail.com
MAIL_PASSWORD=your-app-password
MAIL_DEFAULT_SENDER=your-email@gmail.com
MAIL_DEV_CONSOLE_MODE=false
```

### 3. Apply database migrations
```bash
flask --app run.py db upgrade
```

### 4. Create a secure Admin account
```bash
flask --app run.py init-admin
```

### 5. Run the application
```bash
python run.py
```
Open `http://127.0.0.1:5000`.

---

## Running Tests

The automated `pytest` suite (**28 tests**) covers authentication, password hashing, forgot/reset password (including expired/used/invalid tokens & non-enumeration), rate limiting (`429`), password strength, CSRF, RBAC, complaint CRUD, uploads (including spoofed extensions), comments (including internal isolation), escalation, reopen, feedback, notifications, SLA analytics, and DB constraints:

```bash
pytest -v
```

---

## Deployment on Render

Use the included `render.yaml` Blueprint and `Procfile`. Configure production `SECRET_KEY`, `DATABASE_URL` (PostgreSQL), `SESSION_COOKIE_SECURE=true`, and your SMTP `MAIL_*` variables in Render. Start command runs migrations automatically before Gunicorn:

```bash
flask db upgrade && gunicorn "run:app" --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 60
```
