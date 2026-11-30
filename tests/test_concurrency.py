
"""Step 8: the proof. Real threads, real PostgreSQL, no mocks.

Covers G1 (no oversell), G3 (idempotent confirm under parallel duplicates),
G5 (the books reconcile) and a NEGATIVE CONTROL that shows these tests would
catch a missing lock.

Run with -s to see the printed numbers:
pytest tests/test_concurrency.py -v -s
"""

import random
from collections import Counter
from threading import Barrier

from sqlalchemy import select, text

from app.extensions import db
from app.models import Event
from app.services import holds as holds_service
from app.services.inventory import (
    committed_seats as real_committed_seats,
    lock_event as real_lock_event,
)
from tests.helpers import (
    AJAX,
    confirm,
    count_bookings,
    event_numbers,
    fire_together,
    hold,
    hold_id,
    logged_in_clients,
    make_users,
    new_event,
    raw_counts,
)


def check_books_reconcile(client, ev, capacity):
    """API numbers must equal the raw tables, and the capacity rule must hold."""
    api_held, api_booked, api_available = event_numbers(client, ev)
    raw_held, raw_booked = raw_counts(ev)

    assert (api_held, api_booked) == (raw_held, raw_booked)
    assert raw_held + raw_booked <= capacity
    assert api_available == capacity - raw_held - raw_booked

    return raw_held, raw_booked


# --------------------------------------------------------------------------- G1

def test_100_simultaneous_requests_for_10_seats_allocate_exactly_10(app, alice):
    ev = new_event(alice, capacity=10)
    clients = logged_in_clients(app, make_users(100))

    results = fire_together(clients, lambda c, i: hold(c, ev, 1))

    codes = Counter(code for code, _ in results)
    print(f"\n[G1] 100 simultaneous holds for 10 seats -> {dict(codes)}")

    assert codes == {201: 10, 409: 90}
    assert all(
        body["error"] == "insufficient_seats"
        for code, body in results if code == 409
    )
    assert check_books_reconcile(alice, ev, 10) == (10, 0)
    assert event_numbers(alice, ev)[2] == 0


def test_last_seat_goes_to_exactly_one_user(app, alice):
    clients = logged_in_clients(app, make_users(10))

    for round_no in range(3):
        ev = new_event(alice, capacity=1)
        results = fire_together(clients, lambda c, i: hold(c, ev, 1))

        codes = Counter(code for code, _ in results)
        print(f"\n[G1] last-seat round {round_no + 1}: {dict(codes)}")

        assert codes == {201: 1, 409: 9}, (
            f"round {round_no + 1}: {dict(codes)}"
        )
        assert check_books_reconcile(alice, ev, 1) == (1, 0)


def test_mixed_quantities_never_exceed_capacity(app, alice):
    ev = new_event(alice, capacity=50)
    rng = random.Random(2026)
    wanted = [rng.randint(1, 6) for _ in range(60)]
    clients = logged_in_clients(app, make_users(60))

    results = fire_together(
        clients, lambda c, i: hold(c, ev, wanted[i])
    )

    assert {code for code, _ in results} <= {201, 409}

    accepted = sum(
        wanted[i]
        for i, (code, _) in enumerate(results)
        if code == 201
    )

    held, booked = check_books_reconcile(alice, ev, 50)

    print(
        f"\n[G1] wanted {sum(wanted)} seats for capacity 50 "
        f"-> allocated {held}"
    )

    assert held == accepted and booked == 0
    assert accepted <= 50


# --------------------------------------------------------------------------- G3

def test_parallel_duplicate_confirms_create_exactly_one_booking(
    app, alice, bob
):
    ev = new_event(alice, capacity=10)
    hid = hold_id(bob, ev, 3)
    clients = logged_in_clients(
        app, ["bob@example.com"] * 20
    )

    results = fire_together(
        clients,
        lambda c, i: confirm(c, hid, "parallel-dup-key-1")
    )

    codes = Counter(code for code, _ in results)
    print(f"\n[G3] 20 simultaneous confirms, same key -> {dict(codes)}")

    assert codes == {201: 1, 200: 19}
    assert len({
        body["booking"]["booking_ref"]
        for _, body in results
    }) == 1
    assert count_bookings() == 1
    assert check_books_reconcile(bob, ev, 10) == (0, 3)


