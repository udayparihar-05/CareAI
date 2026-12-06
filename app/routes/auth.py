from urllib.parse import urlsplit

from flask import abort, Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user
from sqlalchemy import select

from app.extensions import db, limiter
from app.forms import LoginForm, RegisterForm
from app.models import User


auth_bp = Blueprint("auth", __name__)


def _safe_local_redirect(target):
    if not target:
        return None
    parsed = urlsplit(target)
    if parsed.scheme or parsed.netloc or not parsed.path.startswith("/") or parsed.path.startswith("//"):
        return None
    return target


@auth_bp.route("/register", methods=["GET", "POST"])
@limiter.limit("5 per minute")
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = RegisterForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        existing_user = db.session.scalar(select(User).where(User.email == email))
        if existing_user:
            form.email.errors.append("An account with that email already exists.")
        else:
            display_name = (form.display_name.data or "").strip() or None
            user = User(email=email, display_name=display_name)
            user.set_password(form.password.data)
            db.session.add(user)
            db.session.commit()
            flash("Your account is ready. Sign in to continue.", "success")
            return redirect(url_for("auth.login"))

    return render_template("auth/register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = LoginForm()
    if request.method == "GET":
        form.next.data = request.args.get("next", "")

    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = db.session.scalar(select(User).where(User.email == email))
        if (
            user is None
            or user.role != "patient"
            or not user.check_password(form.password.data)
        ):
            flash("Email or password is incorrect.", "error")
        else:
            login_user(user)
            return redirect(
                _safe_local_redirect(form.next.data) or url_for("main.dashboard")
            )

    return render_template("auth/login.html", form=form)


@auth_bp.post("/demo-login")
@limiter.limit("5 per minute")
def demo_login():
    if (
        not current_app.config.get("DEMO_LOGIN_ENABLED")
        or current_app.config.get("APP_ENV") == "production"
    ):
        abort(404)
    email = current_app.config.get("DEMO_LOGIN_EMAIL", "").strip().lower()
    password = current_app.config.get("DEMO_LOGIN_PASSWORD", "")
    if not email or len(password) < 12:
        flash("The operator has not configured the demo login credentials.", "error")
        return redirect(url_for("auth.login"))
    user = db.session.scalar(select(User).where(User.email == email))
    if user is None or user.role != "patient" or not user.check_password(password):
        flash("The configured demo patient account is not ready.", "error")
        return redirect(url_for("auth.login"))
    login_user(user)
    return redirect(url_for("main.dashboard"))


@auth_bp.post("/logout")
def logout():
    if current_user.is_authenticated:
        logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("main.index"))
