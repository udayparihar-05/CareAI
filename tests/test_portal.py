from datetime import datetime, timedelta
from io import BytesIO
from unittest.mock import patch

from pypdf import PdfWriter
from sqlalchemy import select

from app.extensions import db
from app.models import (
    Appointment,
    ConsentEvent,
    ConsentRecord,
    Doctor,
    MedicalReport,
    SymptomSession,
    User,
)


PASSWORD = "correct-horse-battery"


def create_account(app, client, email, role="patient"):
    with app.app_context():
        user = User(email=email, role=role)
        user.set_password(PASSWORD)
        db.session.add(user)
        db.session.commit()
        user_id = user.id
    response = client.post(
        "/admin/login" if role == "admin" else "/auth/login",
        data={"email": email, "password": PASSWORD},
    )
    assert response.status_code == 302
    return user_id


def make_pdf():
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    stream = BytesIO()
    writer.write(stream)
    return stream.getvalue()


def test_patient_pages_require_authentication(client):
    for path in (
        "/symptoms",
        "/reports",
        "/doctors",
        "/appointments",
        "/history",
        "/privacy",
        "/settings",
        "/feedback",
    ):
        assert client.get(path).status_code == 302


def test_all_patient_modules_render_after_sign_in(app, client):
    create_account(app, client, "portal-pages@example.com")
    for path in (
        "/symptoms",
        "/reports",
        "/doctors",
        "/appointments",
        "/history",
        "/privacy",
        "/settings",
        "/feedback",
    ):
        response = client.get(path)
        assert response.status_code == 200, path
    assert b"fictional demo records" in client.get("/doctors").data


