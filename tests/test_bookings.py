"""Step 6: confirm (G3 idempotency, G2, G4), cancel booking, reconciliation (G5)."""
import pytest

from tests.helpers import (AJAX, available, cancel_booking, confirm, count_bookings,
                           event_numbers, force_expire, hold, hold_id, new_event, raw_counts)


# ------------------------------------------------------------ input checks
def test_confirm_requires_login(alice, bob, client):
    ev = new_event(alice)
    hid = hold_id(bob, ev)
    assert confirm(client, hid).status_code == 401


def test_confirm_without_idempotency_key_is_rejected(alice, bob):
    ev = new_event(alice)
    hid = hold_id(bob, ev)
    r = bob.post(f"/api/holds/{hid}/confirm", headers=AJAX)
    assert r.status_code == 400
    assert r.get_json()["error"] == "idempotency_key_required"
    assert count_bookings() == 0


@pytest.mark.parametrize("bad", ["short", "has spaces in the key", "x" * 129, "bad/slash/key-123"])
def test_confirm_with_malformed_key_is_rejected(alice, bob, bad):
    ev = new_event(alice)
    hid = hold_id(bob, ev)
    r = confirm(bob, hid, bad)
    assert r.status_code == 422
    assert "idempotency_key" in r.get_json()["details"]
    assert count_bookings() == 0


# ------------------------------------------------------------ G3 idempotency
def test_confirm_converts_hold_without_changing_availability(alice, bob):
    ev = new_event(alice, capacity=10)
    hid = hold_id(bob, ev, 3)
    assert event_numbers(bob, ev) == (3, 0, 7)
    r = confirm(bob, hid, "key-success-1")
    assert r.status_code == 201
    body = r.get_json()
    b = body["booking"]
    assert body["replayed"] is False
    assert b["booking_ref"].startswith("BK-") and b["hold_id"] == hid
    assert b["quantity"] == 3 and b["status"] == "CONFIRMED"
    assert event_numbers(bob, ev) == (0, 3, 7)      # seats moved held -> booked, none lost


def test_same_key_returns_the_original_booking(alice, bob):
    ev = new_event(alice, capacity=10)
    hid = hold_id(bob, ev, 3)
    first = confirm(bob, hid, "key-retry-001").get_json()["booking"]
    again = confirm(bob, hid, "key-retry-001")
    assert again.status_code == 200
    assert again.get_json()["replayed"] is True
    assert again.get_json()["booking"]["id"] == first["id"]
    assert again.get_json()["booking"]["booking_ref"] == first["booking_ref"]
    assert count_bookings() == 1
    assert event_numbers(bob, ev) == (0, 3, 7)


def test_many_retries_still_one_booking(alice, bob):
    ev = new_event(alice, capacity=10)
    hid = hold_id(bob, ev, 2)
    refs = {confirm(bob, hid, "key-many-0001").get_json()["booking"]["booking_ref"] for _ in range(6)}
    assert len(refs) == 1
    assert count_bookings() == 1
    assert available(bob, ev) == 8


def test_different_key_on_confirmed_hold_does_not_create_second_booking(alice, bob):
    ev = new_event(alice)
    hid = hold_id(bob, ev, 2)
    first = confirm(bob, hid, "key-first-0001").get_json()["booking"]
    r = confirm(bob, hid, "key-second-0002")
    assert r.status_code == 409
    assert r.get_json()["error"] == "hold_already_confirmed"
    assert r.get_json()["details"]["booking_ref"] == first["booking_ref"]
    assert count_bookings() == 1


def test_same_key_on_a_different_hold_is_refused(alice, bob):
    ev = new_event(alice, capacity=10)
    h1, h2 = hold_id(bob, ev, 2), hold_id(bob, ev, 1)
    assert confirm(bob, h1, "shared-key-001").status_code == 201
    r = confirm(bob, h2, "shared-key-001")
    assert r.status_code == 409
    assert r.get_json()["error"] == "idempotency_key_reused"
    assert bob.get(f"/api/holds/{h2}").get_json()["hold"]["status"] == "ACTIVE"   # untouched
    assert count_bookings() == 1
    assert event_numbers(bob, ev) == (1, 2, 7)


