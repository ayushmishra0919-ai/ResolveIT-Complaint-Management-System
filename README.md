# ResolveIT — Smart Complaint & Issue Management System

A full-stack, role-based complaint and issue tracking web application built with **Python 3, Flask, PostgreSQL, SQLAlchemy, Flask-Login, Flask-WTF, Bootstrap 5, and Chart.js**.

Designed for colleges, offices, and organizations to streamline reporting, assignment, tracking, resolution, and real-time analytics of technical, electrical, internet/Wi-Fi, infrastructure, and general issues.

---

## Features

### Role-Based Portals
- **User Dashboard**
  - Self-registration and secure login/logout
  - Submit new complaints with category, priority, location, and detailed description
  - Automatic unique Ticket ID generation (e.g., `RIT-2026-A3F9C2`)
  - Search & filter complaints by ticket ID, keyword, category, priority, and status
  - View complete complaint details and immutable timestamped history timeline
  - Edit or withdraw complaints while status is `Pending`
- **Admin Dashboard**
  - Real-time KPI cards (Total, Pending, In Progress, Resolved, Rejected, Resolution Rate)
  - Live **Chart.js** visualizations sourced directly from PostgreSQL/SQLAlchemy
  - View, search (by ticket ID), and filter all complaints across the organization
  - Onboard staff accounts and toggle staff availability
  - Assign complaints to staff, change statuses, and add administrative remarks
  - View registered users and enable/disable accounts
  - Monitor staff resolution performance leaderboard and average resolution time
- **Staff Dashboard**
  - Strictly isolated view showing **only assigned complaints**
  - View complaint details, reporter contact info, and admin instructions
  - Post work remarks, update progress (`In Progress`), and mark tickets as `Resolved`
  - Blocked (`403 Forbidden`) from viewing unassigned/other staff tickets or admin pages

### Security
- Werkzeug password hashing (never stores plaintext passwords)
- Global **CSRF protection** via Flask-WTF on all state-changing forms
- Role-based access control decorators (`@admin_required`, `@staff_required`, `@user_required`)
- Secure session cookie configuration (`HttpOnly`, `SameSite=Lax`, `Secure` in production)
- SQL injection protection via SQLAlchemy parameterized ORM queries
- Safe redirect validation (prevents open-redirect vulnerabilities)
- Security response headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`)
- Environment-based secrets and admin bootstrap (no default credentials exposed)

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| Backend | Python 3, Flask 3.1, Gunicorn |
| Database | PostgreSQL (via `psycopg` v3), SQLAlchemy 2, Flask-Migrate (Alembic) |
| Auth & Forms | Flask-Login, Flask-WTF, WTForms, email-validator |
| Frontend | HTML5, CSS3, JavaScript (ES6), Bootstrap 5.3, Bootstrap Icons |
| Analytics | Chart.js 4.4 (fed by `/admin/api/analytics` JSON endpoint) |
| Testing | pytest |
| Deployment | Render (Web Service + Managed PostgreSQL) |

---

## Project Structure

```text
ResolveIT/
├── app/
│   ├── __init__.py             # App factory, extensions, security headers, CLI commands
│   ├── config.py               # Development, Testing, and Production configs
│   ├── extensions.py           # Shared db, migrate, login_manager, csrf instances
│   ├── models.py               # User, Staff, Complaint, ComplaintUpdate ORM models
│   ├── forms.py                # Flask-WTF forms with server-side validation
│   ├── decorators.py           # Role-based access control decorators
│   ├── services/
│   │   ├── complaints.py       # Ticket generation, lifecycle updates, audit logging
│   │   └── analytics.py        # Real-DB KPI & Chart.js aggregation queries
│   ├── routes/
│   │   ├── main.py             # Landing page & /health endpoint
│   │   ├── auth.py             # Register, login, logout, profile & password change
│   │   ├── user.py             # User dashboard & complaint CRUD
│   │   ├── admin.py            # Admin triage, staff/user mgmt, analytics API
│   │   └── staff.py            # Staff assigned-tickets workspace
│   ├── templates/              # Jinja2 templates (public, auth, user, admin, staff, errors)
│   └── static/
│       ├── css/style.css       # Modern SaaS design system & responsive sidebar
│       ├── js/app.js           # UI interactions (drawer, copy ticket, confirmations)
│       ├── js/charts.js        # Chart.js renderer fetching live API data
│       └── img/favicon.svg     # Vector brand mark
├── migrations/                 # Flask-Migrate / Alembic database migrations
├── tests/                      # Automated pytest test suite (21 tests)
├── screenshots/                # Application UI screenshots
├── .env.example                # Environment variable template (no secrets)
├── .python-version             # Python runtime pin for Render
├── Procfile                    # Production Gunicorn command
├── render.yaml                 # Render Infrastructure-as-Code Blueprint
├── requirements.txt            # Python dependencies
├── run.py                      # WSGI entry point
├── seed.py                     # Optional env-based admin bootstrap & local demo seeder
├── README.md
└── INTERVIEW_GUIDE.md          # Beginner-friendly interview prep guide
```

---

## Database Schema

Four normalized relational tables managed by SQLAlchemy & Alembic:

1. **`users`** — Accounts for Users, Staff, and Admins
   - `id` (PK), `full_name`, `email` (unique, indexed), `password_hash`, `role` (`CHECK` in `user`/`admin`/`staff`), `department`, `phone`, `is_active_account`, `created_at`, `updated_at`
2. **`staff`** — Extended profile for Staff members (`1:1` with `users`)
   - `id` (PK), `user_id` (FK -> `users.id`, unique, `ON DELETE CASCADE`), `employee_code` (unique, indexed), `specialization`, `department`, `is_available`, `created_at`, `updated_at`
3. **`complaints`** — Submitted complaint tickets
   - `id` (PK), `ticket_id` (unique, indexed), `title`, `description`, `category` (`CHECK`), `priority` (`CHECK`), `status` (`CHECK`), `location`, `user_id` (FK -> `users.id`, `ON DELETE CASCADE`), `assigned_staff_id` (FK -> `staff.id`, `ON DELETE SET NULL`), `admin_remarks`, `resolved_at`, `created_at`, `updated_at`
4. **`complaint_updates`** — Immutable audit history timeline
   - `id` (PK), `complaint_id` (FK -> `complaints.id`, `ON DELETE CASCADE`), `updated_by_id` (FK -> `users.id`, `ON DELETE SET NULL`), `action`, `old_status`, `new_status`, `remarks`, `created_at`

```text
users (1) ──────── (0..1) staff
  │                        │
  │ (1:N submitted)        │ (1:N assigned)
  ▼                        ▼