def test_symptom_checker_saves_educational_result_and_emergency_path(app, client):
    user_id = create_account(app, client, "symptom-owner@example.com")
    response = client.post(
        "/symptoms",
        data={
            "symptoms": ["headache"],
            "duration": "today",
            "severity": "3",
            "age_range": "18_39",
            "context": "",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Educational information only" in response.data

    response = client.post(
        "/symptoms",
        data={
            "symptoms": ["breathing_difficulty"],
            "duration": "today",
            "severity": "8",
            "age_range": "18_39",
            "context": "",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Call your local emergency services now" in response.data
    with app.app_context():
        records = db.session.scalars(
            select(SymptomSession).where(SymptomSession.user_id == user_id)
        ).all()
        assert len(records) == 2
        assert records[0].emergency_triggered is False
        assert records[1].emergency_triggered is True


def test_symptom_checker_rejects_invalid_values_without_saving(app, client):
    user_id = create_account(app, client, "invalid-symptom@example.com")
    response = client.post(
        "/symptoms",
        data={
            "symptoms": ["not-a-symptom"],
            "duration": "today",
            "severity": "11",
            "age_range": "18_39",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    with app.app_context():
        assert db.session.scalar(
            select(SymptomSession.id).where(SymptomSession.user_id == user_id)
        ) is None


def test_reports_are_private_and_owner_can_download_and_delete(app, client, tmp_path):
    owner_id = create_account(app, client, "report-owner@example.com")
    with patch("app.routes.portal._private_upload_directory", return_value=tmp_path):
        uploaded = client.post(
            "/reports",
            data={"report": (BytesIO(make_pdf()), "report.pdf")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        assert uploaded.status_code == 200
        assert b"Report stored privately" in uploaded.data
        with app.app_context():
            report = db.session.scalar(
                select(MedicalReport).where(MedicalReport.user_id == owner_id)
            )
            report_id = report.id
            stored_path = tmp_path / report.stored_filename
            assert stored_path.exists()
            assert report.extraction_status == "no_text_found"

        other_client = app.test_client()
        create_account(app, other_client, "report-other@example.com")
        assert other_client.get(f"/reports/{report_id}/download").status_code == 404
        assert other_client.post(f"/reports/{report_id}/delete").status_code == 404
        assert client.get(f"/reports/{report_id}/download").status_code == 200
        deleted = client.post(
            f"/reports/{report_id}/delete", follow_redirects=True
        )
        assert deleted.status_code == 200
        assert not stored_path.exists()


def test_report_upload_rejects_mismatched_extension_and_content(app, client):
    create_account(app, client, "report-invalid@example.com")
    response = client.post(
        "/reports",
        data={"report": (BytesIO(b"not a pdf"), "report.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"not a valid PDF" in response.data
    with app.app_context():
        assert db.session.scalar(select(MedicalReport.id)) is None


def test_doctor_and_appointment_workflow_is_explicitly_demo(app, client):
    user_id = create_account(app, client, "appointment-user@example.com")
    with app.app_context():
        doctor = Doctor(
            name="Demo Provider A",
            specialty="General practice",
            qualifications="Demonstration profile only",
            clinic="DEMO CLINIC",
            location="Demo Location",
            consultation_type="online",
            is_demo=True,
        )
        db.session.add(doctor)
        db.session.commit()
        doctor_id = doctor.id

    future = (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M")
    response = client.post(
        "/appointments",
        data={"doctor_id": str(doctor_id), "starts_at": future, "reason": "Demo"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"DEMO BOOKING" in response.data
    with app.app_context():
        appointment = db.session.scalar(
            select(Appointment).where(Appointment.user_id == user_id)
        )
        appointment_id = appointment.id
        assert appointment.status == "requested"
        assert appointment.is_demo is True

    admin = app.test_client()
    create_account(app, admin, "booking-admin@example.com", role="admin")
    assert admin.post(
        f"/admin/appointments/{appointment_id}/confirm", follow_redirects=True
    ).status_code == 200
    with app.app_context():
        appointment = db.session.get(Appointment, appointment_id)
        assert appointment.status == "confirmed"
    assert b"CONFIRMED (DEMO ONLY)" in client.get("/appointments").data

    assert client.post(
        f"/appointments/{appointment_id}/cancel", follow_redirects=True
    ).status_code == 200
    with app.app_context():
        assert db.session.get(Appointment, appointment_id).status == "cancelled"


def test_patient_cannot_cancel_another_patients_demo_booking(app):
    owner_client = app.test_client()
    owner_id = create_account(app, owner_client, "booking-owner@example.com")
    other_client = app.test_client()
    create_account(app, other_client, "booking-other@example.com")
    with app.app_context():
        doctor = Doctor(
            name="Demo Provider X",
            specialty="General practice",
            clinic="DEMO CLINIC X",
            location="Demo Location",
            consultation_type="online",
            is_demo=True,
        )
        db.session.add(doctor)
        db.session.flush()
        appointment = Appointment(
            user_id=owner_id,
            doctor_id=doctor.id,
            starts_at=datetime.now() + timedelta(days=2),
            status="requested",
            is_demo=True,
        )
        db.session.add(appointment)
        db.session.commit()
        appointment_id = appointment.id
    response = other_client.post(f"/appointments/{appointment_id}/cancel")
    assert response.status_code == 404
    with app.app_context():
        assert db.session.get(Appointment, appointment_id).status == "requested"


def test_consent_defaults_ungranted_and_records_grant_and_withdrawal(app, client):
    user_id = create_account(app, client, "consent-user@example.com")
    response = client.get("/privacy")
    assert response.status_code == 200
    assert b"Not granted" in response.data
    for action in ("grant", "revoke"):
        response = client.post(
            "/privacy",
            data={"category": "health_summary", "action": action},
            follow_redirects=True,
        )
        assert response.status_code == 200
    with app.app_context():
        record = db.session.scalar(
            select(ConsentRecord).where(
                ConsentRecord.user_id == user_id,
                ConsentRecord.category == "health_summary",
            )
        )
        events = db.session.scalars(
            select(ConsentEvent).where(ConsentEvent.user_id == user_id)
        ).all()
        assert record.granted is False
        assert [event.granted for event in events] == [True, False]


def test_settings_language_and_feedback_are_saved(app, client):
    user_id = create_account(app, client, "settings-user@example.com")
    response = client.post(
        "/settings",
        data={
            "display_name": "CareAI Demo",
            "preferred_language": "hinglish",
            "age_range": "18_39",
            "location": "Demo Location",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert client.post(
        "/feedback",
        data={"message": "Demo feedback"},
        follow_redirects=True,
    ).status_code == 200
    with app.app_context():
        user = db.session.get(User, user_id)
        assert user.display_name == "CareAI Demo"
        assert user.preferred_language == "hinglish"
        assert user.profile.age_range == "18_39"
        assert user.profile.location == "Demo Location"


def test_admin_login_and_dashboard_do_not_expose_patient_records(app, client):
    create_account(app, client, "patient-private@example.com")
    response = client.post(
        "/symptoms",
        data={
            "symptoms": ["headache"],
            "duration": "today",
            "severity": "2",
            "age_range": "18_39",
            "context": "private patient detail",
        },
    )
    assert response.status_code == 302

    admin = app.test_client()
    create_account(app, admin, "admin-view@example.com", role="admin")
    assert admin.get("/admin").status_code == 200
    assert b"private patient detail" not in admin.get("/admin").data
    assert admin.get("/symptoms").status_code == 403
    assert admin.get("/chat").status_code == 403


def test_demo_seed_command_is_idempotent(app):
    runner = app.test_cli_runner()
    first = runner.invoke(args=["demo", "seed"])
    second = runner.invoke(args=["demo", "seed"])
    assert first.exit_code == 0
    assert "Created 3" in first.output
    assert second.exit_code == 0
    assert "already exist" in second.output
    with app.app_context():
        assert len(db.session.scalars(select(Doctor)).all()) == 3

def test_png_report_uses_ocr_and_saves_extracted_text(app, client, tmp_path):
    from PIL import Image

    create_account(app, client, "report-png@example.com")
    image_buffer = BytesIO()
    Image.new("RGB", (100, 50), "white").save(image_buffer, format="PNG")

    with patch(
        "app.routes.portal._private_upload_directory",
        return_value=tmp_path,
    ), patch(
        "app.routes.portal.ocr_service.extract_image_text",
        return_value="Hemoglobin: 13.5 g/dL",
    ) as mock_ocr:
        response = client.post(
            "/reports",
            data={"report": (BytesIO(image_buffer.getvalue()), "report.png")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )

    assert response.status_code == 200
    mock_ocr.assert_called_once()

    with app.app_context():
        report = db.session.scalar(
            select(MedicalReport).where(
                MedicalReport.original_filename == "report.png"
            )
        )
        assert report is not None
        assert report.extraction_status == "text_extracted"
        assert report.extracted_text == "Hemoglobin: 13.5 g/dL"
        assert (tmp_path / report.stored_filename).exists()


def test_jpeg_report_uses_ocr(app, client, tmp_path):
    from PIL import Image

    create_account(app, client, "report-jpeg@example.com")
    image_buffer = BytesIO()
    Image.new("RGB", (100, 50), "white").save(image_buffer, format="JPEG")

    with patch(
        "app.routes.portal._private_upload_directory",
        return_value=tmp_path,
    ), patch(
        "app.routes.portal.ocr_service.extract_image_text",
        return_value="Patient report",
    ):
        response = client.post(
            "/reports",
            data={"report": (BytesIO(image_buffer.getvalue()), "report.jpg")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )

    assert response.status_code == 200

    with app.app_context():
        report = db.session.scalar(
            select(MedicalReport).where(
                MedicalReport.original_filename == "report.jpg"
            )
        )
        assert report is not None
        assert report.extraction_status == "text_extracted"
        assert report.extracted_text == "Patient report"


def test_report_is_saved_when_ocr_engine_fails(app, client, tmp_path):
    from PIL import Image

    create_account(app, client, "report-ocr-failure@example.com")
    image_buffer = BytesIO()
    Image.new("RGB", (100, 50), "white").save(image_buffer, format="PNG")

    with patch(
        "app.routes.portal._private_upload_directory",
        return_value=tmp_path,
    ), patch(
        "app.routes.portal.ocr_service.extract_image_text",
        side_effect=RuntimeError("Tesseract unavailable"),
    ):
        response = client.post(
            "/reports",
            data={"report": (BytesIO(image_buffer.getvalue()), "report.png")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )

    assert response.status_code == 200

    with app.app_context():
        report = db.session.scalar(
            select(MedicalReport).where(
                MedicalReport.original_filename == "report.png"
            )
        )
        assert report is not None
        assert report.extraction_status == "ocr_failed"
        assert report.extracted_text is None
        assert (tmp_path / report.stored_filename).exists()
