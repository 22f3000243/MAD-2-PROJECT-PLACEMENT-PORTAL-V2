from datetime import datetime

from sqlalchemy import UniqueConstraint

from models import db


class Application(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    drive_id = db.Column(db.Integer, db.ForeignKey("placement_drive.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="applied")
    applied_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    student = db.relationship("User", backref="applications")

    __table_args__ = (UniqueConstraint("student_id", "drive_id", name="uix_student_drive"),)

    def to_dict(self):
        return {
            "id": self.id,
            "student_id": self.student_id,
            "student_name": self.student.name if self.student else None,
            "student_email": self.student.email if self.student else None,
            "drive_id": self.drive_id,
            "drive_title": self.drive.title if self.drive else None,
            "company_name": self.drive.company.company_name if self.drive and self.drive.company else None,
            "status": self.status,
            "applied_at": self.applied_at.isoformat(),
        }