complaints (1) ─── (N) complaint_updates
```

---

## Local Setup & Installation

### 1. Clone the repository
```bash
git clone https://github.com/ayushmishra0919-ai/ResolveIT-Complaint-Management-System.git
cd ResolveIT-Complaint-Management-System
```

### 2. Create a virtual environment & install dependencies
```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure environment variables
Copy `.env.example` to `.env` and set your PostgreSQL URL and secret key:
```bash
cp .env.example .env
```
Example `.env`:
```env
FLASK_ENV=development
FLASK_APP=run.py
SECRET_KEY=your-long-random-secret-key
DATABASE_URL=postgresql+psycopg://postgres:yourpassword@localhost:5432/resolveit_db
SESSION_COOKIE_SECURE=false
```
*(If `DATABASE_URL` is omitted during local development, ResolveIT safely falls back to `instance/resolveit_dev.db` SQLite for quick exploration. Always use PostgreSQL in production.)*

### 4. Apply database migrations
```bash
flask --app run.py db upgrade
```

### 5. Create a secure Admin account
Never hardcode credentials. Create your admin account interactively or via environment variables:
```bash
flask --app run.py init-admin
```
Or non-interactively:
```bash
ADMIN_NAME="Admin" ADMIN_EMAIL="admin@org.edu" ADMIN_PASSWORD="StrongPassword!" python seed.py --admin-only
```

### 6. Run the development server
```bash
python run.py
```
Open `http://127.0.0.1:5000` in your browser.

---

## Running Tests

Run the automated pytest suite covering authentication, CSRF protection, RBAC, complaint CRUD, staff isolation, DB constraints, and analytics accuracy:

```bash
pytest -v
```

---

## Screenshots

### Landing Page
![ResolveIT Landing Page](screenshots/landing.png)

### User Dashboard
![ResolveIT User Dashboard](screenshots/user_dashboard.png)

### Admin Dashboard & Live Chart.js Analytics
![ResolveIT Admin Dashboard](screenshots/admin_dashboard.png)

### Staff Workspace
![ResolveIT Staff Dashboard](screenshots/staff_dashboard.png)

### Sign In
![ResolveIT Sign In](screenshots/login.png)

---

## Deployment on Render

This repository includes a ready-to-use `render.yaml` Blueprint and `Procfile`.

1. Push the repository to GitHub.
2. In Render, click **New + → Blueprint** and select `ResolveIT-Complaint-Management-System`.
3. Render automatically provisions:
   - **PostgreSQL database** (`resolveit-db`)
   - **Python Web Service** (`resolveit-web`) with `DATABASE_URL`, `SECRET_KEY`, `FLASK_ENV=production`, and `SESSION_COOKIE_SECURE=true`
4. Build command:
   ```bash
   pip install --upgrade pip && pip install -r requirements.txt
   ```
5. Start command (runs migrations automatically before Gunicorn):
   ```bash
   flask db upgrade && gunicorn "run:app" --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 60
   ```
6. After first deploy, open the Render **Shell** tab and initialize your admin account securely:
   ```bash
   flask --app run.py init-admin
   ```
7. Verify health check at `https://<your-app>.onrender.com/health` (`{"status": "ok", "database": "connected"}`).

---

## License

Built for educational, portfolio, and organizational use.
