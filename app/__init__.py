import click
from flask import Flask, abort, jsonify, redirect, request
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
    from .routes import auth, bookings, events, holds, me
    from .services.expiry import ensure_sweeper_running, expire_overdue_holds

    app.register_blueprint(auth.bp)
    app.register_blueprint(events.bp)
    app.register_blueprint(holds.bp)
    app.register_blueprint(bookings.bp)
    app.register_blueprint(me.bp)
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
    def start_background_sweeper():
        ensure_sweeper_running(app)

    @app.before_request
    def reject_out_of_range_ids():
        """Ids in the database are 32-bit positive integers (1 .. 2,147,483,647).

        Anything outside that range can never exist, so answer 404 right away.
        We do this here and NOT inside a custom URL converter, because Werkzeug
        turns a failed converter check into 405 'Method Not Allowed' whenever
        another rule with the same path but a different method (GET vs DELETE)
        was seen first.
        """
        for value in (request.view_args or {}).values():
            if isinstance(value, int) and not 1 <= value <= 2_147_483_647:
                abort(404)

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

    @app.get("/")
    def home():
        """Placeholder landing page until the full frontend is built."""
        return (
            "<!doctype html><title>Event Seat Booking</title>"
            "<h1>Event Seat Booking API</h1>"
            "<p>Backend is running. Try <a href='/api/events'>/api/events</a> "
            "or <a href='/health'>/health</a>.</p>"
        )

    @app.get("/health")
    def health():
        """Proves the app can talk to the database."""
        db.session.execute(text("SELECT 1"))
        return jsonify(status="ok")

    @app.cli.command("expire-holds")
    def expire_holds_command():
        """Run one sweep by hand (or from a scheduled job): flask expire-holds"""
        click.echo(f"Expired {expire_overdue_holds()} overdue hold(s).")

    return app
