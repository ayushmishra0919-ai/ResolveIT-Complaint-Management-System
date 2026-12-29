"""Optional local development seeding script.

Usage:
  1. Bootstrap an admin from environment variables (safe for production too):
       ADMIN_NAME="Admin" ADMIN_EMAIL="admin@org.edu" ADMIN_PASSWORD="StrongPassword!" python seed.py --admin-only
  2. Populate sample local-only records for testing charts/UI:
       python seed.py --demo

NOTE: Never run `--demo` on a live production database with hardcoded passwords.
"""

import argparse
import os
from datetime import datetime, timedelta, timezone

from app import create_app
from app.extensions import db
from app.models import Complaint, ComplaintUpdate, Staff, User


def ensure_admin_from_env() -> User | None:
    email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    password = os.environ.get("ADMIN_PASSWORD", "")
    name = os.environ.get("ADMIN_NAME", "System Administrator").strip()

    if not email or not password:
        print("Skipping admin creation: ADMIN_EMAIL and ADMIN_PASSWORD env vars not set.")
        return None

    existing = User.query.filter_by(email=email).first()
    if existing:
        print(f"Admin account already exists: {email}")
        return existing

    admin = User(
        full_name=name,
        email=email,
        role="admin",
        department="Administration",
    )
    admin.set_password(password)
    db.session.add(admin)
    db.session.commit()
    print(f"Created admin account: {email}")
    return admin


