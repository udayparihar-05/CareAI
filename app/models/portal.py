from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Index, UniqueConstraint

from app.extensions import db


class PatientProfile(db.Model):
    __tablename__ = "patient_profile"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    age_range = db.Column(db.String(24), nullable=True)
    location = db.Column(db.String(120), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    user = db.relationship("User", back_populates="profile")


class SymptomSession(db.Model):
    __tablename__ = "symptom_session"
    __table_args__ = (
        CheckConstraint("severity BETWEEN 1 AND 10", name="ck_symptom_severity"),
        Index("ix_symptom_session_user_created", "user_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True
    )
    symptoms = db.Column(db.JSON, nullable=False)
    duration = db.Column(db.String(60), nullable=False)
    severity = db.Column(db.Integer, nullable=False)
    age_range = db.Column(db.String(24), nullable=False)
    context = db.Column(db.String(600), nullable=True)
    emergency_triggered = db.Column(db.Boolean, nullable=False, default=False)
    outcome = db.Column(db.Text, nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    user = db.relationship("User", back_populates="symptom_sessions")


class MedicalReport(db.Model):
    __tablename__ = "medical_report"
    __table_args__ = (Index("ix_medical_report_user_created", "user_id", "created_at"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(80), nullable=False, unique=True)
    mimetype = db.Column(db.String(100), nullable=False)
    extracted_text = db.Column(db.Text, nullable=True)
    extraction_status = db.Column(db.String(32), nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    user = db.relationship("User", back_populates="medical_reports")


class Doctor(db.Model):
    __tablename__ = "doctor"
    __table_args__ = (Index("ix_doctor_search", "specialty", "location", "is_active"),)

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    specialty = db.Column(db.String(100), nullable=False)
    qualifications = db.Column(
        db.String(200),
        nullable=False,
        default="Demonstration profile only",
        server_default="Demonstration profile only",
    )
    clinic = db.Column(db.String(160), nullable=False)
    location = db.Column(db.String(120), nullable=False)
    consultation_type = db.Column(db.String(24), nullable=False)
    is_demo = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    appointments = db.relationship("Appointment", back_populates="doctor")


class Appointment(db.Model):
    __tablename__ = "appointment"
    __table_args__ = (
        CheckConstraint(
            "status IN ('requested', 'confirmed', 'cancelled')",
            name="ck_appointment_status",
        ),
        Index("ix_appointment_user_starts", "user_id", "starts_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True
    )
    doctor_id = db.Column(
        db.Integer, db.ForeignKey("doctor.id", ondelete="RESTRICT"), nullable=False
    )
    starts_at = db.Column(db.DateTime(timezone=True), nullable=False)
    reason = db.Column(db.String(500), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="requested")
    is_demo = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    doctor = db.relationship("Doctor", back_populates="appointments")
    user = db.relationship("User", back_populates="appointments")


class ConsentRecord(db.Model):
    __tablename__ = "consent_record"
    __table_args__ = (
        UniqueConstraint("user_id", "category", name="uq_consent_user_category"),
        CheckConstraint(
            "category IN ('health_summary', 'selected_reports', 'appointment_reminders')",
            name="ck_consent_category",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category = db.Column(db.String(32), nullable=False)
    granted = db.Column(db.Boolean, nullable=False, default=False)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    user = db.relationship("User", back_populates="consent_records")


class ConsentEvent(db.Model):
    __tablename__ = "consent_event"
    __table_args__ = (Index("ix_consent_event_user_created", "user_id", "created_at"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category = db.Column(db.String(32), nullable=False)
    granted = db.Column(db.Boolean, nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    user = db.relationship("User", back_populates="consent_events")


class Feedback(db.Model):
    __tablename__ = "feedback"
    __table_args__ = (Index("ix_feedback_created", "created_at"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True
    )
    message = db.Column(db.String(1000), nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    user = db.relationship("User", back_populates="feedback_items")
