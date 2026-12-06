import uuid
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from flask_login import current_user, login_required
from sqlalchemy import select
from werkzeug.utils import secure_filename

from app.extensions import db, limiter
from app.models import (
    Appointment,
    ChatSession,
    ConsentEvent,
    ConsentRecord,
    Doctor,
    Feedback,
    MedicalReport,
    PatientProfile,
    SymptomSession,
)
from app.services import ocr_service, safety_service, symptom_guidance_service
portal_bp = Blueprint("portal", __name__)

SYMPTOMS = {
    "headache": "Headache",
    "cough": "Cough",
    "fever": "Fever",
    "nausea": "Nausea",
    "fatigue": "Fatigue",
    "sore_throat": "Sore throat",
    "chest_pain": "Severe chest pain or pressure",
    "breathing_difficulty": "Difficulty breathing",
    "unconsciousness": "Unconsciousness or not waking",
    "stroke_signs": "Sudden face droop, weakness, or speech difficulty",
    "severe_bleeding": "Uncontrolled severe bleeding",
    "severe_allergy": "Severe allergic reaction or throat closing",
}
EMERGENCY_SYMPTOMS = {
    "chest_pain",
    "breathing_difficulty",
    "unconsciousness",
    "stroke_signs",
    "severe_bleeding",
    "severe_allergy",
}
AGE_RANGES = ("under_18", "18_39", "40_64", "65_plus", "prefer_not_to_say")
AGE_LABELS = {
    "under_18": "Under 18",
    "18_39": "18–39",
    "40_64": "40–64",
    "65_plus": "65+",
    "prefer_not_to_say": "Prefer not to say",
}
DURATIONS = ("today", "1_3_days", "4_7_days", "over_1_week", "ongoing")
DURATION_LABELS = {
    "today": "Started today",
    "1_3_days": "1–3 days",
    "4_7_days": "4–7 days",
    "over_1_week": "More than a week",
    "ongoing": "Ongoing / recurring",
}
CONSENT_PURPOSES = {
    "health_summary": (
        "Health summary sharing",
        "This preference is recorded only. CareAI does not currently share health summaries.",
    ),
    "selected_reports": (
        "Selected report sharing",
        "This preference is recorded only. CareAI does not currently share reports.",
    ),
    "appointment_reminders": (
        "Appointment reminders",
        "This preference is recorded only. No reminder service is connected.",
    ),
}


def patient_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user.is_authenticated and current_user.role != "patient":
            abort(403)
        return view(*args, **kwargs)

    return wrapped


def _render(module, title, **context):
    return render_template(
        "portal.html",
        user=current_user,
        module=module,
        title=title,
        profile=current_user.profile,
        **context,
    )


def _owned_report(report_id):
    return db.session.scalar(
        select(MedicalReport).where(
            MedicalReport.id == report_id,
            MedicalReport.user_id == current_user.id,
        )
    )


def _private_upload_directory():
    return Path(current_app.instance_path) / "private_uploads"


