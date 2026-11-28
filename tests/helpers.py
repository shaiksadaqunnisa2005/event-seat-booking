import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from sqlalchemy import text
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import User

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


# ------------------------------------------------------------------ concurrency harness
def make_users(n, prefix="load"):
    """Create n users straight in the database and return their emails.

    They all share the password 'Secret123', stored with a deliberately CHEAP hash
    (1 iteration) so logging in 100 test users is fast. Real registrations still use
    the strong default hash; this shortcut exists only inside tests.
    """
    cheap = generate_password_hash("Secret123", method="pbkdf2:sha256:1")
    users = [User(username=f"{prefix}_{i}", email=f"{prefix}{i}@example.com", password_hash=cheap)
             for i in range(n)]
    db.session.add_all(users)
    db.session.commit()
    return [u.email for u in users]


def logged_in_clients(app, emails, password="Secret123"):
    """One independent, logged-in test client per email (own cookie jar)."""
    clients = []
    for email in emails:
        c = app.test_client()
        r = c.post("/api/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.get_json()
        clients.append(c)
    return clients


def fire_together(clients, action):
    """Run action(client, i) in one thread per client, released at the SAME instant.

    A Barrier makes every thread wait until all are ready, then lets them all go.
    Returns [(status_code, json_body), ...] in client order.
    """
    barrier = threading.Barrier(len(clients))

    def worker(i):
        barrier.wait(timeout=60)
        resp = action(clients[i], i)
        return resp.status_code, resp.get_json()

    with ThreadPoolExecutor(max_workers=len(clients)) as pool:
        return list(pool.map(worker, range(len(clients))))
