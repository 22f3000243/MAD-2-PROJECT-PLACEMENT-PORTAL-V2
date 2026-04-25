from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text

db = SQLAlchemy()
from models.application import Application
from models.company import Company
from models.placement_drive import PlacementDrive
from models.user import User


def create_default_admin():
    admin_email = "admin@portal.com"
    admin_password = "admin123"

    existing_admin = User.query.filter_by(email=admin_email).first()
    if existing_admin:
        return

    admin = User(name="Portal Admin", email=admin_email, role="admin")
    admin.set_password(admin_password)
    db.session.add(admin)
    db.session.commit()


def init_db():
    db.create_all()
    columns = {row[1] for row in db.session.execute(text("PRAGMA table_info(user)")).fetchall()}
    if "is_active" not in columns:
        db.session.execute(text("ALTER TABLE user ADD COLUMN is_active BOOLEAN DEFAULT 1"))
    if "resume_url" not in columns:
        db.session.execute(text("ALTER TABLE user ADD COLUMN resume_url VARCHAR(500)"))
    db.session.commit()
    create_default_admin()
