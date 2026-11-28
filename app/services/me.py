from sqlalchemy import select

from ..extensions import db
from ..models import Booking, Event, Hold
from ..models.booking import BOOKING_CONFIRMED
from ..models.hold import CONFIRMED
from .bookings import booking_to_dict
from .holds import hold_to_dict
from .inventory import db_now

MAX_ROWS = 500  # newest 500 of each kind is plenty for a dashboard


def _event_fields(ev):
    return {
        "event_name": ev.name,
        "event_location": ev.location,
        "event_starts_at": ev.starts_at.isoformat(),
    }


def my_bookings(user):
    """The signed-in user's OWN holds and bookings, grouped for the dashboard.

    G4: every query filters on user_id, so another user's rows can never appear.
    A hold that became a booking is shown only as the booking (no duplicates).
    """
    uid = user.id
    now = db_now()

    hold_rows = db.session.execute(
        select(Hold, Event)
        .join(Event, Event.id == Hold.event_id)
        .where(Hold.user_id == uid, Hold.status != CONFIRMED)
        .order_by(Hold.created_at.desc(), Hold.id.desc())
        .limit(MAX_ROWS)
        .execution_options(populate_existing=True)
    ).all()
    booking_rows = db.session.execute(
        select(Booking, Event)
        .join(Event, Event.id == Booking.event_id)
        .where(Booking.user_id == uid)
        .order_by(Booking.created_at.desc(), Booking.id.desc())
        .limit(MAX_ROWS)
        .execution_options(populate_existing=True)
    ).all()

    out = {
        "server_time": now.isoformat(),
        "active_holds": [],
        "expired_holds": [],
        "cancelled_holds": [],
        "confirmed_bookings": [],
        "cancelled_bookings": [],
    }
    bucket_for_hold = {"ACTIVE": "active_holds", "EXPIRED": "expired_holds", "CANCELLED": "cancelled_holds"}
    for hold, ev in hold_rows:
        item = hold_to_dict(hold, now)  # lazy expiry: overdue ACTIVE shows as EXPIRED
        item.update(_event_fields(ev))
        out[bucket_for_hold[item["status"]]].append(item)
    for booking, ev in booking_rows:
        key = "confirmed_bookings" if booking.status == BOOKING_CONFIRMED else "cancelled_bookings"
        out[key].append(booking_to_dict(booking, ev))
    return out
