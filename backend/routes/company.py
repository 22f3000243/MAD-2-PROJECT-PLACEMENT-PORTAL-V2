from datetime import datetime
from functools import wraps

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from cache_ext import cache
from models import Application, Company, PlacementDrive, User, db


company_bp = Blueprint("company", __name__, url_prefix="/company")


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


def company_approval_required(user):
    company = Company.query.filter_by(user_id=user.id).first()
    if not company:
        return None, json_error("Company profile not found", 404)
    if company.status != "approved":
        return None, json_error("Company is not approved by admin", 403)
    return company, None


def parse_datetime(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


@company_bp.route("/drives", methods=["GET"])
@role_required("company")
def list_company_drives(current_user):
    company, error = company_approval_required(current_user)
    if error:
        return error

    drives = PlacementDrive.query.filter_by(company_id=company.id).order_by(PlacementDrive.created_at.desc()).all()
    return jsonify({"success": True, "data": [drive.to_dict() for drive in drives]})


@company_bp.route("/drives", methods=["POST"])
@role_required("company")
def create_drive(current_user):
    company, error = company_approval_required(current_user)
    if error:
        return error

    data = request.get_json() or {}
    title = (data.get("title") or "").strip()
    if not title:
        return json_error("title is required", 400)

    deadline = parse_datetime(data.get("deadline"))
    if data.get("deadline") and not deadline:
        return json_error("deadline must be in ISO format, e.g., 2026-06-30T23:59:59", 400)
    if deadline and deadline.date() < datetime.utcnow().date():
        return json_error("deadline cannot be in the past", 400)

    drive = PlacementDrive(
        company_id=company.id,
        title=title,
        description=data.get("description"),
        location=data.get("location"),
        package_ctc=data.get("package_ctc"),
        eligibility=data.get("eligibility"),
        deadline=deadline,
        status="pending",
    )
    db.session.add(drive)
    db.session.commit()
    cache.clear()

    return (
        jsonify(
            {
                "success": True,
                "message": "Drive created and pending admin approval",
                "data": drive.to_dict(),
            }
        ),
        201,
    )


@company_bp.route("/drives/<int:drive_id>", methods=["PUT"])
@role_required("company")
def edit_drive(current_user, drive_id):
    company, error = company_approval_required(current_user)
    if error:
        return error

    drive = PlacementDrive.query.filter_by(id=drive_id, company_id=company.id).first()
    if not drive:
        return json_error("Drive not found", 404)

    if Application.query.filter_by(drive_id=drive.id).count() > 0:
        return json_error("Drive cannot be edited after student applications are received", 409)

    data = request.get_json() or {}
    title = data.get("title")
    description = data.get("description")
    location = data.get("location")
    package_ctc = data.get("package_ctc")
    eligibility = data.get("eligibility")
    deadline = parse_datetime(data.get("deadline")) if "deadline" in data else drive.deadline

    if "deadline" in data and data.get("deadline") and not deadline:
        return json_error("deadline must be in ISO format, e.g., 2026-06-30T23:59:59", 400)
    if deadline and deadline.date() < datetime.utcnow().date():
        return json_error("deadline cannot be in the past", 400)

    if isinstance(title, str) and title.strip():
        drive.title = title.strip()
    if description is not None:
        drive.description = description
    if location is not None:
        drive.location = location
    if package_ctc is not None:
        drive.package_ctc = package_ctc
    if eligibility is not None:
        drive.eligibility = eligibility
    if "deadline" in data:
        drive.deadline = deadline

    drive.status = "pending"
    db.session.commit()
    cache.clear()

    return jsonify({"success": True, "message": "Drive updated and sent for admin approval", "data": drive.to_dict()})


@company_bp.route("/drives/<int:drive_id>/close", methods=["PUT"])
@role_required("company")
def close_drive(current_user, drive_id):
    company, error = company_approval_required(current_user)
    if error:
        return error

    drive = PlacementDrive.query.filter_by(id=drive_id, company_id=company.id).first()
    if not drive:
        return json_error("Drive not found", 404)

    if drive.status == "closed":
        return json_error("Drive is already closed", 400)

    drive.status = "closed"
    db.session.commit()
    cache.clear()
    return jsonify({"success": True, "message": "Drive closed", "data": drive.to_dict()})


@company_bp.route("/drives/<int:drive_id>/applicants", methods=["GET"])
@role_required("company")
def view_applicants(current_user, drive_id):
    company, error = company_approval_required(current_user)
    if error:
        return error

    drive = PlacementDrive.query.filter_by(id=drive_id, company_id=company.id).first()
    if not drive:
        return json_error("Drive not found", 404)

    applicants = Application.query.filter_by(drive_id=drive.id).order_by(Application.applied_at.desc()).all()
    return jsonify(
        {
            "success": True,
            "data": {
                "drive": drive.to_dict(),
                "applicants": [a.to_dict() for a in applicants],
            },
        }
    )


@company_bp.route("/applications/<int:application_id>/status", methods=["PUT"])
@role_required("company")
def update_application_status(current_user, application_id):
    company, error = company_approval_required(current_user)
    if error:
        return error

    application = db.session.get(Application, application_id)
    if not application:
        return json_error("Application not found", 404)

    drive = application.drive
    if not drive or drive.company_id != company.id:
        return json_error("You are not allowed to modify this application", 403)

    data = request.get_json() or {}
    status = (data.get("status") or "").strip().lower()
    if status not in {"shortlisted", "selected", "rejected"}:
        return json_error("status must be shortlisted, selected, or rejected", 400)

    application.status = status
    db.session.commit()
    cache.clear()

    return jsonify(
        {
            "success": True,
            "message": "Application status updated",
            "data": application.to_dict(),
        }
    )
