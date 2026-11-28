"""Retry handling for transient PostgreSQL failures."""
import time
from functools import wraps

from sqlalchemy.exc import OperationalError

from ..extensions import db
from .errors import ServiceError

# 40001 = serialization_failure, 40P01 = deadlock_detected -> safe to retry.
RETRYABLE = {"40001", "40P01"}
# 55P03 = lock_not_available (our lock_timeout fired) -> tell the client to try again.
LOCK_TIMEOUT = "55P03"


def with_retry(attempts=3):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            for attempt in range(attempts):
                try:
                    return fn(*args, **kwargs)
                except OperationalError as exc:
                    db.session.rollback()
                    code = getattr(exc.orig, "pgcode", None)
                    if code in RETRYABLE and attempt < attempts - 1:
                        time.sleep(0.05 * (attempt + 1))
                        continue
                    if code in RETRYABLE or code == LOCK_TIMEOUT:
                        raise ServiceError(
                            "busy", "The system is busy. Please try again.", 503
                        ) from exc
                    raise
        return wrapper
    return decorator
