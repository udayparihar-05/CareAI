from sqlalchemy import select

from app.extensions import db
from app.models import User


def register(client, email="PATIENT@example.com", password="correct-horse-battery"):
    return client.post(
        "/auth/register",
        data={
            "email": email,
            "password": password,
            "confirm_password": password,
        },
        follow_redirects=True,
    )


def test_landing_page_remains_unchanged(client):
    response = client.get("/")

    assert response.status_code == 200
    assert b"Healthcare information, with people at the center." in response.data
    assert b"AI chat may be unavailable until configured" in response.data
    assert b"dashboard.css" not in response.data


def test_registration_normalizes_email_and_hashes_password(app, client):
    response = register(client)

    assert response.status_code == 200
    assert b"Your account is ready" in response.data
    with app.app_context():
        user = db.session.scalar(select(User).where(User.email == "patient@example.com"))
        assert user is not None
        assert user.password_hash != "correct-horse-battery"
        assert user.check_password("correct-horse-battery")


def test_registration_rejects_short_password(client):
    response = client.post(
        "/auth/register",
        data={
            "email": "patient@example.com",
            "password": "short",
            "confirm_password": "short",
        },
    )

    assert response.status_code == 200
    assert b"Field must be between 12 and 128 characters long." in response.data


def test_dashboard_requires_authentication(client):
    response = client.get("/dashboard")

    assert response.status_code == 302
    assert response.headers["Location"].startswith("/auth/login?next=")


def test_dashboard_shows_patient_overview_without_invented_records(client):
    register(client)
    client.post(
        "/auth/login",
        data={"email": "patient@example.com", "password": "correct-horse-battery"},
    )

    response = client.get("/dashboard")

    assert response.status_code == 200
    assert b"patient@example.com" in response.data
    assert b"Upcoming appointments" in response.data
    assert b"No appointments yet" in response.data
    assert b"Your health history is empty" in response.data
    assert b'href="/chat"' in response.data
    assert b"Verified availability" not in response.data


def test_dashboard_uses_optional_display_name(client):
    client.post(
        "/auth/register",
        data={
            "display_name": "Asha Rao",
            "email": "asha@example.com",
            "password": "correct-horse-battery",
            "confirm_password": "correct-horse-battery",
        },
    )
    client.post(
        "/auth/login",
        data={"email": "asha@example.com", "password": "correct-horse-battery"},
    )

    response = client.get("/dashboard")

    assert response.status_code == 200
    assert b"Asha Rao" in response.data


def test_login_rejects_external_next_url(client):
    register(client)
    response = client.post(
        "/auth/login?next=https://example.com",
        data={
            "email": "patient@example.com",
            "password": "correct-horse-battery",
            "next": "https://example.com",
        },
    )

    assert response.status_code == 302
    assert response.headers["Location"] == "/dashboard"


def test_logout_ends_authenticated_session(client):
    register(client)
    client.post(
        "/auth/login",
        data={"email": "patient@example.com", "password": "correct-horse-battery"},
    )

    response = client.post("/auth/logout")
    dashboard = client.get("/dashboard")

    assert response.status_code == 302
    assert dashboard.status_code == 302


def test_configured_demo_login_uses_existing_patient_credentials(app, client):
    app.config.update(
        DEMO_LOGIN_ENABLED=True,
        DEMO_LOGIN_EMAIL="demo-patient@example.com",
        DEMO_LOGIN_PASSWORD="demo-patient-password",
        APP_ENV="development",
    )
    with app.app_context():
        user = User(email="demo-patient@example.com", display_name="Demo Patient")
        user.set_password("demo-patient-password")
        db.session.add(user)
        db.session.commit()

    assert b"Continue with configured demo patient" in client.get("/auth/login").data
    response = client.post("/auth/demo-login")
    assert response.status_code == 302
    assert response.headers["Location"] == "/dashboard"
    assert client.get("/dashboard").status_code == 200


def test_demo_login_is_not_available_in_production(app, client):
    app.config.update(DEMO_LOGIN_ENABLED=True, APP_ENV="production")
    assert client.post("/auth/demo-login").status_code == 404
