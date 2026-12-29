# ResolveIT — Smart Complaint & Issue Management System

ResolveIT is a full-stack web application built with **Python, Flask, PostgreSQL, SQLAlchemy, Bootstrap 5, and Chart.js** for managing technical, electrical, internet/Wi-Fi, infrastructure, and general complaints in colleges, offices, and organizations.

It provides separate role-based portals for **Users**, **Staff**, and **Administrators**, with unique ticket tracking, SLA deadlines, attachments, comments, escalations, reopens, post-resolution ratings, in-app notifications, password reset, and live database-driven analytics.

---

## Features & User Roles

### User Portal (`/user`)
- Self-service registration, login, logout, and **Forgot / Reset Password**
- Submit complaints with category, priority, location, description, and optional file/image attachment
- Automatic unique tracking ID (`RIT-YYYY-XXXXXX`) and SLA target deadline
- Search, filter (category, priority, status), and sort (newest, oldest, priority, recently updated)
- View full ticket details, activity timeline, attachments, and public comment thread
- Edit or withdraw complaints while status is `Pending`
- **Escalate** urgent open tickets to `High` priority
- **Reopen** `Resolved` or `Rejected` tickets with a reason
- Submit **1–5 star rating and feedback** after resolution
- Manage profile details and change password securely

### Admin Portal (`/admin`)
- Real-time KPI cards: Total, Pending, In Progress, Resolved, Overdue (with escalated count), Average Resolution Time, and Average Rating
- Live **Chart.js** analytics powered by `/admin/api/analytics` (status breakdown, category bar chart, priority chart, 6-month submitted vs. resolved trend)
- **Staff Performance Overview** table (assigned, active, overdue, resolved, average rating, completion rate)
- View, search (by ticket ID/keyword), filter (category, priority, status, assignment, overdue/escalated), and sort all complaints
- Assign complaints to staff, update statuses, and add administrative remarks
- Post public comments or **internal-only notes** (hidden from regular users)
- Onboard staff accounts and toggle availability
- Search registered users and enable/disable accounts

### Staff Portal (`/staff`)
- Strictly isolated workspace displaying **only complaints assigned to that staff member**
- KPIs for Assigned, High Priority Open, Overdue Tasks, In Progress, Resolved, Average Rating, and Average Resolution Time
- Urgent High-Priority Queue sorted by SLA due date
- View attachments and internal notes, post comments, update progress (`In Progress`), add work remarks, and mark tickets `Resolved`

