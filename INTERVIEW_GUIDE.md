# ResolveIT — Interview Preparation Guide (Fresher-Friendly)

Use this guide to confidently explain **ResolveIT** in Python, Flask, Backend, or Full-Stack Developer interviews.

---

## 1. What is ResolveIT?
**Answer:**
ResolveIT is a full-stack web application built with **Python Flask** and **PostgreSQL** that allows organizations (like colleges or offices) to register, assign, track, and resolve complaints transparently. It has three separate role-based dashboards: **User**, **Staff**, and **Admin**, plus live analytics powered by **Chart.js**.

## 2. What real-world problem does it solve?
**Answer:**
In many colleges and offices, complaints about Wi-Fi, electricity, broken projectors, or maintenance are reported verbally, on paper, or in unorganized WhatsApp groups. That leads to lost requests, no accountability, and zero visibility into status.

ResolveIT solves this by:
- Giving every complaint a **unique Ticket ID** (`RIT-2026-A3F9C2`)
- Keeping a **timestamped history timeline** of every action
- Separating permissions so **Admins** triage and assign, **Staff** resolve only their assigned issues, and **Users** track their own tickets
- Showing **real-time analytics** so management can spot bottlenecks (e.g., high Electricity complaints or slow resolution times)

## 3. Why did you choose Python Flask?
**Answer:**
- **Lightweight & modular:** Flask doesn't force rigid boilerplate. Using Blueprints and an Application Factory (`create_app`), I cleanly separated routes, models, forms, and business logic.
- **Beginner-friendly & readable:** Easy to maintain, test with `pytest`, and extend.
- **Strong ecosystem:** Pairs seamlessly with SQLAlchemy (ORM), Flask-Login (sessions), Flask-WTF (CSRF & validation), and Flask-Migrate (Alembic migrations).

## 4. Why PostgreSQL instead of SQLite or Excel?
**Answer:**
- **Relational integrity:** Foreign keys and `CHECK` constraints guarantee data validity (e.g., status can only be `Pending`, `In Progress`, `Resolved`, or `Rejected`).
- **Concurrency:** Multiple users, staff, and admins can submit and update complaints at the same time safely.
- **Production-ready:** Supported natively on cloud platforms like Render with managed backups and SSL.
- SQLite is only used in automated unit tests (`sqlite:///:memory:`) and optional local fallback.

## 5. What is CRUD? Where is it used in ResolveIT?
**Answer:**
**CRUD** stands for **Create, Read, Update, Delete** — the four basic database operations:
- **Create:** User registers (`POST /auth/register`), User submits a complaint (`POST /user/complaints/new`), Admin adds staff (`POST /admin/staff`).
- **Read:** Viewing dashboards, searching/filtering tickets, reading the complaint history timeline, and fetching analytics JSON (`GET /admin/api/analytics`).
- **Update:** User edits a pending complaint, Admin assigns staff or changes status, Staff posts work remarks and resolves tickets.
- **Delete:** User withdraws a pending complaint, Admin deletes invalid tickets.

## 6. What is SQLAlchemy (and ORM)?
**Answer:**
An **ORM (Object-Relational Mapper)** lets us work with database tables as regular Python classes and rows as Python objects instead of writing raw SQL strings everywhere.
For example:
```python
complaint = Complaint.query.filter_by(ticket_id="RIT-2026-A3F9C2").first()
```
Key benefits:
1. **Prevents SQL injection** because SQLAlchemy uses parameterized queries under the hood.
2. **Database portability:** The same models work on both PostgreSQL (production) and SQLite (tests).
3. **Clean relationships:** `complaint.updates` automatically returns the complaint's audit timeline.

## 7. How does Authentication work?
**Answer:**
1. **Registration:** When a user registers, we validate inputs with `Flask-WTF`, hash the password using **Werkzeug** (`generate_password_hash`), and store only the **hash** in PostgreSQL — never the plaintext password.
2. **Login:** We look up the user by email and verify the password with `check_password_hash`. If valid and the account is active, `Flask-Login`'s `login_user()` stores the user's ID in a signed, `HttpOnly`, `SameSite=Lax` session cookie.
3. **Logout:** `logout_user()` clears the session on a `POST` request protected by a CSRF token.

## 8. How does Role-Based Access Control (RBAC) work?
**Answer:**
Every account has a `role` column (`user`, `staff`, or `admin`). I wrote custom decorators in `app/decorators.py`:
```python
def role_required(*allowed_roles):
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapped_view(*args, **kwargs):
            if current_user.role not in allowed_roles:
                abort(403)
            return view_func(*args, **kwargs)
        return wrapped_view
    return decorator
```
In addition, object-level checks prevent horizontal privilege escalation:
- A **User** gets `403` if they request another user's complaint ID.
- A **Staff** member gets `403` if they request a ticket not assigned to their `staff.id`.

