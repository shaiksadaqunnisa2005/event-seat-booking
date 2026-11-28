"""Step 5: event creation, listing, live availability, capacity rule."""
from datetime import datetime, timedelta, timezone

import pytest

from app.extensions import db
from app.models import Booking, Hold


def future(days=3):
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


def payload(**over):
    base = {"name": "Tech Fest", "description": "Annual fest", "location": "Vijayawada",
            "starts_at": future(), "capacity": 10}
    base.update(over)
    return base


@pytest.fixture()
def alice(app):
    c = app.test_client()
    r = c.post("/api/auth/register", json={"username": "alice_1", "email": "alice@example.com", "password": "Secret123"})
    assert r.status_code == 201
    return c


@pytest.fixture()
def bob(app):
    c = app.test_client()
    r = c.post("/api/auth/register", json={"username": "bob_1", "email": "bob@example.com", "password": "Secret123"})
    assert r.status_code == 201
    return c


def create(client, **over):
    r = client.post("/api/events", json=payload(**over))
    assert r.status_code == 201, r.get_json()
    return r.get_json()["event"]


def test_create_requires_login(client):
    assert client.post("/api/events", json=payload()).status_code == 401


def test_create_event_success(alice):
    ev = create(alice)
    assert ev["capacity"] == 10
    assert ev["available_seats"] == 10
    assert ev["held_seats"] == 0 and ev["booked_seats"] == 0
    assert ev["organiser"] == "alice_1"
    assert ev["created_at"]


@pytest.mark.parametrize("bad", [0, -1, "5", 5.5, True, None, 100001])
def test_invalid_capacity_rejected(alice, bad):
    r = alice.post("/api/events", json=payload(capacity=bad))
    assert r.status_code == 422
    assert "capacity" in r.get_json()["details"]


def test_start_time_needs_timezone_and_future(alice):
    naive = alice.post("/api/events", json=payload(starts_at="2030-01-01T10:00:00"))
    past = alice.post("/api/events", json=payload(starts_at="2000-01-01T10:00:00+00:00"))
    junk = alice.post("/api/events", json=payload(starts_at="tomorrow"))
    for r in (naive, past, junk):
        assert r.status_code == 422
        assert "starts_at" in r.get_json()["details"]


def test_listing_is_public_and_shows_availability(alice, client):
    create(alice, name="First Event", capacity=7)
    r = client.get("/api/events")  # not logged in
    assert r.status_code == 200
    events = r.get_json()["events"]
    assert len(events) == 1
    assert events[0]["available_seats"] == 7


def test_detail_and_missing_event(alice, client):
    ev = create(alice)
    assert client.get(f"/api/events/{ev['id']}").get_json()["event"]["name"] == "Tech Fest"
    assert client.get("/api/events/99999").status_code == 404


def _now_db():
    return datetime.now(timezone.utc)


def test_availability_counts_only_active_unexpired_holds_and_confirmed_bookings(alice, client, app):
    """G5: available = capacity - active holds - confirmed bookings, computed from the DB."""
    ev = create(alice, capacity=20)
    uid = 1
    now = _now_db()

    active = Hold(event_id=ev["id"], user_id=uid, quantity=3, status="ACTIVE",
                  created_at=now, expires_at=now + timedelta(minutes=2))
    expired = Hold(event_id=ev["id"], user_id=uid, quantity=4, status="ACTIVE",
                   created_at=now - timedelta(minutes=5), expires_at=now - timedelta(minutes=3))
    cancelled_hold = Hold(event_id=ev["id"], user_id=uid, quantity=5, status="CANCELLED",
                          created_at=now, expires_at=now + timedelta(minutes=2))
    confirmed_hold = Hold(event_id=ev["id"], user_id=uid, quantity=2, status="CONFIRMED",
                          created_at=now, expires_at=now + timedelta(minutes=2))
    cancelled_booking_hold = Hold(event_id=ev["id"], user_id=uid, quantity=6, status="CONFIRMED",
                                  created_at=now, expires_at=now + timedelta(minutes=2))
    db.session.add_all([active, expired, cancelled_hold, confirmed_hold, cancelled_booking_hold])
    db.session.commit()
    db.session.add_all([
        Booking(hold_id=confirmed_hold.id, event_id=ev["id"], user_id=uid, quantity=2, status="CONFIRMED"),
        Booking(hold_id=cancelled_booking_hold.id, event_id=ev["id"], user_id=uid, quantity=6, status="CANCELLED"),
    ])
    db.session.commit()

    got = client.get(f"/api/events/{ev['id']}").get_json()["event"]
    assert got["held_seats"] == 3        # only the active, unexpired hold
    assert got["booked_seats"] == 2      # only the CONFIRMED booking
    assert got["available_seats"] == 20 - 3 - 2


def test_capacity_change_rules(alice, bob, client, app):
    ev = create(alice, capacity=10)
    uid = 1
    now = _now_db()
    hold = Hold(event_id=ev["id"], user_id=uid, quantity=3, status="ACTIVE",
                created_at=now, expires_at=now + timedelta(minutes=2))
    confirmed = Hold(event_id=ev["id"], user_id=uid, quantity=2, status="CONFIRMED",
                     created_at=now, expires_at=now + timedelta(minutes=2))
    db.session.add_all([hold, confirmed])
    db.session.commit()
    db.session.add(Booking(hold_id=confirmed.id, event_id=ev["id"], user_id=uid, quantity=2, status="CONFIRMED"))
    db.session.commit()
    url = f"/api/events/{ev['id']}"

    assert client.patch(url, json={"capacity": 20}).status_code == 401      # not logged in
    assert bob.patch(url, json={"capacity": 20}).status_code == 403         # not the organiser
    assert alice.patch(url, json={"capacity": 0}).status_code == 422        # invalid
    below = alice.patch(url, json={"capacity": 4})                          # 3 held + 2 booked = 5
    assert below.status_code == 409
    assert below.get_json()["details"]["committed_seats"] == 5
    assert alice.patch(url, json={"capacity": 5}).status_code == 200        # exactly committed: allowed
    up = alice.patch(url, json={"capacity": 50})
    assert up.status_code == 200
    assert up.get_json()["event"]["available_seats"] == 45



def test_login_state_does_not_leak_between_clients(alice, bob, client):
    """Regression test: each client must only ever be itself."""
    assert alice.get("/api/auth/me").get_json()["user"]["username"] == "alice_1"
    assert bob.get("/api/auth/me").get_json()["user"]["username"] == "bob_1"
    assert client.get("/api/auth/me").status_code == 401

    ev = create(alice)
    assert ev["organiser"] == "alice_1"