### Notifications & Security
- Topbar **Notification Bell Dropdown** with unread counter, quick **Mark all read**, and `/notifications/` center
- Automatic in-app notifications for new submissions, assignments, status changes, admin remarks, resolutions, escalations, reopens, comments, and feedback
- **Werkzeug `scrypt` password hashing** (plaintext passwords are never stored)
- **Forgot/Reset Password** using cryptographically random tokens stored only as **SHA-256 hashes**, 15-minute expiry, single-use, non-enumerating responses, and environment-based SMTP delivery
- **Password strength validation** (8+ chars, uppercase, lowercase, number, special character)
- **CSRF protection** via Flask-WTF on all state-changing forms
- **Sliding-window rate limiting** on login (`10 / 5 min`) and forgot-password (`5 / 15 min`), returning HTTP `429`
- **Role-based access control** + object-level ownership checks (`403 Forbidden` on unauthorized access)
- **Validated file uploads**: allowlist (`png, jpg, jpeg, gif, webp, pdf, txt, doc, docx`), 5 MB limit, magic-byte verification for images/PDFs, UUID disk filenames, and RBAC-checked download route
- Security response headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`) and `HttpOnly` / `SameSite=Lax` / `Secure` (prod) session cookies

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| Backend | Python 3, Flask 3.1, Gunicorn |
| Database & ORM | PostgreSQL (`psycopg` v3), SQLAlchemy 2, Flask-Migrate (Alembic) |
| Auth & Forms | Flask-Login, Flask-WTF, WTForms, email-validator, python-dotenv |
| Frontend | HTML5, CSS3, JavaScript (ES6), Bootstrap 5.3, Bootstrap Icons |
| Charts & Analytics | Chart.js 4.4 |
| Testing | pytest |
| Deployment | Render (Python Web Service + Managed PostgreSQL) |

---

## Project Architecture

ResolveIT follows the **Flask Application Factory + Blueprints + Service Layer** pattern:

- `routes/` — HTTP controllers handling auth checks, forms, redirects, and template rendering
- `services/` — Reusable business logic (complaint lifecycle, analytics, notifications, SMTP reset tokens, rate limiting, file uploads)
- `models.py` — SQLAlchemy ORM schema, foreign keys, `CHECK` constraints, and helper properties
- `forms.py` — Server-side validation and CSRF-protected forms
- `templates/` & `static/` — Jinja2 views, responsive sidebar layout, CSS design tokens, and Chart.js loader
- `migrations/` — Version-controlled Alembic schema migrations

```text
ResolveIT-Complaint-Management-System/
├── app/
│   ├── __init__.py               # App factory, extensions, security headers, CLI commands
│   ├── config.py                 # Development, Testing, and Production configs
│   ├── decorators.py             # @admin_required, @staff_required, @user_required
│   ├── extensions.py             # db, migrate, login_manager, csrf
│   ├── forms.py                  # Flask-WTF forms & email normalization
│   ├── models.py                 # 9 relational SQLAlchemy models
│   ├── routes/
│   │   ├── main.py               # Landing page & /health endpoint
│   │   ├── auth.py               # Register, login, logout, forgot/reset password, profile
│   │   ├── user.py               # User dashboard & complaint CRUD
│   │   ├── admin.py              # Admin triage, staff/user mgmt, analytics API
│   │   ├── staff.py              # Staff assigned-tickets workspace
│   │   ├── tickets.py            # Shared comments, attachments, escalate, reopen, feedback
│   │   └── notifications.py      # Notification center & read/unread endpoints
│   ├── services/
│   │   ├── analytics.py          # Live KPI & Chart.js queries
│   │   ├── complaints.py         # Ticket ID generation, lifecycle updates, sorting/filtering
│   │   ├── email.py              # SHA-256 reset tokens & env-based SMTP delivery
│   │   ├── notifications.py      # In-app notification triggers & queries
│   │   ├── security.py           # Password strength validator & rate limiter
│   │   └── uploads.py            # Extension, size, magic-byte & UUID upload handler
│   ├── static/
│   │   ├── css/style.css
│   │   ├── js/app.js
│   │   ├── js/charts.js
│   │   └── img/favicon.svg
│   └── templates/
│       ├── base.html
│       ├── public_base.html
│       ├── main/
│       ├── auth/
│       ├── user/
│       ├── admin/
│       ├── staff/
│       ├── notifications/
│       ├── components/
│       └── errors/
├── migrations/                   # Flask-Migrate / Alembic migrations
├── screenshots/                  # Application screenshots
├── tests/                        # Automated pytest suite (28 tests)
├── .env.example                  # Placeholder environment configuration
├── .gitignore
├── .python-version
├── Procfile
├── render.yaml
├── requirements.txt
├── run.py
├── seed.py                       # Optional env-based admin bootstrap & local demo seeder
├── README.md
└── INTERVIEW_GUIDE.md
```

---

## Database Schema

Nine normalized tables managed by SQLAlchemy and Alembic:

1. `users` — Accounts for User, Staff, and Admin roles (`email` unique & indexed, `role` `CHECK`)
2. `staff` — Extended profile (`1:1` unique FK `user_id → users.id`, unique `employee_code`)
3. `complaints` — Tickets (`ticket_id` unique & indexed, `category`/`priority`/`status` `CHECK`, `due_at`, `is_escalated`, `escalated_at`, `escalation_reason`, `reopened_count`, `resolved_at`)
4. `complaint_updates` — Audit timeline entries for every lifecycle event
5. `password_reset_tokens` — SHA-256 hashed single-use reset tokens (`expires_at`, `used_at`)
6. `notifications` — In-app notifications (`is_read`, `category`, optional FK `complaint_id`)
7. `complaint_attachments` — Attachment metadata & UUID disk filenames
8. `complaint_comments` — Communication thread messages (`is_internal` flag)
9. `complaint_feedback` — Unique post-resolution rating (`1–5` `CHECK`) and optional comment

---

## Installation & Setup (Windows)

### 1. Clone the repository
```powershell
git clone https://github.com/ayushmishra0919-ai/ResolveIT-Complaint-Management-System.git
cd ResolveIT-Complaint-Management-System
```

### 2. Create and activate a virtual environment
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies
```powershell
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Set up PostgreSQL
1. Install PostgreSQL and ensure the service is running.
2. Open **psql** or **pgAdmin** and create a database:
   ```sql
   CREATE DATABASE resolveit_db;
   ```