## 9. How are complaints assigned to staff?
**Answer:**
1. The Admin opens a complaint detail page and picks a specialist from the staff dropdown.
2. `apply_admin_update()` updates `complaint.assigned_staff_id` to the staff record's primary key.
3. If the complaint was still `Pending`, it automatically transitions to `In Progress`.
4. An entry (`action="Assigned"`) is written to `complaint_updates` for the audit trail.
5. The complaint immediately appears in that staff member's dashboard and nowhere else.

## 10. How does complaint status tracking work?
**Answer:**
Every ticket follows a clear lifecycle: `Pending → In Progress → Resolved` (or `Rejected` by Admin).
Whenever status changes:
1. `complaints.status` and `complaints.updated_at` are updated.
2. When marked `Resolved`, `complaints.resolved_at` is stamped so we can compute resolution time in hours (`complaint.resolution_hours`).
3. A new row is inserted into `complaint_updates` capturing `action`, `old_status`, `new_status`, `remarks`, `updated_by_id`, and `created_at`.

## 11. Explain the database relationships
**Answer:**
- **`users` ↔ `staff` (One-to-One):** A regular user has no row in `staff`. A staff user has exactly one `Staff` profile linked via unique `staff.user_id`.
- **`users` ↔ `complaints` (One-to-Many):** One user can submit many complaints (`complaints.user_id`).
- **`staff` ↔ `complaints` (One-to-Many, Optional):** One staff member can be assigned many complaints (`complaints.assigned_staff_id`, nullable for unassigned tickets). Using `ON DELETE SET NULL` ensures complaints aren't deleted if a staff profile is removed.
- **`complaints` ↔ `complaint_updates` (One-to-Many):** Every complaint has many timeline updates (`complaint_updates.complaint_id`, `ON DELETE CASCADE` deletes history when a ticket is deleted).

## 12. Explain the project architecture
**Answer:**
I used the **Flask Application Factory + Blueprints + Service Layer** pattern:
- **`routes/` (Controller layer):** Handles HTTP requests, auth checks, flash messages, and template rendering.
- **`services/` (Business logic layer):** Pure reusable functions like `create_complaint()`, `apply_admin_update()`, and `get_admin_analytics()`. Keeps routes short and easy to test.
- **`models.py` (Data layer):** SQLAlchemy schema, constraints, and helper properties.
- **`forms.py` (Validation & CSRF layer):** Validates every field server-side before hitting the database.
- **`templates/` & `static/` (Presentation layer):** Jinja2 templates, Bootstrap 5 UI, custom CSS design tokens, and Chart.js visualizations.

## 13. Explain important Python and SQL concepts used

### Unique Ticket ID Generator (`app/services/complaints.py`)
```python
def generate_ticket_id() -> str:
    year = datetime.now(timezone.utc).year
    for _ in range(25):
        suffix = secrets.token_hex(3).upper()
        candidate = f"RIT-{year}-{suffix}"
        if not Complaint.query.filter_by(ticket_id=candidate).first():
            return candidate
```
Why `secrets`? It generates cryptographically strong random hex characters, and checking uniqueness prevents collisions alongside PostgreSQL's `UNIQUE` index on `ticket_id`.

### Real-Database Aggregation (`app/services/analytics.py`)
```sql
SELECT status, COUNT(id)
FROM complaints
GROUP BY status;
```
Written via SQLAlchemy:
```python
db.session.query(Complaint.status, func.count(Complaint.id)).group_by(Complaint.status).all()
```
This returns exact live counts from PostgreSQL, serialized as JSON at `/admin/api/analytics`, which Chart.js fetches and draws interactively.

### CSRF Protection
Every POST form renders `{{ form.hidden_tag() }}` (a hidden cryptographic token tied to the user's session). If a malicious third-party site tries to submit a fake POST request on the user's behalf, Flask-WTF rejects it with `400 Bad Request`.

## 14. Bonus Questions Interviewers Often Ask
- **How do you handle database schema changes without losing data?**  
  Using **Flask-Migrate (Alembic)** (`flask db migrate` and `flask db upgrade`). Migrations version-control schema changes like Git version-controls code.
- **How do you protect secrets like `SECRET_KEY` and `DATABASE_URL`?**  
  They are loaded from environment variables (`.env` locally, Render env vars in production) and `.env` is excluded via `.gitignore`. Only `.env.example` (with placeholder values) is pushed to GitHub.
- **How did you test the application?**  
  With **21 automated `pytest` tests** covering registration, hashing, CSRF, open-redirect protection, RBAC, complaint CRUD, staff isolation, DB integrity constraints, and live analytics accuracy.
