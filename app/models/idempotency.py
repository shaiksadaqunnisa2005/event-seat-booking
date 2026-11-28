from sqlalchemy import func

from ..extensions import db


class IdempotencyRecord(db.Model):
    __tablename__ = "idempotency_records"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    idempotency_key = db.Column(db.String(128), nullable=False)
    hold_id = db.Column(db.Integer, db.ForeignKey("holds.id"), nullable=False)
    # Filled in once the booking exists (same transaction).
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.id"), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        # THE G3 guarantee: the same user can never reuse a key twice.
        db.UniqueConstraint("user_id", "idempotency_key", name="uq_idempotency_user_key"),
    )
