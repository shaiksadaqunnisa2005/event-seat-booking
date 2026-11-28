from sqlalchemy import func

from ..extensions import db

ACTIVE = "ACTIVE"
CONFIRMED = "CONFIRMED"
CANCELLED = "CANCELLED"
EXPIRED = "EXPIRED"
HOLD_STATUSES = (ACTIVE, CONFIRMED, CANCELLED, EXPIRED)


class Hold(db.Model):
    __tablename__ = "holds"

    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    quantity = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), nullable=False, default=ACTIVE)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=func.now())
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    event = db.relationship("Event", backref="holds")
    user = db.relationship("User", backref="holds")

    __table_args__ = (
        db.CheckConstraint("quantity > 0", name="ck_holds_quantity_positive"),
        db.CheckConstraint("expires_at > created_at", name="ck_holds_expiry_after_creation"),
        db.CheckConstraint(
            "status IN ('ACTIVE','CONFIRMED','CANCELLED','EXPIRED')", name="ck_holds_status_valid"
        ),
        # Speeds up the availability query: "active holds for event X not yet expired".
        db.Index("ix_holds_event_status_expires", "event_id", "status", "expires_at"),
    )
