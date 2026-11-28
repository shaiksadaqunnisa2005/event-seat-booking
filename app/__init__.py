from flask import Flask, jsonify
from sqlalchemy import text

from .config import Config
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

    from . import models  # noqa: F401  (registers tables with SQLAlchemy)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(models.User, int(user_id))

    @app.get("/health")
    def health():
        """Proves the app can talk to the database."""
        db.session.execute(text("SELECT 1"))
        return jsonify(status="ok")

    return app
