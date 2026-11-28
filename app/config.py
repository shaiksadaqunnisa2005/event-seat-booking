import os

from dotenv import load_dotenv

load_dotenv()


def _db_url(name: str) -> str:
    """Read a database URL from the environment.

    Render gives URLs starting with 'postgres://', but SQLAlchemy needs
    'postgresql://', so we fix that here.
    """
    url = os.environ.get(name, "")
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return url


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = _db_url("DATABASE_URL")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Keeps connections healthy on hosted databases.
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    HOLD_DURATION_SECONDS = int(os.environ.get("HOLD_DURATION_SECONDS", 120))
    MAX_SEATS_PER_HOLD = int(os.environ.get("MAX_SEATS_PER_HOLD", 6))

    # Background sweeper that tidies expired holds. Correctness does NOT depend on it
    # (expiry is also enforced lazily on every read), it just keeps statuses accurate.
    SWEEPER_ENABLED = os.environ.get("SWEEPER_ENABLED", "1") == "1"
    SWEEPER_INTERVAL_SECONDS = int(os.environ.get("SWEEPER_INTERVAL_SECONDS", 15))

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("FLASK_ENV") == "production"


class TestConfig(Config):
    TESTING = True
    SWEEPER_ENABLED = False  # tests call the sweeper directly, never in the background
    SECRET_KEY = "test-secret-key"
    SQLALCHEMY_DATABASE_URI = _db_url("TEST_DATABASE_URL")
    SESSION_COOKIE_SECURE = False
    # Concurrency tests open many connections at once.
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True, "pool_size": 20, "max_overflow": 30}