@portal_bp.route("/symptoms", methods=["GET", "POST"])
@login_required
@patient_required
@limiter.limit("20 per minute", methods=["POST"])
def symptoms():
    if request.method == "POST":
        selected = request.form.getlist("symptoms")
        duration = request.form.get("duration", "")
        age_range = request.form.get("age_range", "")
        context = request.form.get("context", "").strip()
        try:
            severity = int(request.form.get("severity", ""))
        except ValueError:
            severity = 0
        if (
            not selected
            or any(item not in SYMPTOMS for item in selected)
            or duration not in DURATIONS
            or age_range not in AGE_RANGES
            or not 1 <= severity <= 10
            or len(context) > 600
        ):
            flash("Review the symptom details and submit valid selections.", "error")
            return redirect(url_for("portal.symptoms"))

        emergency = bool(EMERGENCY_SYMPTOMS.intersection(selected)) or (
            bool(context) and safety_service.detect_emergency(context)
        )
        if emergency:
            outcome = safety_service.emergency_reply(current_user.preferred_language)
        else:
            outcome = symptom_guidance_service.build_symptom_guidance(
                selected=selected,
                symptom_labels=SYMPTOMS,
                duration=duration,
                duration_labels=DURATION_LABELS,
                severity=severity,
                age_range=age_range,
                age_labels=AGE_LABELS,
            )
        record = SymptomSession(
            user_id=current_user.id,
            symptoms=selected,
            duration=duration,
            severity=severity,
            age_range=age_range,
            context=context or None,
            emergency_triggered=emergency,
            outcome=outcome,
        )
        db.session.add(record)
        db.session.commit()
        flash(
            outcome if emergency else "Educational check saved.",
            "warning" if emergency else "success",
        )
        return redirect(url_for("portal.symptoms"))

    history = db.session.scalars(
        select(SymptomSession)
        .where(SymptomSession.user_id == current_user.id)
        .order_by(SymptomSession.created_at.desc(), SymptomSession.id.desc())
        .limit(10)
    ).all()
    return _render(
        "symptoms",
        "Symptom Checker",
        symptoms=SYMPTOMS,
        emergency_symptoms=EMERGENCY_SYMPTOMS,
        durations=DURATION_LABELS,
        age_ranges=AGE_LABELS,
        history=history,
    )


@portal_bp.route("/reports", methods=["GET", "POST"])
@login_required
@patient_required
@limiter.limit("10 per minute", methods=["POST"])
def reports():
    if request.method == "POST":
        upload = request.files.get("report")
        if upload is None or not upload.filename:
            flash("Choose a PDF or image file to upload.", "error")
            return redirect(url_for("portal.reports"))
        safe_name = secure_filename(upload.filename)
        suffix = Path(safe_name).suffix.lower()
        if suffix not in {".pdf", ".png", ".jpg", ".jpeg"}:
            flash("Only PDF, PNG, JPG, and JPEG files are supported.", "error")
            return redirect(url_for("portal.reports"))
        content = upload.stream.read(current_app.config["MAX_CONTENT_LENGTH"] + 1)
        if not content or len(content) > current_app.config["MAX_CONTENT_LENGTH"]:
            flash("The report is empty or exceeds the 10 MB limit.", "error")
            return redirect(url_for("portal.reports"))

        extracted_text = None
        status = "image_not_extracted"
        mimetype = (
            "application/pdf"
            if suffix == ".pdf"
            else "image/jpeg"
            if suffix in {".jpg", ".jpeg"}
            else "image/png"
        )
        if suffix == ".pdf":
            if not content.startswith(b"%PDF-"):
                flash("The selected file is not a valid PDF.", "error")
                return redirect(url_for("portal.reports"))
            from pypdf import PdfReader
            from pypdf.errors import PdfReadError
            from io import BytesIO

            try:
                reader = PdfReader(BytesIO(content), strict=True)
                if reader.is_encrypted:
                    flash("Encrypted PDFs are not supported.", "error")
                    return redirect(url_for("portal.reports"))
                extracted_text = "\n".join(
                    page.extract_text() or "" for page in reader.pages
                )[:200_000]
                status = "text_extracted" if extracted_text.strip() else "no_text_found"
            except PdfReadError:
                flash("The PDF could not be read. Check the file and try again.", "error")
                return redirect(url_for("portal.reports"))
        
        elif suffix == ".png" and not content.startswith(b"\x89PNG\r\n\x1a\n"):
            flash("The selected file is not a valid PNG image.", "error")
            return redirect(url_for("portal.reports"))
        elif suffix in {".jpg", ".jpeg"} and not content.startswith(b"\xff\xd8\xff"):
            flash("The selected file is not a valid JPEG image.", "error")
            return redirect(url_for("portal.reports"))

        if suffix in {".png", ".jpg", ".jpeg"}:
            try:
                extracted_text = ocr_service.extract_image_text(content)
                status = "text_extracted" if extracted_text else "no_text_found"
            except ValueError:
                flash("The image is invalid or could not be processed.", "error")
                return redirect(url_for("portal.reports"))
            except Exception:
                current_app.logger.exception("Medical report OCR failed.")
                extracted_text = None
                status = "ocr_failed"


        stored_filename = f"{uuid.uuid4().hex}{suffix}"
        directory = _private_upload_directory()
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / stored_filename
        target.write_bytes(content)
        record = MedicalReport(
            user_id=current_user.id,
            original_filename=safe_name[:255] or f"report{suffix}",
            stored_filename=stored_filename,
            mimetype=mimetype,
            extracted_text=extracted_text,
            extraction_status=status,
        )
        db.session.add(record)
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            target.unlink(missing_ok=True)
            raise
        flash(
            "Report stored privately. Extracted text is not a medical interpretation.",
            "success",
        )
        return redirect(url_for("portal.reports"))

    reports_list = db.session.scalars(
        select(MedicalReport)
        .where(MedicalReport.user_id == current_user.id)
        .order_by(MedicalReport.created_at.desc(), MedicalReport.id.desc())
    ).all()
    selected_id = request.args.get("report", type=int)
    selected_report = _owned_report(selected_id) if selected_id else None
    return _render(
        "reports",
        "Medical Reports",
        reports=reports_list,
        selected_report=selected_report,
    )


