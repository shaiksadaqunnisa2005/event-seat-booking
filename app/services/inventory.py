"""The ONE place that knows how to count seats and take locks.

available = capacity - (active, unexpired holds) - (confirmed bookings)

Nothing is stored as a counter, so nothing can drift out of sync (G5).
'Expired' is decided by the DATABASE clock (clock_timestamp), never Python's.
clock_timestamp() is the real current time at the moment of evaluation, unlike
now() which is frozen at the start of the transaction.
"""
from sqlalchemy import func, select, text

from ..extensions import db
from ..models import Booking, Event, Hold, User
from ..models.booking import BOOKING_CONFIRMED
from ..models.hold import ACTIVE


def db_now():
    """The database's current time. Every expiry decision uses THIS clock."""
    return db.session.execute(select(func.clock_timestamp())).scalar_one()


def held_seats_expr(event_id):
    return (
        select(func.coalesce(func.sum(Hold.quantity), 0))
        .where(
            Hold.event_id == event_id,
            Hold.status == ACTIVE,
            Hold.expires_at > func.clock_timestamp(),
        )
        .scalar_subquery()
    )


def booked_seats_expr(event_id):
    return (
        select(func.coalesce(func.sum(Booking.quantity), 0))
        .where(Booking.event_id == event_id, Booking.status == BOOKING_CONFIRMED)
        .scalar_subquery()
    )


def list_events_with_counts():
    """All events with live seat counts, in ONE query (no N+1)."""
    stmt = (
        select(Event, held_seats_expr(Event.id), booked_seats_expr(Event.id), User.username)
        .join(User, User.id == Event.organiser_id)
        .order_by(Event.starts_at, Event.id)
    )
    return db.session.execute(stmt).all()


def get_event_with_counts(event_id):
    stmt = (
        select(Event, held_seats_expr(Event.id), booked_seats_expr(Event.id), User.username)
        .join(User, User.id == Event.organiser_id)
        .where(Event.id == event_id)
    )
    return db.session.execute(stmt).first()


def committed_seats(event_id):
    """Return (held, booked) for one event, counted fresh from the tables."""
    row = db.session.execute(
        select(held_seats_expr(event_id), booked_seats_expr(event_id))
    ).one()
    return int(row[0]), int(row[1])


def _wait_at_most_5_seconds():
    # Applies to this transaction only. If we can't get a lock in 5s we fail
    # cleanly (503) instead of hanging forever.
    db.session.execute(text("SET LOCAL lock_timeout = '5s'"))


def lock_event(event_id):
    """SELECT ... FOR UPDATE on the event row.

    Anyone else trying to lock the same event waits here until we COMMIT or
    ROLLBACK. This is what makes 'two people grab the last seat' safe.
    populate_existing makes sure we read the row AS IT IS NOW, after any wait.
    """
    _wait_at_most_5_seconds()
    return db.session.execute(
        select(Event)
        .where(Event.id == event_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()


def lock_hold(hold_id):
    """SELECT ... FOR UPDATE on one hold row (used by cancel, confirm, expiry)."""
    _wait_at_most_5_seconds()
    return db.session.execute(
        select(Hold)
        .where(Hold.id == hold_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()


def lock_booking(booking_ref):
    """SELECT ... FOR UPDATE on one booking row (used by cancel)."""
    _wait_at_most_5_seconds()
    return db.session.execute(
        select(Booking)
        .where(Booking.booking_ref == booking_ref)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
