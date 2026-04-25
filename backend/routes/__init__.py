from .admin import admin_bp
from .auth import auth_bp
from .company import company_bp
from .student import student_bp


def register_blueprints(app):
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(company_bp)
