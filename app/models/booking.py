import uuid

from sqlalchemy import func

from ..extensions import db

BOOKING_CONFIRMED = "CONFIRMED"
BOOKING_CANCELLED = "CANCELLED"


def new_booking_ref() -> str:
    """Public booking ID shown to users, e.g. BK-8F3A91C2D4."""
    return "BK-" + uuid.uuid4().hex[:10].upper()


class Booking(db.Model):
    __tablename__ = "bookings"

    id = db.Column(db.Integer, primary_key=True)
    booking_ref = db.Column(db.String(20), nullable=False, unique=True, default=new_booking_ref)
    # UNIQUE: one hold can become at most one booking, enforced by the database.
    hold_id = db.Column(db.Integer, db.ForeignKey("holds.id"), nullable=False, unique=True)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    quantity = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), nullable=False, default=BOOKING_CONFIRMED)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=func.now())
    cancelled_at = db.Column(db.DateTime(timezone=True), nullable=True)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    hold = db.relationship("Hold", backref=db.backref("booking", uselist=False))
    event = db.relationship("Event", backref="bookings")
    user = db.relationship("User", backref="bookings")

    __table_args__ = (
        db.CheckConstraint("quantity > 0", name="ck_bookings_quantity_positive"),
        db.CheckConstraint("status IN ('CONFIRMED','CANCELLED')", name="ck_bookings_status_valid"),
        # Speeds up "confirmed seats for event X".
        db.Index("ix_bookings_event_status", "event_id", "status"),
    )
