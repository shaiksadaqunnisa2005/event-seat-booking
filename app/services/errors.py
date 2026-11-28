class ServiceError(Exception):
    """A business-rule failure that maps cleanly to an HTTP response."""

    def __init__(self, code, message, status, details=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.details = details or {}

    def to_response(self):
        body = {"error": self.code, "message": self.message}
        if self.details:
            body["details"] = self.details
        return body, self.status


def fail(code, message, status, details=None):
    """Roll back FIRST (so every row lock is released), then report the failure."""
    from ..extensions import db

    db.session.rollback()
    raise ServiceError(code, message, status, details)
