from datetime import datetime

from models import db


class Company(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, unique=True)
    company_name = db.Column(db.String(200), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    drives = db.relationship("PlacementDrive", backref="company", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "company_name": self.company_name,
            "status": self.status,
            "user_name": self.user.name if self.user else None,
            "user_email": self.user.email if self.user else None,
            "is_active": self.user.is_active if self.user else None,
            "created_at": self.created_at.isoformat(),
        }
