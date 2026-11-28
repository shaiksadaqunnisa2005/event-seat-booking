"""Step 2 checks: the DATABASE itself must reject bad data, not just our Python code."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Booking, Event, Hold, IdempotencyRecord, User


def _hold(event, user, qty=1, minutes=2):
    now = datetime.now(timezone.utc)
    return Hold(event_id=event.id, user_id=user.id, quantity=qty,
                created_at=now, expires_at=now + timedelta(minutes=minutes))


def test_password_is_hashed_and_verifies(make_user):
    user = make_user()
    assert user.password_hash != "Password123!"
    assert user.check_password("Password123!")
    assert not user.check_password("wrong")


def test_email_unique_ignoring_case(make_user):
    make_user()
    dup = User(username="other", email="USER1@EXAMPLE.COM")
    dup.set_password("x")
    db.session.add(dup)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


@pytest.mark.parametrize("capacity", [0, -5])
def test_event_capacity_must_be_positive(make_user, capacity):
    org = make_user()
    event = Event(organiser_id=org.id, name="x", description="", location="y",
                  starts_at=datetime.now(timezone.utc), capacity=capacity)
    db.session.add(event)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_hold_quantity_must_be_positive(make_event, make_user):
    event, user = make_event(), make_user()
    db.session.add(_hold(event, user, qty=0))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_hold_expiry_must_be_after_creation(make_event, make_user):
    event, user = make_event(), make_user()
    db.session.add(_hold(event, user, minutes=-1))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_hold_status_must_be_valid(make_event, make_user):
    event, user = make_event(), make_user()
    hold = _hold(event, user)
    hold.status = "BANANA"
    db.session.add(hold)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_one_hold_cannot_become_two_bookings(make_event, make_user):
    event, user = make_event(), make_user()
    hold = _hold(event, user)
    db.session.add(hold)
    db.session.commit()
    db.session.add(Booking(hold_id=hold.id, event_id=event.id, user_id=user.id, quantity=1))
    db.session.commit()
    db.session.add(Booking(hold_id=hold.id, event_id=event.id, user_id=user.id, quantity=1))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_idempotency_key_unique_per_user(make_event, make_user):
    event, user = make_event(), make_user()
    hold = _hold(event, user)
    db.session.add(hold)
    db.session.commit()
    db.session.add(IdempotencyRecord(user_id=user.id, idempotency_key="k1", hold_id=hold.id))
    db.session.commit()
    db.session.add(IdempotencyRecord(user_id=user.id, idempotency_key="k1", hold_id=hold.id))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_booking_refs_are_unique_and_prefixed(make_event, make_user):
    event, user = make_event(), make_user()
    refs = set()
    for _ in range(3):
        hold = _hold(event, user)
        db.session.add(hold)
        db.session.commit()
        booking = Booking(hold_id=hold.id, event_id=event.id, user_id=user.id, quantity=1)
        db.session.add(booking)
        db.session.commit()
        assert booking.booking_ref.startswith("BK-")
        refs.add(booking.booking_ref)
    assert len(refs) == 3
