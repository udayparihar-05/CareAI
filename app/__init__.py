import os

from dotenv import load_dotenv
from flask import Flask

load_dotenv()

from app.config import Config, DevelopmentConfig, ProductionConfig
from app.extensions import csrf, db, limiter, login_manager, migrate
from app.cli import register_cli


def create_app(config_object=None):
    app = Flask(
        __name__,
        instance_relative_config=True,
        template_folder="../templates",
        static_folder="../static",
    )
    environment = os.environ.get("APP_ENV", "development").lower()

    if config_object is None:
        if environment == "production":
            if not os.environ.get("SECRET_KEY"):
                raise RuntimeError("SECRET_KEY must be set in production.")
            config_object = ProductionConfig
        else:
            config_object = DevelopmentConfig

    if isinstance(config_object, dict):
        app.config.from_object(Config)
        app.config.from_mapping(config_object)
    else:
        app.config.from_object(config_object)
    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    from app.models import User
    from app.routes.auth import auth_bp
    from app.routes.admin import admin_bp
    from app.routes.chat import chat_bp
    from app.routes.main import main_bp
    from app.routes.portal import portal_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(chat_bp)
    app.register_blueprint(portal_bp)
    app.register_blueprint(admin_bp)
    register_cli(app)

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    return app