def seed_demo_data() -> None:
    """Populate realistic sample data in a LOCAL database for manual QA."""
    if os.environ.get("FLASK_ENV") == "production":
        raise RuntimeError("Refusing to seed demo data in production environment.")

    staff_password = os.environ.get("DEMO_STAFF_PASSWORD")
    user_password = os.environ.get("DEMO_USER_PASSWORD")
    if not staff_password or not user_password:
        raise RuntimeError(
            "Set DEMO_STAFF_PASSWORD and DEMO_USER_PASSWORD env vars before running --demo."
        )

    now = datetime.now(timezone.utc)

    # Create sample staff
    staff_specs = [
        ("Arjun Verma", "arjun.staff@resolveit.example", "EMP-101", "Internet/Wi-Fi", "IT & Networking"),
        ("Meera Nair", "meera.staff@resolveit.example", "EMP-102", "Electricity", "Electrical Ops"),
        ("Rohan Kulkarni", "rohan.staff@resolveit.example", "EMP-103", "Infrastructure", "Facilities"),
    ]
    staff_records = []
    for name, email, code, spec, dept in staff_specs:
        user = User.query.filter_by(email=email).first()
        if not user:
            user = User(full_name=name, email=email, role="staff", department=dept, phone="9876543210")
            user.set_password(staff_password)
            db.session.add(user)
            db.session.flush()
            st = Staff(user_id=user.id, employee_code=code, specialization=spec, department=dept)
            db.session.add(st)
            db.session.flush()
        else:
            st = user.staff_profile
        staff_records.append(st)

    # Create sample users
    user_specs = [
        ("Ananya Sharma", "ananya@resolveit.example", "Computer Science"),
        ("Vikram Patel", "vikram@resolveit.example", "Electronics"),
    ]
    user_records = []
    for name, email, dept in user_specs:
        user = User.query.filter_by(email=email).first()
        if not user:
            user = User(full_name=name, email=email, role="user", department=dept, phone="9123456780")
            user.set_password(user_password)
            db.session.add(user)
            db.session.flush()
        user_records.append(user)

    if Complaint.query.count() > 0:
        db.session.commit()
        print("Complaints already exist; skipping sample complaint seeding.")
        return

    samples = [
        ("RIT-2026-DEMO01", "Wi-Fi dropping repeatedly in Lab 302", "Students lose connectivity every 10 minutes during practical sessions.", "Internet/Wi-Fi", "High", "Resolved", "Academic Block A, Room 302", user_records[0], staff_records[0], 68, 52),
        ("RIT-2026-DEMO02", "Flickering LED panels in Seminar Hall", "Three ceiling panels near the podium flicker constantly.", "Electricity", "Medium", "In Progress", "Main Building, Hall B", user_records[1], staff_records[1], 14, None),
        ("RIT-2026-DEMO03", "Projector HDMI port not detecting laptops", "The HDMI cable in Lecture Room 105 shows no signal on multiple laptops.", "Technical Issue", "High", "Pending", "Block C, Room 105", user_records[0], None, 4, None),
        ("RIT-2026-DEMO04", "Broken window latch on 2nd floor corridor", "Window swings open during heavy wind near staircase.", "Infrastructure", "Medium", "Resolved", "Hostel Block 2", user_records[1], staff_records[2], 120, 94),
        ("RIT-2026-DEMO05", "AC unit leaking water in Library", "Water is dripping onto reading desks near shelf C4.", "Infrastructure", "High", "In Progress", "Central Library, 1st Floor", user_records[0], staff_records[2], 22, None),
        ("RIT-2026-DEMO06", "Biometric scanner unresponsive at gate", "Staff entry terminal takes 5-6 retries to recognize fingerprints.", "Technical Issue", "Medium", "Resolved", "North Gate Entry", user_records[1], staff_records[0], 210, 196),
        ("RIT-2026-DEMO07", "Duplicate parking pass request", "Submitted under wrong category; please disregard.", "Other", "Low", "Rejected", "Admin Office", user_records[0], None, 96, None),
        ("RIT-2026-DEMO08", "Low voltage sockets in Physics Lab", "Power strips trip when oscilloscopes are connected simultaneously.", "Electricity", "High", "Pending", "Science Wing, Lab 201", user_records[1], None, 2, None),
        ("RIT-2026-DEMO09", "Campus portal slow during registration", "Page load exceeds 15 seconds when checking exam timetables.", "Internet/Wi-Fi", "Low", "Resolved", "Campus Network", user_records[0], staff_records[0], 720, 680),
        ("RIT-2026-DEMO10", "Water cooler filter replacement due", "Water flow is slow and tastes metallic near canteen entrance.", "Other", "Medium", "Resolved", "Student Canteen", user_records[1], staff_records[2], 1100, 1060),
        ("RIT-2026-DEMO11", "Ethernet port dead at workstation 14", "No link light observed when plugging patch cable into desk port.", "Internet/Wi-Fi", "Medium", "Resolved", "CS Lab 1", user_records[0], staff_records[0], 1500, 1480),
        ("RIT-2026-DEMO12", "Corridor emergency light battery weak", "Emergency lamp stays on for only 5 minutes during power outage.", "Electricity", "High", "Resolved", "Block B, Floor 3", user_records[1], staff_records[1], 2200, 2170),
    ]

    for ticket, title, desc, cat, pri, status, loc, owner, staff_member, age_hrs, res_age_hrs in samples:
        created = now - timedelta(hours=age_hrs)
        resolved = (now - timedelta(hours=res_age_hrs)) if res_age_hrs is not None else None
        c = Complaint(
            ticket_id=ticket,
            title=title,
            description=desc,
            category=cat,
            priority=pri,
            status=status,
            location=loc,
            user_id=owner.id,
            assigned_staff_id=staff_member.id if staff_member else None,
            admin_remarks="Reviewed by administration." if status != "Pending" else None,
            created_at=created,
            updated_at=resolved or created,
            resolved_at=resolved,
        )
        db.session.add(c)
        db.session.flush()
        db.session.add(
            ComplaintUpdate(
                complaint_id=c.id,
                updated_by_id=owner.id,
                action="Submitted",
                new_status="Pending",
                remarks=f"Complaint submitted under {cat} ({pri} priority).",
                created_at=created,
            )
        )
        if staff_member:
            db.session.add(
                ComplaintUpdate(
                    complaint_id=c.id,
                    updated_by_id=staff_member.user_id,
                    action="Assigned",
                    old_status="Pending",
                    new_status="In Progress",
                    remarks=f"Assigned to {staff_member.user.full_name} ({staff_member.specialization}).",
                    created_at=created + timedelta(hours=2),
                )
            )
        if status == "Resolved" and resolved:
            db.session.add(
                ComplaintUpdate(
                    complaint_id=c.id,
                    updated_by_id=staff_member.user_id if staff_member else owner.id,
                    action="Resolved",
                    old_status="In Progress",
                    new_status="Resolved",
                    remarks="Issue diagnosed, repaired, and verified working.",
                    created_at=resolved,
                )
            )
        elif status == "Rejected":
            db.session.add(
                ComplaintUpdate(
                    complaint_id=c.id,
                    updated_by_id=owner.id,
                    action="Rejected",
                    old_status="Pending",
                    new_status="Rejected",
                    remarks="Closed as duplicate request.",
                    created_at=created + timedelta(hours=4),
                )
            )

    db.session.commit()
    print(f"Seeded {len(samples)} sample complaints.")


def main() -> None:
    parser = argparse.ArgumentParser(description="ResolveIT database setup utility")
    parser.add_argument("--admin-only", action="store_true", help="Create admin from env vars")
    parser.add_argument("--demo", action="store_true", help="Seed local demo records")
    args = parser.parse_args()

    app = create_app()
    with app.app_context():
        db.create_all()
        ensure_admin_from_env()
        if args.demo:
            seed_demo_data()


if __name__ == "__main__":
    main()