@portal_bp.get("/reports/<int:report_id>/download")
@login_required
@patient_required
def download_report(report_id):
    report = _owned_report(report_id)
    if report is None:
        abort(404)
    return send_from_directory(
        _private_upload_directory(),
        report.stored_filename,
        as_attachment=True,
        download_name=report.original_filename,
    )


@portal_bp.post("/reports/<int:report_id>/delete")
@login_required
@patient_required
def delete_report(report_id):
    report = _owned_report(report_id)
    if report is None:
        abort(404)
    target = _private_upload_directory() / report.stored_filename
    db.session.delete(report)
    db.session.commit()
    target.unlink(missing_ok=True)
    flash("Report deleted.", "success")
    return redirect(url_for("portal.reports"))


@portal_bp.get("/doctors")
@login_required
@patient_required
def doctors():
    query = select(Doctor).where(Doctor.is_active.is_(True), Doctor.is_demo.is_(True))
    name = request.args.get("name", "").strip()[:100]
    specialty = request.args.get("specialty", "").strip()[:100]
    location = request.args.get("location", "").strip()[:100]
    consultation = request.args.get("consultation", "")
    if name:
        query = query.where(Doctor.name.ilike(f"%{name}%"))
    if specialty:
        query = query.where(Doctor.specialty.ilike(f"%{specialty}%"))
    if location:
        query = query.where(Doctor.location.ilike(f"%{location}%"))
    if consultation in {"online", "in_person"}:
        query = query.where(Doctor.consultation_type == consultation)
    providers = db.session.scalars(
        query.order_by(Doctor.specialty, Doctor.name).limit(50)
    ).all()
    specialties = db.session.scalars(
        select(Doctor.specialty)
        .where(Doctor.is_active.is_(True), Doctor.is_demo.is_(True))
        .distinct()
        .order_by(Doctor.specialty)
    ).all()
    locations = db.session.scalars(
        select(Doctor.location)
        .where(Doctor.is_active.is_(True), Doctor.is_demo.is_(True))
        .distinct()
        .order_by(Doctor.location)
    ).all()
    return _render(
        "doctors",
        "Find Doctors",
        doctors=providers,
        specialties=specialties,
        locations=locations,
        filters={"name": name, "specialty": specialty, "location": location, "consultation": consultation},
    )


