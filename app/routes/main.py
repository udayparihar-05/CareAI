from flask import Blueprint, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy import select
from datetime import datetime, timezone

from app.extensions import db
from app.models import Appointment, ChatSession, MedicalReport, SymptomSession
from app.services import ai_service

main_bp = Blueprint("main", __name__)


@main_bp.get("/")
def index():
    return render_template("index.html")


@main_bp.get("/dashboard")
@login_required
def dashboard():
    if current_user.role == "admin":
        return redirect(url_for("admin.dashboard"))
    appointments = db.session.scalars(
        select(Appointment)
        .where(
            Appointment.user_id == current_user.id,
            Appointment.status.in_(("requested", "confirmed")),
            Appointment.starts_at >= datetime.now(timezone.utc),
        )
        .order_by(Appointment.starts_at)
        .limit(5)
    ).all()
    recent_reports = db.session.scalars(
        select(MedicalReport)
        .where(MedicalReport.user_id == current_user.id)
        .order_by(MedicalReport.created_at.desc(), MedicalReport.id.desc())
        .limit(3)
    ).all()
    activity = []
    for model, label, describe in (
        (
            SymptomSession,
            "Symptom check",
            lambda record: f"{len(record.symptoms)} selected symptom(s)",
        ),
        (
            MedicalReport,
            "Medical report",
            lambda record: record.original_filename,
        ),
        (
            ChatSession,
            "Chat conversation",
            lambda record: record.title,
        ),
    ):
        records = db.session.scalars(
            select(model)
            .where(model.user_id == current_user.id)
            .order_by(model.created_at.desc())
            .limit(5)
        )
        activity.extend(
            {
                "created_at": record.created_at,
                "label": label,
                "description": describe(record),
            }
            for record in records
        )
    activity.sort(key=lambda item: item["created_at"], reverse=True)
    return render_template(
        "dashboard.html",
        user=current_user,
        ai_chat_configured=ai_service.is_configured(),
        appointments=appointments,
        recent_reports=recent_reports,
        recent_activity=activity[:5],
        profile=current_user.profile,
    )
