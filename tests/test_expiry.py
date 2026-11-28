"""Step 7: the expiry sweeper (G2) never breaks inventory (G5) and never blocks bookings."""
from sqlalchemy import text

from app.extensions import db
from app.services.expiry import expire_overdue_holds
from tests.helpers import (AJAX, confirm, event_numbers, force_expire, hold_id, new_event)


def status_of(hid):
    return db.session.execute(text("SELECT status FROM holds WHERE id = :i"), {"i": hid}).scalar_one()


def test_sweeper_marks_only_overdue_active_holds(alice, bob):
    ev = new_event(alice, capacity=30)
    overdue = hold_id(bob, ev, 2)
    force_expire(overdue)
    live = hold_id(bob, ev, 3)
    cancelled = hold_id(bob, ev, 1)
    assert bob.delete(f"/api/holds/{cancelled}", headers=AJAX).status_code == 200
    confirmed = hold_id(bob, ev, 4)
    assert confirm(bob, confirmed, "sweep-key-0001").status_code == 201

    assert expire_overdue_holds() == 1
    assert status_of(overdue) == "EXPIRED"
    assert status_of(live) == "ACTIVE"
    assert status_of(cancelled) == "CANCELLED"
    assert status_of(confirmed) == "CONFIRMED"


def test_sweeper_never_changes_availability(alice, bob):
    ev = new_event(alice, capacity=10)
    h1 = hold_id(bob, ev, 4)
    force_expire(h1)
    hold_id(bob, ev, 2)
    before = event_numbers(bob, ev)           # the expired hold already doesn't count (lazy expiry)
    assert before == (2, 0, 8)
    assert expire_overdue_holds() == 1
    assert event_numbers(bob, ev) == before


def test_sweeper_is_idempotent(alice, bob):
    ev = new_event(alice)
    force_expire(hold_id(bob, ev, 2))
    assert expire_overdue_holds() == 1
    assert expire_overdue_holds() == 0


def test_swept_hold_cannot_be_confirmed_or_cancelled(alice, bob):
    ev = new_event(alice, capacity=5)
    hid = hold_id(bob, ev, 5)
    force_expire(hid)
    assert expire_overdue_holds() == 1
    assert bob.get(f"/api/holds/{hid}").get_json()["hold"]["status"] == "EXPIRED"
    assert confirm(bob, hid, "after-sweep-001").status_code == 410
    assert bob.delete(f"/api/holds/{hid}", headers=AJAX).status_code == 410
    assert event_numbers(bob, ev) == (0, 0, 5)


def test_sweeper_skips_rows_locked_by_another_transaction(alice, bob):
    """If a confirm/cancel is working on a hold, the sweeper must not wait for it."""
    ev = new_event(alice, capacity=5)
    hid = hold_id(bob, ev, 2)
    force_expire(hid)

    other = db.engine.connect()          # a second, independent database connection
    try:
        other.execute(text("SELECT id FROM holds WHERE id = :i FOR UPDATE"), {"i": hid})  # takes the row lock
        assert expire_overdue_holds() == 0          # skipped immediately, did not hang
        assert status_of(hid) == "ACTIVE"
    finally:
        other.rollback()
        other.close()

    assert expire_overdue_holds() == 1              # lock released: next sweep picks it up
    assert status_of(hid) == "EXPIRED"
