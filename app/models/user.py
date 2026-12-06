from datetime import datetime, timezone

from flask_login import UserMixin
from sqlalchemy import CheckConstraint
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


class User(UserMixin, db.Model):
    __table_args__ = (
        CheckConstraint("role IN ('patient', 'admin')", name="ck_user_role"),
        CheckConstraint(
            "preferred_language IN ('en', 'hi', 'hinglish')",
            name="ck_user_preferred_language",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    display_name = db.Column(db.String(80), nullable=True)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(
        db.String(16), nullable=False, default="patient", server_default="patient"
    )
    preferred_language = db.Column(
        db.String(16), nullable=False, default="en", server_default="en"
    )
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    profile = db.relationship(
        "PatientProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    chat_sessions = db.relationship(
        "ChatSession",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    symptom_sessions = db.relationship(
        "SymptomSession",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    medical_reports = db.relationship(
        "MedicalReport",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    appointments = db.relationship(
        "Appointment",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    consent_records = db.relationship(
        "ConsentRecord",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    consent_events = db.relationship(
        "ConsentEvent",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    feedback_items = db.relationship(
        "Feedback",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
