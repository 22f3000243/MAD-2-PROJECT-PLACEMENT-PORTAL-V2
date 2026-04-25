import csv
import io
import json
import os
import smtplib
import sqlite3
from datetime import UTC, datetime, timedelta
from email.mime.text import MIMEText
from pathlib import Path
from urllib.request import Request, urlopen

from celery_app import celery_app


def _db_path():
    root = Path(__file__).resolve().parent
    candidates = [
        root / "backend" / "instance" / "placement_portal.db",
        root / "instance" / "placement_portal.db",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def _connect_db():
    conn = sqlite3.connect(_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def _send_chat_message(text):
    webhook = os.getenv("GOOGLE_CHAT_WEBHOOK_URL", "").strip()
    if not webhook:
        return False

    payload = json.dumps({"text": text}).encode("utf-8")
    request = Request(webhook, data=payload, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=10) as response:  # nosec B310
        return 200 <= response.status < 300


def _send_email(subject, body, to_email):
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_password = os.getenv("SMTP_PASSWORD", "").strip()
    smtp_from = os.getenv("SMTP_FROM", smtp_user).strip()

    if not smtp_host or not smtp_from or not to_email:
        return False

    message = MIMEText(body, "html", "utf-8")
    message["Subject"] = subject
    message["From"] = smtp_from
    message["To"] = to_email

    with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
        server.starttls()
        if smtp_user and smtp_password:
            server.login(smtp_user, smtp_password)
        server.sendmail(smtp_from, [to_email], message.as_string())
    return True


@celery_app.task(name="tasks.dummy_async_task")
def dummy_async_task():
    message = "Dummy async task executed"
    print(message)
    return {"success": True, "message": message}


@celery_app.task(name="tasks.daily_scheduled_task")
def daily_scheduled_task():
    now = datetime.now(UTC)
    threshold = now + timedelta(days=3)

    with _connect_db() as conn:
        rows = conn.execute(
            """
            SELECT u.email AS student_email, u.name AS student_name, pd.title AS drive_title, pd.deadline AS deadline
            FROM user u
            JOIN application a ON a.student_id = u.id
            JOIN placement_drive pd ON pd.id = a.drive_id
            WHERE u.role = 'student'
              AND u.is_active = 1
              AND pd.status = 'approved'
              AND pd.deadline IS NOT NULL
            """
        ).fetchall()

    reminders = []
    for row in rows:
        try:
            deadline = datetime.fromisoformat(row["deadline"])
        except (TypeError, ValueError):
            continue
        if now <= deadline <= threshold:
            reminders.append(
                f"Reminder: {row['student_name']} ({row['student_email']}) - '{row['drive_title']}' closes on {deadline.isoformat()}"
            )

    if not reminders:
        message = "Daily reminder task executed: no upcoming deadlines"
        print(message)
        return {"success": True, "message": message, "count": 0}

    combined = "\n".join(reminders)
    chat_sent = _send_chat_message(combined)

    message = f"Daily reminders sent: {len(reminders)} items"
    print(message)
    return {"success": True, "message": message, "count": len(reminders), "chat_sent": chat_sent}


@celery_app.task(name="tasks.monthly_report_task")
def monthly_report_task():
    with _connect_db() as conn:
        total_drives = conn.execute("SELECT COUNT(*) AS c FROM placement_drive").fetchone()["c"]
        total_applied = conn.execute("SELECT COUNT(*) AS c FROM application").fetchone()["c"]
        total_selected = conn.execute("SELECT COUNT(*) AS c FROM application WHERE status = 'selected'").fetchone()["c"]

    generated_at = datetime.now(UTC).isoformat()
    html = f"""
    <html>
      <body>
        <h2>Monthly Placement Activity Report</h2>
        <p>Generated at: {generated_at}</p>
        <ul>
          <li>Drives conducted: {total_drives}</li>
          <li>Students applied: {total_applied}</li>
          <li>Students selected: {total_selected}</li>
        </ul>
      </body>
    </html>
    """

    admin_email = os.getenv("ADMIN_REPORT_EMAIL", "admin@portal.com")
    email_sent = _send_email("Monthly Placement Activity Report", html, admin_email)

    message = "Monthly report generated"
    print(message)
    return {
        "success": True,
        "message": message,
        "generated_at": generated_at,
        "email_sent": email_sent,
        "stats": {
            "drives_conducted": total_drives,
            "students_applied": total_applied,
            "students_selected": total_selected,
        },
    }


@celery_app.task(name="tasks.export_student_applications_task")
def export_student_applications_task(student_id):
    with _connect_db() as conn:
        rows = conn.execute(
            """
            SELECT a.student_id,
                   c.company_name,
                   pd.title AS drive_title,
                   a.status,
                   a.applied_at
            FROM application a
            JOIN placement_drive pd ON pd.id = a.drive_id
            JOIN company c ON c.id = pd.company_id
            WHERE a.student_id = ?
            ORDER BY a.applied_at DESC
            """,
            (student_id,),
        ).fetchall()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Student ID", "Company Name", "Drive Title", "Application Status", "Applied Date"])
    for row in rows:
        writer.writerow(
            [
                row["student_id"],
                row["company_name"],
                row["drive_title"],
                row["status"],
                row["applied_at"],
            ]
        )

    csv_content = output.getvalue()
    output.close()

    _send_chat_message(f"CSV export completed for student_id={student_id}")

    return {
        "success": True,
        "message": "CSV export completed",
        "filename": f"student_{student_id}_applications.csv",
        "csv_content": csv_content,
        "rows": len(rows),
    }