def test_idempotency_keys_are_scoped_per_user(alice, bob):
    ev = new_event(alice, capacity=10)
    hb, ha = hold_id(bob, ev, 1), hold_id(alice, ev, 1)
    b1 = confirm(bob, hb, "same-key-text-1").get_json()["booking"]
    b2 = confirm(alice, ha, "same-key-text-1")
    assert b2.status_code == 201
    assert b2.get_json()["booking"]["booking_ref"] != b1["booking_ref"]
    assert count_bookings() == 2


# ------------------------------------------------------------ G4 ownership
def test_cannot_confirm_someone_elses_hold(alice, bob):
    ev = new_event(alice, capacity=10)
    hid = hold_id(bob, ev, 2)
    r = confirm(alice, hid, "key-steal-0001")
    assert r.status_code == 404
    assert bob.get(f"/api/holds/{hid}").get_json()["hold"]["status"] == "ACTIVE"
    assert count_bookings() == 0
    assert event_numbers(bob, ev) == (2, 0, 8)


def test_cannot_view_or_cancel_someone_elses_booking(alice, bob, client):
    ev = new_event(alice, capacity=10)
    ref = confirm(bob, hold_id(bob, ev, 4)).get_json()["booking"]["booking_ref"]
    assert bob.get(f"/api/bookings/{ref}").status_code == 200
    assert alice.get(f"/api/bookings/{ref}").status_code == 404
    assert client.get(f"/api/bookings/{ref}").status_code == 401
    assert cancel_booking(alice, ref).status_code == 404
    assert bob.get(f"/api/bookings/{ref}").get_json()["booking"]["status"] == "CONFIRMED"
    assert event_numbers(bob, ev) == (0, 4, 6)


def test_cancel_booking_requires_login(alice, bob, client):
    ev = new_event(alice)
    ref = confirm(bob, hold_id(bob, ev)).get_json()["booking"]["booking_ref"]
    assert cancel_booking(client, ref).status_code == 401


# ------------------------------------------------------------ G2 expiry / state
def test_cannot_confirm_an_expired_hold(alice, bob):
    ev = new_event(alice, capacity=5)
    hid = hold_id(bob, ev, 5)
    force_expire(hid)
    r = confirm(bob, hid, "key-late-00001")
    assert r.status_code == 410
    assert r.get_json()["error"] == "hold_expired"
    assert count_bookings() == 0
    assert available(bob, ev) == 5


def test_cannot_confirm_a_cancelled_hold(alice, bob):
    ev = new_event(alice)
    hid = hold_id(bob, ev, 2)
    assert bob.delete(f"/api/holds/{hid}", headers=AJAX).status_code == 200
    r = confirm(bob, hid, "key-cancelled-1")
    assert r.status_code == 409
    assert r.get_json()["error"] == "hold_not_active"
    assert count_bookings() == 0


# ------------------------------------------------------------ cancel booking
def test_cancel_booking_restores_seats(alice, bob):
    ev = new_event(alice, capacity=10)
    ref = confirm(bob, hold_id(bob, ev, 4)).get_json()["booking"]["booking_ref"]
    assert available(bob, ev) == 6
    r = cancel_booking(bob, ref)
    assert r.status_code == 200
    b = r.get_json()["booking"]
    assert b["status"] == "CANCELLED" and b["cancelled_at"]
    assert event_numbers(bob, ev) == (0, 0, 10)