### 5. Configure environment variables
Copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
```
Edit `.env` with your own values (never commit `.env` to Git):
```env
FLASK_ENV=development
FLASK_APP=run.py
SECRET_KEY=replace-with-a-long-random-secret-key
DATABASE_URL=postgresql+psycopg://postgres:yourpassword@localhost:5432/resolveit_db
SESSION_COOKIE_SECURE=false

# Optional SMTP (leave MAIL_SERVER empty locally to print reset links in your terminal)
MAIL_SERVER=
MAIL_PORT=587
MAIL_USE_TLS=true
MAIL_USE_SSL=false
MAIL_USERNAME=
MAIL_PASSWORD=
MAIL_DEFAULT_SENDER=no-reply@resolveit.example
MAIL_DEV_CONSOLE_MODE=true
PASSWORD_RESET_EXPIRES_MINUTES=15
```
> If `DATABASE_URL` is omitted during local development, ResolveIT falls back to `instance/resolveit_dev.db` (SQLite) so you can run the app immediately without installing PostgreSQL first. Use PostgreSQL in production.

### 6. Run database migrations
```powershell
flask --app run.py db upgrade
```

### 7. Create a secure Admin account
No default admin credentials are hardcoded. Run:
```powershell
flask --app run.py init-admin
```
Enter your name, email, and strong password when prompted.

### 8. Run the application locally
```powershell
python run.py
```
Open **`http://127.0.0.1:5000`** in your browser. Health check is available at **`http://127.0.0.1:5000/health`**.

---

## Demo Workflow (User → Admin → Staff)

1. **User:** Register at `/auth/register`, sign in, and submit a complaint (optionally attach a PNG/JPG/PDF screenshot). Copy your unique ticket ID (`RIT-YYYY-XXXXXX`).
2. **Admin:** Sign in with the account created by `flask init-admin`, open the **Notification Bell**, inspect the Chart.js analytics dashboard, add a Staff member under **Staff Team**, then open the complaint to assign it to that Staff member (status automatically advances `Pending → In Progress`).
3. **Staff:** Sign in with the Staff email and password, view the assigned complaint on `/staff/dashboard`, review attachments/internal notes, post progress remarks, and mark the complaint **Resolved**.
4. **User:** Check notifications, view the complete activity timeline, submit a **1–5 star rating and feedback**, or **Reopen** the ticket if needed.
5. **Password Reset (all roles):** Click **Forgot password?** on `/auth/login`, enter your registered email, copy the one-time reset link from your local terminal (or email inbox when SMTP is configured), and set a strong new password.

---

## Key Routes & API Reference