@portal_bp.route("/appointments", methods=["GET", "POST"])
@login_required
@patient_required
@limiter.limit("15 per minute", methods=["POST"])
def appointments():
    if request.method == "POST":
        doctor_id = request.form.get("doctor_id", type=int)
        starts_at_value = request.form.get("starts_at", "")
        reason = request.form.get("reason", "").strip()
        doctor = db.session.scalar(
            select(Doctor).where(
                Doctor.id == doctor_id,
                Doctor.is_active.is_(True),
                Doctor.is_demo.is_(True),
            )
        )
        try:
            local_now = datetime.now().astimezone()
            starts_at = datetime.strptime(
                starts_at_value, "%Y-%m-%dT%H:%M"
            ).replace(tzinfo=local_now.tzinfo)
        except ValueError:
            starts_at = None
        if (
            doctor is None
            or starts_at is None
            or starts_at <= datetime.now().astimezone()
            or len(reason) > 500
        ):
            flash("Choose a demo provider and a future date and time.", "error")
            return redirect(url_for("portal.appointments"))
        appointment = Appointment(
            user_id=current_user.id,
            doctor_id=doctor.id,
            starts_at=starts_at,
            reason=reason or None,
            status="requested",
            is_demo=True,
        )
        db.session.add(appointment)
        db.session.commit()
        flash(
            "DEMO BOOKING: your request was saved locally and was not sent to a provider.",
            "success",
        )
        return redirect(url_for("portal.appointments"))

    providers = db.session.scalars(
        select(Doctor)
        .where(Doctor.is_active.is_(True), Doctor.is_demo.is_(True))
        .order_by(Doctor.name)
    ).all()
    records = db.session.scalars(
        select(Appointment)
        .where(Appointment.user_id == current_user.id, Appointment.is_demo.is_(True))
        .order_by(Appointment.starts_at.desc(), Appointment.id.desc())
    ).all()
    now = datetime.now()
    upcoming = []
    past = []
    for record in records:
        starts_at = record.starts_at
        if starts_at.tzinfo is not None:
            starts_at = starts_at.astimezone().replace(tzinfo=None)
        if starts_at >= now and record.status != "cancelled":
            upcoming.append(record)
        else:
            past.append(record)
    return _render(
        "appointments",
        "Appointments",
        doctors=providers,
        upcoming_appointments=upcoming,
        past_appointments=past,
        minimum_datetime=datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M"),
    )


@portal_bp.post("/appointments/<int:appointment_id>/cancel")
@login_required
@patient_required
def cancel_appointment(appointment_id):
    appointment = db.session.scalar(
        select(Appointment).where(
            Appointment.id == appointment_id,
            Appointment.user_id == current_user.id,
            Appointment.is_demo.is_(True),
        )
    )
    if appointment is None:
        abort(404)
    if appointment.status != "cancelled":
        appointment.status = "cancelled"
        db.session.commit()
    flash("Demo booking request cancelled.", "info")
    return redirect(url_for("portal.appointments"))


@portal_bp.get("/history")
@login_required
@patient_required
def health_history():
    entries = []
    query_rows = (
        (
            db.session.scalars(
                select(SymptomSession)
                .where(SymptomSession.user_id == current_user.id)
                .order_by(SymptomSession.created_at.desc())
                .limit(30)
            ),
            "Symptom check",
            lambda record: ", ".join(SYMPTOMS[item] for item in record.symptoms if item in SYMPTOMS),
        ),
        (
            db.session.scalars(
                select(MedicalReport)
                .where(MedicalReport.user_id == current_user.id)
                .order_by(MedicalReport.created_at.desc())
                .limit(30)
            ),
            "Medical report",
            lambda record: record.original_filename,
        ),
        (
            db.session.scalars(
                select(Appointment)
                .where(Appointment.user_id == current_user.id)
                .order_by(Appointment.created_at.desc())
                .limit(30)
            ),
            "Demo appointment",
            lambda record: f"{record.doctor.name} · {record.status}",
        ),
        (
            db.session.scalars(
                select(ChatSession)
                .where(ChatSession.user_id == current_user.id)
                .order_by(ChatSession.updated_at.desc())
                .limit(30)
            ),
            "Chat conversation",
            lambda record: record.title,
        ),
    )
    for records, category, describe in query_rows:
        entries.extend(
            {
                "created_at": record.created_at,
                "category": category,
                "description": describe(record),
            }
            for record in records
        )
    entries.sort(key=lambda entry: entry["created_at"], reverse=True)
    return _render("history", "Health History", entries=entries[:60])


