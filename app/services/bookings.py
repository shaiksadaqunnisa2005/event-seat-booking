import re

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import Booking, IdempotencyRecord
from ..models.booking import BOOKING_CANCELLED, BOOKING_CONFIRMED
from ..models.hold import ACTIVE, CONFIRMED, EXPIRED
from .errors import ServiceError, fail
from .inventory import db_now, lock_booking, lock_hold
from .retry import with_retry

BOOKING_REF_RE = re.compile(r"BK-[0-9A-F]{10}")


def booking_to_dict(b, ev=None):
    ev = ev or b.event
    return {
        "id": b.id,
        "booking_ref": b.booking_ref,
        "hold_id": b.hold_id,
        "event_id": b.event_id,
        "event_name": ev.name,
        "event_location": ev.location,
        "event_starts_at": ev.starts_at.isoformat(),
        "quantity": b.quantity,
        "status": b.status,
        "created_at": b.created_at.isoformat(),
        "cancelled_at": b.cancelled_at.isoformat() if b.cancelled_at else None,
    }


def _load_booking(booking_id):
    return db.session.execute(
        select(Booking).where(Booking.id == booking_id).execution_options(populate_existing=True)
    ).scalar_one()


@with_retry()
def confirm_hold(user, hold_id, key):
    """Turn a hold into a booking. Returns (booking_dict, created).

    G4: lock the hold row, then refuse unless it belongs to this user.
    G3: the (user, key) pair has a UNIQUE index; a retry finds the stored record
        and gets the ORIGINAL booking back. Because every confirm of one hold
        queues on that hold's row lock, two simultaneous duplicates run one
        after the other: the second sees the first one's record.
    G2: expiry is checked against the DATABASE clock, after the lock is held,
        so a hold cannot be confirmed after it has expired.
    G5: hold -> CONFIRMED and booking insert happen in ONE transaction, so the
        seats move from 'held' to 'booked' atomically (never freed, never doubled).
    """
    user_id = user.id
    hold = lock_hold(hold_id)
    if hold is None or hold.user_id != user_id:
        fail("not_found", "Hold not found.", 404)

    record = db.session.execute(
        select(IdempotencyRecord).where(
            IdempotencyRecord.user_id == user_id,
            IdempotencyRecord.idempotency_key == key,
        )
    ).scalar_one_or_none()

    if record is not None:
        if record.hold_id != hold.id:
            fail(
                "idempotency_key_reused",
                "This idempotency key was already used for a different hold.",
                409,
            )
        result = booking_to_dict(_load_booking(record.booking_id))
        db.session.rollback()  # nothing to change; release the lock
        return result, False

    now = db_now()
    if hold.status == EXPIRED or (hold.status == ACTIVE and hold.expires_at <= now):
        fail("hold_expired", "This hold has expired.", 410)
    if hold.status == CONFIRMED:
        existing = db.session.execute(
            select(Booking.booking_ref).where(Booking.hold_id == hold.id)
        ).scalar_one_or_none()
        fail(
            "hold_already_confirmed",
            "This hold was already confirmed with a different idempotency key.",
            409,
            {"booking_ref": existing},
        )
    if hold.status != ACTIVE:
        fail("hold_not_active", f"This hold is {hold.status.lower()}.", 409, {"status": hold.status})

    hold.status = CONFIRMED
    booking = Booking(
        hold_id=hold.id,
        event_id=hold.event_id,
        user_id=user_id,
        quantity=hold.quantity,
        status=BOOKING_CONFIRMED,
    )
    db.session.add(booking)
    db.session.flush()
    db.session.add(
        IdempotencyRecord(
            user_id=user_id, idempotency_key=key, hold_id=hold.id, booking_id=booking.id
        )
    )
    try:
        db.session.flush()
    except IntegrityError:
        # Same key used on a DIFFERENT hold at the same instant: the unique index decides.
        fail(
            "idempotency_key_reused",
            "This idempotency key was already used for a different hold.",
            409,
        )
    result = booking_to_dict(booking)
    db.session.commit()
    return result, True


@with_retry()
def cancel_booking(user, booking_ref):
    """Cancel a confirmed booking. Seats return to inventory immediately,
    because availability only counts CONFIRMED bookings."""
    user_id = user.id
    if not BOOKING_REF_RE.fullmatch(booking_ref):
        raise ServiceError("not_found", "Booking not found.", 404)
    booking = lock_booking(booking_ref)
    if booking is None or booking.user_id != user_id:  # G4: indistinguishable from missing
        fail("not_found", "Booking not found.", 404)
    if booking.status != BOOKING_CONFIRMED:
        fail("booking_not_active", "This booking is already cancelled.", 409)

    booking.status = BOOKING_CANCELLED
    booking.cancelled_at = db_now()
    db.session.flush()
    result = booking_to_dict(booking)
    db.session.commit()
    return result


def get_booking(user, booking_ref):
    if not BOOKING_REF_RE.fullmatch(booking_ref):
        raise ServiceError("not_found", "Booking not found.", 404)
    booking = db.session.execute(
        select(Booking).where(Booking.booking_ref == booking_ref, Booking.user_id == user.id)
    ).scalar_one_or_none()
    if booking is None:
        raise ServiceError("not_found", "Booking not found.", 404)
    return booking_to_dict(booking)
