from functools import wraps

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy import or_

from cache_ext import cache
from models import Application, Company, PlacementDrive, User, db


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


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


@admin_bp.route("/dashboard", methods=["GET"])
@role_required("admin")
@cache.cached(timeout=60, query_string=True)
def admin_dashboard(current_user):
    stats = {
        "total_users": User.query.count(),
        "total_admins": User.query.filter_by(role="admin").count(),
        "total_students": User.query.filter_by(role="student").count(),
        "active_students": User.query.filter_by(role="student", is_active=True).count(),
        "inactive_students": User.query.filter_by(role="student", is_active=False).count(),
        "total_companies": Company.query.count(),
        "pending_companies": Company.query.filter_by(status="pending").count(),
        "approved_companies": Company.query.filter_by(status="approved").count(),
        "blacklisted_companies": Company.query.filter_by(status="blacklisted").count(),
        "total_drives": PlacementDrive.query.count(),
        "pending_drives": PlacementDrive.query.filter_by(status="pending").count(),
        "approved_drives": PlacementDrive.query.filter_by(status="approved").count(),
        "total_applications": Application.query.count(),
        "total_shortlisted": Application.query.filter_by(status="shortlisted").count(),
        "total_placed": Application.query.filter_by(status="selected").count(),
    }
    return jsonify({"success": True, "data": stats})


@admin_bp.route("/students", methods=["GET"])
@role_required("admin")
@cache.cached(timeout=60, query_string=True)
def list_students(current_user):
    q = (request.args.get("q") or "").strip().lower()
    students_query = User.query.filter_by(role="student")
    if q:
        students_query = students_query.filter(
            or_(User.name.ilike(f"%{q}%"), User.email.ilike(f"%{q}%"))
        )
    students = students_query.order_by(User.created_at.desc()).all()
    data = []
    for student in students:
        applications = student.applications
        data.append(
            {
                **student.to_dict(),
                "applications_count": len(applications),
                "shortlisted_count": sum(1 for app in applications if app.status == "shortlisted"),
                "placed_count": sum(1 for app in applications if app.status == "selected"),
            }
        )
    return jsonify({"success": True, "data": data})


@admin_bp.route("/students/<int:student_id>/status", methods=["PUT"])
@role_required("admin")
def update_student_status(current_user, student_id):
    student = db.session.get(User, student_id)
    if not student or student.role != "student":
        return json_error("Student not found", 404)

    data = request.get_json() or {}
    is_active = data.get("is_active")
    if not isinstance(is_active, bool):
        return json_error("is_active must be true or false", 400)

    student.is_active = is_active
    db.session.commit()
    cache.clear()
    return jsonify({"success": True, "message": "Student status updated", "data": student.to_dict()})


@admin_bp.route("/companies", methods=["GET"])
@role_required("admin")
@cache.cached(timeout=60, query_string=True)
def list_companies(current_user):
    q = (request.args.get("q") or "").strip().lower()
    companies_query = Company.query
    if q:
        companies_query = companies_query.join(User).filter(
            or_(
                Company.company_name.ilike(f"%{q}%"),
                User.name.ilike(f"%{q}%"),
                User.email.ilike(f"%{q}%"),
            )
        )
    companies = companies_query.order_by(Company.created_at.desc()).all()
    return jsonify({"success": True, "data": [company.to_dict() for company in companies]})


@admin_bp.route("/drives", methods=["GET"])
@role_required("admin")
@cache.cached(timeout=60, query_string=True)
def list_drives(current_user):
    q = (request.args.get("q") or "").strip().lower()
    drives = PlacementDrive.query.order_by(PlacementDrive.created_at.desc()).all()
    if q:
        drives = [
            d
            for d in drives
            if q in (d.title or "").lower()
            or q in (d.location or "").lower()
            or q in (d.company.company_name.lower() if d.company else "")
        ]
    return jsonify({"success": True, "data": [drive.to_dict() for drive in drives]})


@admin_bp.route("/applications", methods=["GET"])
@role_required("admin")
@cache.cached(timeout=60, query_string=True)
def list_all_applications(current_user):
    status = (request.args.get("status") or "").strip().lower()
    query = Application.query.order_by(Application.applied_at.desc())
    if status:
        query = query.filter_by(status=status)
    applications = query.all()
    return jsonify({"success": True, "data": [item.to_dict() for item in applications]})


@admin_bp.route("/company/<int:company_id>/status", methods=["PUT"])
@role_required("admin")
def approve_company(current_user, company_id):
    data = request.get_json() or {}
    status = (data.get("status") or "approved").strip().lower()
    if status not in {"approved", "rejected", "blacklisted", "deactivated", "pending"}:
        return json_error("status must be approved, rejected, blacklisted, deactivated, or pending", 400)

    company = db.session.get(Company, company_id)
    if not company:
        return json_error("Company not found", 404)

    company.status = status
    company.user.is_active = status not in {"blacklisted", "deactivated"}
    db.session.commit()
    cache.clear()

    return jsonify(
        {
            "success": True,
            "message": f"Company {status}",
            "data": company.to_dict(),
        }
    )


@admin_bp.route("/drives/<int:drive_id>/status", methods=["PUT"])
@role_required("admin")
def approve_drive(current_user, drive_id):
    data = request.get_json() or {}
    status = (data.get("status") or "approved").strip().lower()
    if status not in {"approved", "rejected"}:
        return json_error("status must be approved or rejected", 400)

    drive = db.session.get(PlacementDrive, drive_id)
    if not drive:
        return json_error("Drive not found", 404)

    drive.status = status
    db.session.commit()
    cache.clear()

    return jsonify({"success": True, "message": f"Drive {status}", "data": drive.to_dict()})