def test_cancel_booking_twice_does_not_restore_seats_twice(alice, bob):
    ev = new_event(alice, capacity=10)
    ref = confirm(bob, hold_id(bob, ev, 4)).get_json()["booking"]["booking_ref"]
    assert cancel_booking(bob, ref).status_code == 200
    r = cancel_booking(bob, ref)
    assert r.status_code == 409
    assert r.get_json()["error"] == "booking_not_active"
    assert event_numbers(bob, ev) == (0, 0, 10)


def test_replaying_confirm_after_cancel_returns_cancelled_booking_not_a_new_one(alice, bob):
    ev = new_event(alice, capacity=10)
    hid = hold_id(bob, ev, 4)
    ref = confirm(bob, hid, "key-replay-0001").get_json()["booking"]["booking_ref"]
    cancel_booking(bob, ref)
    r = confirm(bob, hid, "key-replay-0001")
    assert r.status_code == 200
    assert r.get_json()["booking"]["booking_ref"] == ref
    assert r.get_json()["booking"]["status"] == "CANCELLED"
    assert count_bookings() == 1
    assert available(bob, ev) == 10                 # seats were not consumed again


# ------------------------------------------------------------ edge cases
def test_huge_or_nonsense_ids_are_clean_404s(alice, bob):
    ev = new_event(alice)
    big = 10 ** 20
    assert bob.post(f"/api/events/{big}/holds", json={"quantity": 1}).status_code == 404
    assert bob.get(f"/api/holds/{big}").status_code == 404
    assert bob.delete(f"/api/holds/{big}", headers=AJAX).status_code == 404
    assert confirm(bob, big, "key-huge-00001").status_code == 404
    assert bob.get("/api/holds/0").status_code == 404
    assert bob.delete("/api/holds/0", headers=AJAX).status_code == 404
    assert bob.get("/api/holds/2147483648").status_code == 404
    assert bob.delete("/api/holds/2147483648", headers=AJAX).status_code == 404   # was 405 before the fix
    assert alice.patch(f"/api/events/{big}", json={"capacity": 5}).status_code == 404  # was 405 before the fix
    assert bob.get(f"/api/events/{big}").status_code == 404
    assert cancel_booking(bob, "BK-ZZZ").status_code == 404
    assert bob.get("/api/bookings/not-a-ref").status_code == 404
    assert available(bob, ev) == 10


def test_huge_numbers_are_rejected_not_crashed(alice, bob):
    ev = new_event(alice)
    r = hold(bob, ev, 10 ** 30)
    assert r.status_code == 422
    r = alice.post("/api/events", json={
        "name": "Huge", "description": "", "location": "Nowhere", "capacity": 10 ** 30,
        "starts_at": "2099-01-01T10:00:00+00:00"})
    assert r.status_code == 422
    assert available(bob, ev) == 10


# ------------------------------------------------------------ G5 reconciliation
def test_inventory_reconciles_after_a_mix_of_operations(alice, bob):
    ev = new_event(alice, capacity=20)

    ref_bob = confirm(bob, hold_id(bob, ev, 3), "recon-key-0001").get_json()["booking"]["booking_ref"]  # booked 3
    h_cancel = hold_id(alice, ev, 4)
    assert alice.delete(f"/api/holds/{h_cancel}", headers=AJAX).status_code == 200                      # released
    hold_id(bob, ev, 5)                                                                                  # held 5
    h_expire = hold_id(alice, ev, 2)
    force_expire(h_expire)                                                                               # expired
    confirm(alice, hold_id(alice, ev, 6), "recon-key-0002")                                              # booked 9
    assert cancel_booking(bob, ref_bob).status_code == 200                                               # booked 6

    api_held, api_booked, api_available = event_numbers(bob, ev)
    raw_held, raw_booked = raw_counts(ev)
    assert (api_held, api_booked, api_available) == (5, 6, 9)
    assert (raw_held, raw_booked) == (api_held, api_booked)          # API agrees with the raw tables
    assert api_available == 20 - raw_held - raw_booked
    assert raw_held + raw_booked <= 20                               # G1 invariant
