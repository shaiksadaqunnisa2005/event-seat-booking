from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from app.extensions import db

AJAX = {"X-Requested-With": "fetch"}


def new_event(client, capacity=10):
    r = client.post("/api/events", json={
        "name": "Tech Fest", "description": "d", "location": "Vijayawada", "capacity": capacity,
        "starts_at": (datetime.now(timezone.utc) + timedelta(days=3)).isoformat(),
    })
    assert r.status_code == 201, r.get_json()
    return r.get_json()["event"]["id"]


def hold(client, event_id, qty=1):
    return client.post(f"/api/events/{event_id}/holds", json={"quantity": qty})


def hold_id(client, event_id, qty=1):
    r = hold(client, event_id, qty)
    assert r.status_code == 201, r.get_json()
    return r.get_json()["hold"]["id"]


def confirm(client, hid, key="key-0000-0001"):
    return client.post(f"/api/holds/{hid}/confirm", headers={"Idempotency-Key": key, **AJAX})


def cancel_booking(client, ref):
    return client.delete(f"/api/bookings/{ref}", headers=AJAX)


def event_numbers(client, event_id):
    e = client.get(f"/api/events/{event_id}").get_json()["event"]
    return e["held_seats"], e["booked_seats"], e["available_seats"]


def available(client, event_id):
    return event_numbers(client, event_id)[2]


def force_expire(hid):
    db.session.execute(
        text("UPDATE holds SET created_at = clock_timestamp() - interval '5 minutes', "
             "expires_at = clock_timestamp() - interval '3 minutes' WHERE id = :id"),
        {"id": hid},
    )
    db.session.commit()


def count_bookings():
    return db.session.execute(text("SELECT count(*) FROM bookings")).scalar_one()


def raw_counts(event_id):
    """Seat totals straight from the tables, bypassing the API (for reconciliation)."""
    held = db.session.execute(
        text("SELECT COALESCE(SUM(quantity),0) FROM holds WHERE event_id=:e AND status='ACTIVE' "
             "AND expires_at > clock_timestamp()"), {"e": event_id}).scalar_one()
    booked = db.session.execute(
        text("SELECT COALESCE(SUM(quantity),0) FROM bookings WHERE event_id=:e AND status='CONFIRMED'"),
        {"e": event_id}).scalar_one()
    return int(held), int(booked)
