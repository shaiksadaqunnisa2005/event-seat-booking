from flask import Flask, jsonify, redirect, request
from sqlalchemy import text

from .config import Config
from .errors import register_error_handlers
from .extensions import db, login_manager, migrate


def create_app(config_object=Config):
    app = Flask(__name__)
    app.config.from_object(config_object)

    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("SECRET_KEY environment variable is not set.")
    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        raise RuntimeError("Database URL environment variable is not set.")

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    login_manager.session_protection = "strong"

    from . import models  # noqa: F401  (registers tables with SQLAlchemy)
    from .routes import auth, events, holds

    app.register_blueprint(auth.bp)
    app.register_blueprint(events.bp)
    app.register_blueprint(holds.bp)
    register_error_handlers(app)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(models.User, int(user_id))

    @login_manager.unauthorized_handler
    def unauthorized():
        if request.path.startswith("/api/"):
            return jsonify(error="unauthorized", message="Please log in."), 401
        return redirect("/login")

    @app.before_request
    def block_cross_site_form_posts():
        """CSRF defence for the JSON API.

        A malicious website can make your browser send a plain HTML form, but it
        cannot send a JSON body or a custom header without the browser asking us
        first. So we only accept state-changing requests that are JSON or carry
        the X-Requested-With header.
        """
        if (
            request.path.startswith("/api/")
            and request.method in ("POST", "PUT", "PATCH", "DELETE")
            and not (request.is_json or request.headers.get("X-Requested-With"))
        ):
            return (
                jsonify(error="unsupported_media_type",
                        message="Send JSON or include the X-Requested-With header."),
                415,
            )

    @app.get("/health")
    def health():
        """Proves the app can talk to the database."""
        db.session.execute(text("SELECT 1"))
        return jsonify(status="ok")

    return app
