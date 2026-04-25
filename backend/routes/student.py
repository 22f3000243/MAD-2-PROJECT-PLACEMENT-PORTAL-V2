import csv
import io
from datetime import datetime
from functools import wraps

from flask import Blueprint, jsonify
from flask import request
from celery.result import AsyncResult
from flask_jwt_extended import get_jwt_identity, jwt_required

from cache_ext import cache
from celery_app import celery_app
from models import Application, Company, PlacementDrive, User, db


student_bp = Blueprint("student", __name__, url_prefix="/student")


def json_error(message, status_code=400):
    return jsonify({"success": False, "message": message}), status_code


def get_current_user():
    user_id = get_jwt_identity()
    return db.session.get(User, int(user_id)) if user_id is not None else None


def role_required(*allowed_roles):
    def decorator(fn):
        @wraps(fn)
        @jwt_required()
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if not user:
                return json_error("User not found", 404)
            if user.role not in allowed_roles:
                return json_error("Access denied", 403)
            if not user.is_active:
                return json_error("Account is deactivated", 403)
            return fn(user, *args, **kwargs)

        return wrapper

    return decorator


@student_bp.route("/drives", methods=["GET"])
@role_required("student")
@cache.cached(timeout=60, query_string=True)
def student_view_drives(current_user):
    q = (request.args.get("q") or "").strip().lower()
    now = datetime.utcnow()
    drives = (
        PlacementDrive.query.join(Company, PlacementDrive.company_id == Company.id)
        .filter(PlacementDrive.status == "approved")
        .filter(Company.status == "approved")
        .filter((PlacementDrive.deadline.is_(None)) | (PlacementDrive.deadline >= now))
        .order_by(PlacementDrive.created_at.desc())
        .all()
    )
    if q:
        drives = [
            d
            for d in drives
            if q in (d.title or "").lower()
            or q in (d.location or "").lower()
            or q in (d.company.company_name.lower() if d.company else "")
            or q in (d.eligibility or "").lower()
        ]
    return jsonify({"success": True, "data": [d.to_dict() for d in drives]})


@student_bp.route("/profile", methods=["GET"])
@role_required("student")
def get_student_profile(current_user):
    return jsonify({"success": True, "data": current_user.to_dict()})


@student_bp.route("/profile", methods=["PUT"])
@role_required("student")
def update_student_profile(current_user):
    data = request.get_json() or {}
    name = data.get("name")
    password = data.get("password")
    resume_url = data.get("resume_url")

    if isinstance(name, str) and name.strip():
        current_user.name = name.strip()

    if isinstance(password, str) and password.strip():
        current_user.set_password(password.strip())

    if resume_url is not None:
        current_user.resume_url = (resume_url or "").strip() or None

    db.session.commit()
    cache.clear()
    return jsonify({"success": True, "message": "Profile updated", "data": current_user.to_dict()})


@student_bp.route("/drives/<int:drive_id>/apply", methods=["POST"])
@role_required("student")
def student_apply(current_user, drive_id):
    drive = db.session.get(PlacementDrive, drive_id)
    if not drive or drive.status != "approved":
        return json_error("Drive not available for application", 404)

    if drive.deadline and drive.deadline < datetime.utcnow():
        return json_error("Application deadline has passed", 400)

    existing = Application.query.filter_by(student_id=current_user.id, drive_id=drive_id).first()
    if existing:
        return json_error("You have already applied for this drive", 409)

    application = Application(student_id=current_user.id, drive_id=drive_id, status="applied")
    db.session.add(application)
    db.session.commit()
    cache.clear()

    return (
        jsonify(
            {
                "success": True,
                "message": "Application submitted successfully",
                "data": application.to_dict(),
            }
        ),
        201,
    )


@student_bp.route("/applications", methods=["GET"])
@role_required("student")
def student_applications(current_user):
    applications = (
        Application.query.filter_by(student_id=current_user.id)
        .order_by(Application.applied_at.desc())
        .all()
    )
    return jsonify({"success": True, "data": [a.to_dict() for a in applications]})


@student_bp.route("/export_csv", methods=["GET"])
@role_required("student")
def export_student_applications(current_user):
    applications = (
        Application.query.filter_by(student_id=current_user.id)
        .order_by(Application.applied_at.desc())
        .all()
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Application ID", "Drive", "Company", "Status", "Applied At"])

    for app_row in applications:
        writer.writerow(
            [
                app_row.id,
                app_row.drive.title if app_row.drive else "",
                app_row.drive.company.company_name if app_row.drive and app_row.drive.company else "",
                app_row.status,
                app_row.applied_at.isoformat(),
            ]
        )

    csv_data = output.getvalue()
    output.close()

    return jsonify(
        {
            "success": True,
            "data": {
                "filename": "student_applications.csv",
                "csv_content": csv_data,
            },
        }
    )


@student_bp.route("/export_csv/start", methods=["POST"])
@role_required("student")
def start_export_student_applications(current_user):
    task = celery_app.send_task("tasks.export_student_applications_task", args=[current_user.id])
    return jsonify(
        {
            "success": True,
            "message": "CSV export started",
            "data": {
                "task_id": task.id,
            },
        }
    )


@student_bp.route("/export_csv/status/<task_id>", methods=["GET"])
@role_required("student")
def get_export_student_applications_status(current_user, task_id):
    result = AsyncResult(task_id, app=celery_app)
    state = result.state

    if state == "SUCCESS":
        payload = result.result or {}
        return jsonify(
            {
                "success": True,
                "data": {
                    "state": state,
                    **payload,
                },
            }
        )

    if state == "FAILURE":
        return json_error("CSV export failed", 500)

    return jsonify(
        {
            "success": True,
            "data": {
                "state": state,
            },
        }
    )
