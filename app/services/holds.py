from datetime import timedelta

from flask import current_app
from sqlalchemy import select

from ..extensions import db
from ..models import Hold
from ..models.hold import ACTIVE, CANCELLED, EXPIRED
from .errors import ServiceError
from .inventory import committed_seats, db_now, lock_event, lock_hold
from .retry import with_retry


def hold_to_dict(hold, now):
    """Serialise a hold. `now` is the DATABASE time, so countdowns can't be faked.

    Lazy expiry: an ACTIVE hold whose time has passed is reported as EXPIRED
    even if no background job has touched it yet.
    """
    status = hold.status
    remaining = 0
    if status == ACTIVE:
        if hold.expires_at > now:
            remaining = int((hold.expires_at - now).total_seconds())
        else:
            status = EXPIRED
    return {
        "id": hold.id,
        "event_id": hold.event_id,
        "quantity": hold.quantity,
        "status": status,
        "created_at": hold.created_at.isoformat(),
        "expires_at": hold.expires_at.isoformat(),
        "server_time": now.isoformat(),
        "seconds_remaining": remaining,
    }


def _fail(code, message, status, details=None):
    db.session.rollback()  # release every lock before reporting the failure
    raise ServiceError(code, message, status, details)


@with_retry()
def create_hold(user, event_id, quantity):
    """G1: no overselling.

    1. Lock the event row. Concurrent requests for this event queue up here.
    2. Count committed seats fresh from the tables.
    3. Insert the hold only if enough seats remain.
    4. Commit (which releases the lock).
    Because of step 1, steps 2-3 can never interleave with another request.
    """
    user_id = user.id
    event = lock_event(event_id)
    if event is None:
        _fail("not_found", "Event not found.", 404)

    now = db_now()  # taken AFTER the lock, from the database clock
    if event.starts_at <= now:
        _fail("event_closed", "This event has already started.", 409)

    held, booked = committed_seats(event.id)
    available = event.capacity - held - booked
    if quantity > available:
        _fail(
            "insufficient_seats",
            f"Only {max(available, 0)} seat(s) available.",
            409,
            {"available_seats": max(available, 0), "requested": quantity},
        )

    duration = current_app.config["HOLD_DURATION_SECONDS"]
    hold = Hold(
        event_id=event.id,
        user_id=user_id,
        quantity=quantity,
        status=ACTIVE,
        created_at=now,
        expires_at=now + timedelta(seconds=duration),
    )
    db.session.add(hold)
    db.session.flush()
    result = hold_to_dict(hold, now)
    db.session.commit()
    return result


@with_retry()
def cancel_hold(user, hold_id):
    """Release a hold. Seats come back immediately because availability is computed."""
    user_id = user.id
    hold = lock_hold(hold_id)
    # G4: someone else's hold looks exactly like a missing one (404), so we
    # don't even reveal that it exists.
    if hold is None or hold.user_id != user_id:
        _fail("not_found", "Hold not found.", 404)

    now = db_now()
    if hold.status == EXPIRED or (hold.status == ACTIVE and hold.expires_at <= now):
        _fail("hold_expired", "This hold has expired.", 410)
    if hold.status != ACTIVE:
        _fail(
            "hold_not_active",
            f"This hold is already {hold.status.lower()}.",
            409,
            {"status": hold.status},
        )

    hold.status = CANCELLED
    db.session.flush()
    result = hold_to_dict(hold, now)
    db.session.commit()
    return result


def get_hold(user, hold_id):
    hold = db.session.execute(
        select(Hold).where(Hold.id == hold_id, Hold.user_id == user.id)
    ).scalar_one_or_none()
    if hold is None:
        raise ServiceError("not_found", "Hold not found.", 404)
    return hold_to_dict(hold, db_now())
