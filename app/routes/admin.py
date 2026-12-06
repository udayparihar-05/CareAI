from functools import wraps

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user
from sqlalchemy import func, select

from app.extensions import db, limiter
from app.models import Appointment, Doctor, Feedback, User


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("admin.login"))
        if current_user.role != "admin":
            abort(403)
        return view(*args, **kwargs)

    return wrapped


@admin_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute")
def login():
    if current_user.is_authenticated and current_user.role == "admin":
        return redirect(url_for("admin.dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = db.session.scalar(select(User).where(User.email == email))
        if user is None or user.role != "admin" or not user.check_password(password):
            flash("Administrator email or password is incorrect.", "error")
        else:
            if current_user.is_authenticated:
                logout_user()
            login_user(user)
            return redirect(url_for("admin.dashboard"))
    return render_template("admin_login.html")


@admin_bp.get("")
@admin_required
def dashboard():
    metrics = {
        "patient_accounts": db.session.scalar(
            select(func.count(User.id)).where(User.role == "patient")
        ),
        "demo_appointments": db.session.scalar(
            select(func.count(Appointment.id)).where(Appointment.is_demo.is_(True))
        ),
        "demo_doctors": db.session.scalar(
            select(func.count(Doctor.id)).where(Doctor.is_demo.is_(True))
        ),
        "feedback": db.session.scalar(select(func.count(Feedback.id))),
    }
    recent_feedback = db.session.scalars(
        select(Feedback).order_by(Feedback.created_at.desc(), Feedback.id.desc()).limit(20)
    ).all()
    providers = db.session.scalars(
        select(Doctor).where(Doctor.is_demo.is_(True)).order_by(Doctor.id.desc())
    ).all()
    pending_appointments = db.session.scalars(
        select(Appointment)
        .where(
            Appointment.is_demo.is_(True),
            Appointment.status == "requested",
        )
        .order_by(Appointment.created_at.desc())
        .limit(20)
    ).all()
    return render_template(
        "admin_dashboard.html",
        user=current_user,
        metrics=metrics,
        recent_feedback=recent_feedback,
        providers=providers,
        pending_appointments=pending_appointments,
    )


@admin_bp.post("/doctors")
@admin_required
def create_demo_doctor():
    values = {
        "name": request.form.get("name", "").strip(),
        "specialty": request.form.get("specialty", "").strip(),
        "clinic": request.form.get("clinic", "").strip(),
        "location": request.form.get("location", "").strip(),
        "consultation_type": request.form.get("consultation_type", ""),
    }
    if (
        not all(values[key] for key in ("name", "specialty", "clinic", "location"))
        or any(len(values[key]) > limit for key, limit in (
            ("name", 120),
            ("specialty", 100),
            ("clinic", 160),
            ("location", 120),
        ))
        or values["consultation_type"] not in {"online", "in_person"}
    ):
        flash("Enter valid demonstration directory details.", "error")
        return redirect(url_for("admin.dashboard") + "#demo-doctors")
    db.session.add(
        Doctor(
            **values,
            qualifications="Demonstration profile only",
            is_demo=True,
            is_active=True,
        )
    )
    db.session.commit()
    flash("Demo-only provider listing added.", "success")
    return redirect(url_for("admin.dashboard") + "#demo-doctors")


@admin_bp.post("/doctors/<int:doctor_id>/toggle")
@admin_required
def toggle_demo_doctor(doctor_id):
    doctor = db.session.scalar(
        select(Doctor).where(Doctor.id == doctor_id, Doctor.is_demo.is_(True))
    )
    if doctor is None:
        abort(404)
    doctor.is_active = not doctor.is_active
    db.session.commit()
    flash("Demo provider listing updated.", "success")
    return redirect(url_for("admin.dashboard") + "#demo-doctors")


@admin_bp.post("/appointments/<int:appointment_id>/confirm")
@admin_required
def confirm_demo_appointment(appointment_id):
    appointment = db.session.scalar(
        select(Appointment).where(
            Appointment.id == appointment_id,
            Appointment.is_demo.is_(True),
            Appointment.status == "requested",
        )
    )
    if appointment is None:
        abort(404)
    appointment.status = "confirmed"
    db.session.commit()
    flash("Demo request marked confirmed; no provider was contacted.", "success")
    return redirect(url_for("admin.dashboard") + "#demo-requests")
