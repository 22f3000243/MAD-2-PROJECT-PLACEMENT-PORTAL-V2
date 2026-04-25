from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token

from models import Company, User, db


auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def json_error(message, status_code=400):
    return jsonify({"success": False, "message": message}), status_code


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json() or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    role = (data.get("role") or "").strip().lower()

    if not name or not email or not password or role not in {"student", "company"}:
        return json_error("Provide name, email, password, and role (student/company)", 400)

    if User.query.filter_by(email=email).first():
        return json_error("Email already registered", 409)

    user = User(name=name, email=email, role=role)
    user.set_password(password)
    db.session.add(user)
    db.session.flush()

    if role == "company":
        company_name = (data.get("company_name") or "").strip()
        if not company_name:
            db.session.rollback()
            return json_error("company_name is required for company registration", 400)
        company = Company(user_id=user.id, company_name=company_name, status="pending")
        db.session.add(company)

    db.session.commit()

    return (
        jsonify(
            {
                "success": True,
                "message": "Registration successful",
                "data": {
                    "user": user.to_dict(),
                    "company_status": user.company.status if user.company else None,
                },
            }
        ),
        201,
    )


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not email or not password:
        return json_error("Email and password are required", 400)

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return json_error("Invalid email or password", 401)

    if not user.is_active:
        return json_error("Account is deactivated. Contact admin", 403)

    if user.role == "company":
        company = Company.query.filter_by(user_id=user.id).first()
        if not company:
            return json_error("Company profile not found", 404)
        if company.status == "pending":
            return json_error("Company account is pending admin approval", 403)
        if company.status == "rejected":
            return json_error("Company account was rejected by admin", 403)
        if company.status in {"blacklisted", "deactivated"}:
            return json_error("Company account is blocked by admin", 403)

    token = create_access_token(identity=str(user.id))

    return jsonify({"access_token": token, "role": user.role})
