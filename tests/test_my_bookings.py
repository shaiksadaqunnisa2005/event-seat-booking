"""Step 7: the My Bookings dashboard data (G4: only your own records)."""
from app.services.expiry import expire_overdue_holds
from tests.helpers import (AJAX, cancel_booking, confirm, force_expire, hold_id, new_event)

URL = "/api/me/bookings"
BUCKETS = ["active_holds", "expired_holds", "cancelled_holds", "confirmed_bookings", "cancelled_bookings"]


def test_my_bookings_requires_login(client):
    assert client.get(URL).status_code == 401


def test_my_bookings_is_empty_for_a_new_user(bob):
    data = bob.get(URL).get_json()
    assert all(data[b] == [] for b in BUCKETS)
    assert "server_time" in data


def test_my_bookings_groups_everything_correctly(alice, bob):
    ev = new_event(alice, capacity=40)
    active_1 = hold_id(bob, ev, 2)
    active_2 = hold_id(bob, ev, 1)
    cancelled = hold_id(bob, ev, 1)
    assert bob.delete(f"/api/holds/{cancelled}", headers=AJAX).status_code == 200
    expired = hold_id(bob, ev, 3)
    force_expire(expired)
    confirmed_hold = hold_id(bob, ev, 4)
    ref_confirmed = confirm(bob, confirmed_hold, "mb-key-000001").get_json()["booking"]["booking_ref"]
    cancelled_hold = hold_id(bob, ev, 5)
    ref_cancelled = confirm(bob, cancelled_hold, "mb-key-000002").get_json()["booking"]["booking_ref"]
    assert cancel_booking(bob, ref_cancelled).status_code == 200

    data = bob.get(URL).get_json()
    assert [h["id"] for h in data["active_holds"]] == [active_2, active_1]      # newest first
    assert [h["id"] for h in data["expired_holds"]] == [expired]                # lazy expiry, no sweeper yet
    assert [h["id"] for h in data["cancelled_holds"]] == [cancelled]
    assert [b["booking_ref"] for b in data["confirmed_bookings"]] == [ref_confirmed]
    assert [b["booking_ref"] for b in data["cancelled_bookings"]] == [ref_cancelled]

    # a hold that became a booking is shown ONLY as the booking
    all_hold_ids = {h["id"] for k in ("active_holds", "expired_holds", "cancelled_holds") for h in data[k]}
    assert confirmed_hold not in all_hold_ids and cancelled_hold not in all_hold_ids

    top = data["active_holds"][0]
    assert top["seconds_remaining"] > 0 and top["event_name"] == "Tech Fest" and top["quantity"] == 1
    assert data["confirmed_bookings"][0]["event_location"] == "Vijayawada"

    # running the sweeper must not change what the user sees
    assert expire_overdue_holds() == 1
    after = bob.get(URL).get_json()
    ids = lambda d: {k: [x["id"] for x in d[k]] for k in BUCKETS}
    assert ids(after) == ids(data)


def test_my_bookings_shows_only_own_records(alice, bob):
    ev = new_event(alice, capacity=10)
    hold_id(bob, ev, 2)
    bob_ref = confirm(bob, hold_id(bob, ev, 1), "priv-key-0001").get_json()["booking"]["booking_ref"]
    alice_hold = hold_id(alice, ev, 1)

    mine = alice.get(URL).get_json()
    assert [h["id"] for h in mine["active_holds"]] == [alice_hold]
    assert mine["confirmed_bookings"] == [] and mine["cancelled_bookings"] == []
    assert bob_ref not in str(mine)