@portal_bp.route("/privacy", methods=["GET", "POST"])
@login_required
@patient_required
def privacy():
    if request.method == "POST":
        category = request.form.get("category", "")
        action = request.form.get("action", "")
        if category not in CONSENT_PURPOSES or action not in {"grant", "revoke"}:
            abort(400)
        granted = action == "grant"
        consent = db.session.scalar(
            select(ConsentRecord).where(
                ConsentRecord.user_id == current_user.id,
                ConsentRecord.category == category,
            )
        )
        if consent is None:
            consent = ConsentRecord(
                user_id=current_user.id,
                category=category,
                granted=False,
            )
            db.session.add(consent)
        consent.granted = granted
        consent.updated_at = datetime.now(timezone.utc)
        db.session.add(
            ConsentEvent(
                user_id=current_user.id,
                category=category,
                granted=granted,
            )
        )
        db.session.commit()
        flash(
            "Preference recorded. No data sharing or reminder service is currently connected.",
            "success",
        )
        return redirect(url_for("portal.privacy"))

    consents = {
        record.category: record.granted
        for record in db.session.scalars(
            select(ConsentRecord).where(ConsentRecord.user_id == current_user.id)
        )
    }
    events = db.session.scalars(
        select(ConsentEvent)
        .where(ConsentEvent.user_id == current_user.id)
        .order_by(ConsentEvent.created_at.desc(), ConsentEvent.id.desc())
        .limit(30)
    ).all()
    return _render(
        "privacy",
        "Privacy & Consent",
        purposes=CONSENT_PURPOSES,
        consents=consents,
        events=events,
    )


@portal_bp.route("/settings", methods=["GET", "POST"])
@login_required
@patient_required
def settings():
    profile = current_user.profile
    if request.method == "POST":
        display_name = request.form.get("display_name", "").strip()
        language = request.form.get("preferred_language", "")
        age_range = request.form.get("age_range", "")
        location = request.form.get("location", "").strip()
        if (
            len(display_name) > 80
            or language not in {"en", "hi", "hinglish"}
            or (age_range and age_range not in AGE_RANGES)
            or len(location) > 120
        ):
            flash("Review your profile values and try again.", "error")
            return redirect(url_for("portal.settings"))
        current_user.display_name = display_name or None
        current_user.preferred_language = language
        if profile is None:
            profile = PatientProfile(user_id=current_user.id)
            db.session.add(profile)
        profile.age_range = age_range or None
        profile.location = location or None
        db.session.commit()
        flash("Your settings were updated.", "success")
        return redirect(url_for("portal.settings"))
    return _render("settings", "Settings", age_ranges=AGE_LABELS)


@portal_bp.post("/settings/language")
@login_required
@patient_required
def set_language():
    language = request.form.get("preferred_language", "")
    if language not in {"en", "hi", "hinglish"}:
        abort(400)
    current_user.preferred_language = language
    db.session.commit()
    target = request.form.get("next", "")
    allowed_targets = {
        url_for("main.dashboard"),
        url_for("chat.chat_page"),
        url_for("portal.symptoms"),
        url_for("portal.reports"),
        url_for("portal.doctors"),
        url_for("portal.appointments"),
        url_for("portal.health_history"),
        url_for("portal.privacy"),
        url_for("portal.settings"),
    }
    if target not in allowed_targets:
        target = url_for("main.dashboard")
    return redirect(target)


@portal_bp.route("/feedback", methods=["GET", "POST"])
@login_required
@patient_required
@limiter.limit("5 per minute", methods=["POST"])
def feedback():
    if request.method == "POST":
        message = request.form.get("message", "").strip()
        if not message or len(message) > 1000:
            flash("Feedback must contain 1 to 1000 characters.", "error")
            return redirect(url_for("portal.feedback"))
        db.session.add(Feedback(user_id=current_user.id, message=message))
        db.session.commit()
        flash("Feedback saved for this demo.", "success")
        return redirect(url_for("portal.feedback"))
    return _render("feedback", "Feedback")