def test_confirm_and_cancel_racing_on_one_hold_never_both_win(
    app, alice, bob
):
    ev = new_event(alice, capacity=10)
    holds = [hold_id(bob, ev, 1) for _ in range(10)]
    clients = logged_in_clients(
        app, ["bob@example.com"] * 20
    )

    def action(c, i):
        if i < 10:
            return confirm(
                c, holds[i], f"race-confirm-{i:04d}"
            )

        return c.delete(
            f"/api/holds/{holds[i - 10]}",
            headers=AJAX
        )

    results = fire_together(clients, action)

    assert {code for code, _ in results} <= {200, 201, 409}

    confirm_won = [code == 201 for code, _ in results[:10]]
    cancel_won = [code == 200 for code, _ in results[10:]]

    for k in range(10):
        assert confirm_won[k] != cancel_won[k], (
            f"hold {k}: confirm and cancel must not both win or both lose"
        )

    confirmed = sum(confirm_won)

    print(
        f"\n[G3/G5] 10 confirm-vs-cancel races -> "
        f"confirm won {confirmed}, cancel won {10 - confirmed}"
    )

    assert count_bookings() == confirmed
    assert check_books_reconcile(bob, ev, 10) == (0, confirmed)


# ------------------------------------------------------------ negative control

def slow_but_safe_lock(event_id):
    """The real lock, plus a pause while holding it."""
    event = real_lock_event(event_id)
    db.session.execute(text("SELECT pg_sleep(0.05)"))
    return event


def lock_free_with_pause(event_id):
    """A plain SELECT without the event row lock."""
    event = db.session.execute(
        select(Event).where(Event.id == event_id)
    ).scalar_one_or_none()

    db.session.execute(text("SELECT pg_sleep(0.1)"))
    return event


def _twenty_holds_for_ten_seats(
    app, alice, monkeypatch, lock_fn, synchronize_count=False
):
    ev = new_event(alice, capacity=10)
    clients = logged_in_clients(app, make_users(20))

    monkeypatch.setattr(holds_service, "lock_event", lock_fn)

    if synchronize_count:
        # Each request reads the seat count first.
        # Then all 20 wait here until every request has read it.
        # Without the row lock, all 20 can see 10 seats available.
        count_barrier = Barrier(20)

        def synchronized_committed_seats(event_id):
            counts = real_committed_seats(event_id)
            count_barrier.wait(timeout=30)
            return counts

        monkeypatch.setattr(
            holds_service,
            "committed_seats",
            synchronized_committed_seats
        )

    results = fire_together(
        clients,
        lambda c, i: hold(c, ev, 1)
    )

    held, _ = raw_counts(ev)

    return Counter(code for code, _ in results), held


def test_widened_race_window_with_the_lock_still_never_oversells(
    app, alice, monkeypatch
):
    codes, held = _twenty_holds_for_ten_seats(
        app, alice, monkeypatch, slow_but_safe_lock
    )

    print(
        f"\n[control A] WITH the lock, slowed down: "
        f"{dict(codes)}, seats held = {held}"
    )

    assert held == 10
    assert codes == {201: 10, 409: 10}


def test_negative_control_without_the_lock_the_same_race_oversells(
    app, alice, monkeypatch
):
    """Prove that removing the row lock allows overselling.

    All 20 requests read the availability before any can insert.
    """

    codes, held = _twenty_holds_for_ten_seats(
        app,
        alice,
        monkeypatch,
        lock_free_with_pause,
        synchronize_count=True
    )

    print(
        f"\n[control B] WITHOUT the lock: "
        f"{dict(codes)}, seats held = {held} (capacity 10)"
    )

    assert held > 10, (
        f"expected an oversell without the lock, "
        f"but only {held} seats were held"
    )