| Method | Route | Role | Purpose |
| --- | --- | --- | --- |
| `GET` | `/` | Public | Landing page with live aggregate counts |
| `GET` | `/health` | Public | JSON health & DB connectivity check |
| `GET, POST` | `/auth/register` | Public | Standard user registration |
| `GET, POST` | `/auth/login` | Public | Rate-limited role-based sign-in |
| `POST` | `/auth/logout` | Any auth | CSRF-protected sign-out |
| `GET, POST` | `/auth/forgot-password` | Public | Rate-limited reset token request |
| `GET, POST` | `/auth/reset-password/<token>` | Public | Single-use password reset form |
| `GET, POST` | `/auth/profile` | Any auth | Profile update & Change Password |
| `GET` | `/user/dashboard` | User | User KPI summary & recent tickets |
| `GET, POST` | `/user/complaints/new` | User | Submit complaint with optional attachment |
| `GET` | `/user/complaints` | User | Search, filter & sort own complaints |
| `GET` | `/user/complaints/<id>` | User | Ticket details, comments, timeline, feedback |
| `GET, POST` | `/user/complaints/<id>/edit` | User | Edit own `Pending` complaint |
| `POST` | `/user/complaints/<id>/delete` | User | Withdraw own `Pending` complaint |
| `GET` | `/admin/dashboard` | Admin | KPIs, Chart.js charts & staff overview |
| `GET` | `/admin/analytics` | Admin | Detailed resolution & staff leaderboard |
| `GET` | `/admin/api/analytics` | Admin | JSON payload consumed by Chart.js |
| `GET` | `/admin/complaints` | Admin | Search, filter, SLA flags & sort all tickets |
| `GET, POST` | `/admin/complaints/<id>` | Admin | Assign staff, update status & remarks |
| `GET` | `/admin/users` | Admin | Search users & filter by role |
| `POST` | `/admin/users/<id>/toggle-status` | Admin | Enable/disable user account |
| `GET, POST` | `/admin/staff` | Admin | Create staff account & directory |
| `POST` | `/admin/staff/<id>/toggle-availability` | Admin | Toggle staff availability flag |
| `GET` | `/staff/dashboard` | Staff | Staff KPIs, urgent queue & assigned tickets |
| `GET` | `/staff/complaints` | Staff | Search, filter & sort assigned tickets |
| `GET, POST` | `/staff/complaints/<id>` | Staff | Update progress, add remarks & resolve |
| `POST` | `/tickets/<id>/comments` | Owner/Assigned/Admin | Post comment (internal note for Admin/Staff) |
| `POST` | `/tickets/<id>/attachments` | Owner/Assigned/Admin | Upload validated attachment |
| `GET` | `/tickets/<id>/attachments/<att_id>` | Owner/Assigned/Admin | Authorized file/image download |
| `POST` | `/tickets/<id>/escalate` | Owner/Admin | Escalate open ticket to High priority |
| `POST` | `/tickets/<id>/reopen` | Owner/Admin | Reopen resolved/rejected ticket |
| `POST` | `/tickets/<id>/feedback` | Owner | Submit 1–5 star rating after resolution |
| `GET` | `/notifications/` | Any auth | Notification center (all/unread) |
| `POST` | `/notifications/<id>/read` | Owner | Mark notification as read |
| `POST` | `/notifications/read-all` | Any auth | Mark all notifications as read |

---

## Testing

Run the automated `pytest` test suite (28 tests covering auth, CSRF, rate limiting, forgot/reset password, password strength, RBAC, uploads, internal comments, escalation, reopen, feedback, notifications, SLA overdue logic, DB constraints, and analytics):

```powershell
pytest -v
```

---

## Screenshots

The `screenshots/` directory contains captures of the core interface:
- `screenshots/landing.png` — Landing Page
- `screenshots/login.png` — Sign In Page
- `screenshots/user_dashboard.png` — User Dashboard
- `screenshots/admin_dashboard.png` — Admin Dashboard & Chart.js Analytics
- `screenshots/staff_dashboard.png` — Staff Workspace

![ResolveIT Landing Page](screenshots/landing.png)
![ResolveIT User Dashboard](screenshots/user_dashboard.png)
![ResolveIT Admin Dashboard](screenshots/admin_dashboard.png)
![ResolveIT Staff Dashboard](screenshots/staff_dashboard.png)

*(To update screenshots after UI changes, capture the updated views locally and replace the PNG files under `screenshots/`.)*

---

## Deployment on Render

This repository includes `render.yaml`, `Procfile`, and `.python-version`:

1. Push the repository to GitHub.
2. In Render, choose **New + → Blueprint** and connect `ResolveIT-Complaint-Management-System`.
3. Render provisions a **PostgreSQL** database (`resolveit-db`) and a **Python Web Service** (`resolveit-web`) wired to `DATABASE_URL` and a generated `SECRET_KEY`.
4. To enable real password reset emails in production, fill in the `MAIL_SERVER`, `MAIL_USERNAME`, `MAIL_PASSWORD`, and `MAIL_DEFAULT_SENDER` environment variables in Render (`MAIL_DEV_CONSOLE_MODE` is automatically set to `false`).
5. Start command runs migrations before starting Gunicorn:
   ```bash
   flask db upgrade && gunicorn "run:app" --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 60
   ```
6. After first deploy, open the Render **Shell** tab and create your admin account:
   ```bash
   flask --app run.py init-admin
   ```
7. Verify `/health` returns `{"status": "ok", "database": "connected"}`.

---

## License

Available for educational, portfolio, and organizational use.
