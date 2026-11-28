"""Step 5: seat holds (G1 no overselling, G2 expiry, G4 ownership)."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from app.extensions import db
from app.models import Hold

AJAX = {"X-Requested-With": "fetch"}  # DELETE has no JSON body, so it needs this header


def new_event(client, capacity=10):
    r = client.post("/api/events", json={
        "name": "Tech Fest", "description": "d", "location": "Vijayawada", "capacity": capacity,
        "starts_at": (datetime.now(timezone.utc) + timedelta(days=3)).isoformat(),
    })
    assert r.status_code == 201, r.get_json()
    return r.get_json()["event"]["id"]


def hold(client, event_id, qty=1):
    return client.post(f"/api/events/{event_id}/holds", json={"quantity": qty})


def available(client, event_id):
    return client.get(f"/api/events/{event_id}").get_json()["event"]["available_seats"]


def force_expire(hold_id):
    """Pretend time passed, using the DATABASE clock (the same one the app trusts)."""
    db.session.execute(
        text("UPDATE holds SET created_at = clock_timestamp() - interval '5 minutes', "
             "expires_at = clock_timestamp() - interval '3 minutes' WHERE id = :id"),
        {"id": hold_id},
    )
    db.session.commit()


def test_hold_requires_login(alice, client):
    ev = new_event(alice)
    assert hold(client, ev).status_code == 401


def test_successful_hold_reduces_availability(alice, bob, app):
    ev = new_event(alice, capacity=10)
    r = hold(bob, ev, 3)
    assert r.status_code == 201
    body = r.get_json()["hold"]
    duration = app.config["HOLD_DURATION_SECONDS"]
    assert body["status"] == "ACTIVE" and body["quantity"] == 3
    assert duration - 5 <= body["seconds_remaining"] <= duration
    assert available(bob, ev) == 7

    row = db.session.get(Hold, body["id"])
    assert (row.expires_at - row.created_at).total_seconds() == duration  # both from the DB clock


@pytest.mark.parametrize("bad", [0, -1, "2", 2.5, True, None, 7])
def test_invalid_quantity_rejected(alice, bob, bad):
    ev = new_event(alice)
    r = hold(bob, ev, bad)
    assert r.status_code == 422
    assert "quantity" in r.get_json()["details"]
    assert available(bob, ev) == 10


def test_hold_exceeding_availability_rejected(alice, bob):
    ev = new_event(alice, capacity=2)
    r = hold(bob, ev, 3)
    assert r.status_code == 409
    assert r.get_json()["error"] == "insufficient_seats"
    assert r.get_json()["details"]["available_seats"] == 2
    assert available(bob, ev) == 2


def test_last_seats_can_be_held_exactly_then_rejected(alice, bob):
    ev = new_event(alice, capacity=4)
    assert hold(bob, ev, 3).status_code == 201
    assert hold(alice, ev, 1).status_code == 201          # takes the very last seat
    assert available(bob, ev) == 0
    r = hold(bob, ev, 1)
    assert r.status_code == 409
    assert r.get_json()["details"]["available_seats"] == 0


def test_hold_unknown_event_404(bob):
    assert hold(bob, 99999).status_code == 404


def test_cancel_own_hold_restores_seats(alice, bob):
    ev = new_event(alice, capacity=10)
    hid = hold(bob, ev, 4).get_json()["hold"]["id"]
    assert available(bob, ev) == 6
    r = bob.delete(f"/api/holds/{hid}", headers=AJAX)
    assert r.status_code == 200
    assert r.get_json()["hold"]["status"] == "CANCELLED"
    assert available(bob, ev) == 10


def test_cancel_other_users_hold_is_404_and_hold_survives(alice, bob):
    ev = new_event(alice, capacity=10)
    hid = hold(bob, ev, 4).get_json()["hold"]["id"]
    r = alice.delete(f"/api/holds/{hid}", headers=AJAX)
    assert r.status_code == 404
    assert available(alice, ev) == 6                      # bob's hold is untouched


def test_cancel_requires_login(alice, bob, client):
    ev = new_event(alice)
    hid = hold(bob, ev, 1).get_json()["hold"]["id"]
    assert client.delete(f"/api/holds/{hid}", headers=AJAX).status_code == 401


def test_cancel_twice_is_a_conflict(alice, bob):
    ev = new_event(alice)
    hid = hold(bob, ev, 1).get_json()["hold"]["id"]
    assert bob.delete(f"/api/holds/{hid}", headers=AJAX).status_code == 200
    r = bob.delete(f"/api/holds/{hid}", headers=AJAX)
    assert r.status_code == 409
    assert available(bob, ev) == 10                       # not released twice


def test_expired_hold_releases_seats_and_cannot_be_cancelled(alice, bob):
    ev = new_event(alice, capacity=5)
    hid = hold(bob, ev, 5).get_json()["hold"]["id"]
    assert available(bob, ev) == 0
    force_expire(hid)
    assert available(bob, ev) == 5                        # G2: no background job needed
    got = bob.get(f"/api/holds/{hid}").get_json()["hold"]
    assert got["status"] == "EXPIRED" and got["seconds_remaining"] == 0
    assert bob.delete(f"/api/holds/{hid}", headers=AJAX).status_code == 410
    assert hold(alice, ev, 5).status_code == 201          # the freed seats are bookable again


def test_cannot_hold_seats_for_event_that_already_started(alice, bob):
    ev = new_event(alice)
    db.session.execute(text("UPDATE events SET starts_at = clock_timestamp() - interval '1 hour' WHERE id = :i"),
                       {"i": ev})
    db.session.commit()
    r = hold(bob, ev, 1)
    assert r.status_code == 409
    assert r.get_json()["error"] == "event_closed"


def test_get_hold_is_owner_only(alice, bob, client):
    ev = new_event(alice)
    hid = hold(bob, ev, 2).get_json()["hold"]["id"]
    ok = bob.get(f"/api/holds/{hid}")
    assert ok.status_code == 200 and "server_time" in ok.get_json()["hold"]
    assert alice.get(f"/api/holds/{hid}").status_code == 404
    assert client.get(f"/api/holds/{hid}").status_code == 401
