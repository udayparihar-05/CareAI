"""Add patient demo modules and role-based administrator access.

Revision ID: 9af3c112e7d4
Revises: f61e4e93a2b1
Create Date: 2026-10-30

"""
from alembic import op
import sqlalchemy as sa


revision = "9af3c112e7d4"
down_revision = "f61e4e93a2b1"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("user") as batch_op:
        batch_op.add_column(
            sa.Column(
                "role",
                sa.String(length=16),
                nullable=False,
                server_default="patient",
            )
        )
        batch_op.add_column(
            sa.Column(
                "preferred_language",
                sa.String(length=16),
                nullable=False,
                server_default="en",
            )
        )
        batch_op.create_check_constraint("ck_user_role", "role IN ('patient', 'admin')")
        batch_op.create_check_constraint(
            "ck_user_preferred_language",
            "preferred_language IN ('en', 'hi', 'hinglish')",
        )

    op.create_table(
        "patient_profile",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("age_range", sa.String(length=24), nullable=True),
        sa.Column("location", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )

    op.create_table(
        "symptom_session",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("symptoms", sa.JSON(), nullable=False),
        sa.Column("duration", sa.String(length=60), nullable=False),
        sa.Column("severity", sa.Integer(), nullable=False),
        sa.Column("age_range", sa.String(length=24), nullable=False),
        sa.Column("context", sa.String(length=600), nullable=True),
        sa.Column("emergency_triggered", sa.Boolean(), nullable=False),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("severity BETWEEN 1 AND 10", name="ck_symptom_severity"),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_symptom_session_user_id", "symptom_session", ["user_id"], unique=False
    )
    op.create_index(
        "ix_symptom_session_user_created",
        "symptom_session",
        ["user_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "medical_report",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("stored_filename", sa.String(length=80), nullable=False),
        sa.Column("mimetype", sa.String(length=100), nullable=False),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column("extraction_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("stored_filename"),
    )
    op.create_index(
        "ix_medical_report_user_id", "medical_report", ["user_id"], unique=False
    )
    op.create_index(
        "ix_medical_report_user_created",
        "medical_report",
        ["user_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "doctor",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("specialty", sa.String(length=100), nullable=False),
        sa.Column(
            "qualifications",
            sa.String(length=200),
            nullable=False,
            server_default="Demonstration profile only",
        ),
        sa.Column("clinic", sa.String(length=160), nullable=False),
        sa.Column("location", sa.String(length=120), nullable=False),
        sa.Column("consultation_type", sa.String(length=24), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_doctor_search",
        "doctor",
        ["specialty", "location", "is_active"],
        unique=False,
    )

    op.create_table(
        "appointment",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("doctor_id", sa.Integer(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('requested', 'confirmed', 'cancelled')",
            name="ck_appointment_status",
        ),
        sa.ForeignKeyConstraint(["doctor_id"], ["doctor.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_appointment_user_id", "appointment", ["user_id"], unique=False
    )
    op.create_index(
        "ix_appointment_user_starts",
        "appointment",
        ["user_id", "starts_at"],
        unique=False,
    )

    op.create_table(
        "consent_record",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("granted", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "category IN ('health_summary', 'selected_reports', 'appointment_reminders')",
            name="ck_consent_category",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "category", name="uq_consent_user_category"),
    )
    op.create_index(
        "ix_consent_record_user_id", "consent_record", ["user_id"], unique=False
    )

    op.create_table(
        "consent_event",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("granted", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_consent_event_user_id", "consent_event", ["user_id"], unique=False
    )
    op.create_index(
        "ix_consent_event_user_created",
        "consent_event",
        ["user_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "feedback",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("message", sa.String(length=1000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_feedback_user_id", "feedback", ["user_id"], unique=False)
    op.create_index(
        "ix_feedback_created", "feedback", ["created_at"], unique=False
    )


def downgrade():
    op.drop_index("ix_feedback_created", table_name="feedback")
    op.drop_index("ix_feedback_user_id", table_name="feedback")
    op.drop_table("feedback")
    op.drop_index("ix_consent_event_user_created", table_name="consent_event")
    op.drop_index("ix_consent_event_user_id", table_name="consent_event")
    op.drop_table("consent_event")
    op.drop_index("ix_consent_record_user_id", table_name="consent_record")
    op.drop_table("consent_record")
    op.drop_index("ix_appointment_user_starts", table_name="appointment")
    op.drop_index("ix_appointment_user_id", table_name="appointment")
    op.drop_table("appointment")
    op.drop_index("ix_doctor_search", table_name="doctor")
    op.drop_table("doctor")
    op.drop_index("ix_medical_report_user_created", table_name="medical_report")
    op.drop_index("ix_medical_report_user_id", table_name="medical_report")
    op.drop_table("medical_report")
    op.drop_index("ix_symptom_session_user_created", table_name="symptom_session")
    op.drop_index("ix_symptom_session_user_id", table_name="symptom_session")
    op.drop_table("symptom_session")
    op.drop_table("patient_profile")
    with op.batch_alter_table("user") as batch_op:
        batch_op.drop_constraint("ck_user_preferred_language", type_="check")
        batch_op.drop_constraint("ck_user_role", type_="check")
        batch_op.drop_column("preferred_language")
        batch_op.drop_column("role")
