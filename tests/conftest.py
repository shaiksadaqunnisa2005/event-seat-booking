"""Test setup. Tests run against a REAL PostgreSQL database (TEST_DATABASE_URL)."""
from datetime import datetime, timedelta, timezone

import pytest
from flask import g

from app import create_app
from app.config import TestConfig
from app.extensions import db
from app.models import Event, User


@pytest.fixture()
def app():
    app = create_app(TestConfig)

    # WHY THIS HOOK EXISTS
    # The fixture below keeps ONE app context open for the whole test, so tests
    # can use db.session directly. Flask reuses that open context for every
    # request the test clients make, which means Flask's `g` object is SHARED
    # by all requests, including requests from different clients.
    # Flask-Login caches the logged-in user on `g`, so without this reset the
    # last user to log in would appear logged in on EVERY client (an anonymous
    # client would look like Bob). In production each request gets a fresh `g`,
    # so this only makes the tests behave like production.
    @app.before_request
    def reset_cached_login_user():
        g.pop("_login_user", None)

    with app.app_context():
        db.drop_all()
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()
        db.engine.dispose()  # close this test's pooled connections so they never pile up


@pytest.fixture()
def make_user(app):
    counter = {"n": 0}

    def _make(username=None):
        counter["n"] += 1
        n = counter["n"]
        user = User(username=username or f"user{n}", email=f"user{n}@example.com")
        user.set_password("Password123!")
        db.session.add(user)
        db.session.commit()
        return user

    return _make


@pytest.fixture()
def make_event(app, make_user):
    def _make(capacity=10, organiser=None):
        organiser = organiser or make_user()
        event = Event(
            organiser_id=organiser.id,
            name="Test Event",
            description="desc",
            starts_at=datetime.now(timezone.utc) + timedelta(days=7),
            location="Vijayawada",
            capacity=capacity,
        )
        db.session.add(event)
        db.session.commit()
        return event

    return _make


@pytest.fixture()
def client(app):
    """A brand-new client with its own empty cookie jar = a logged-out visitor."""
    return app.test_client()


@pytest.fixture()
def alice(app):
    c = app.test_client()
    r = c.post("/api/auth/register",
               json={"username": "alice_1", "email": "alice@example.com", "password": "Secret123"})
    assert r.status_code == 201
    return c


@pytest.fixture()
def bob(app):
    c = app.test_client()
    r = c.post("/api/auth/register",
               json={"username": "bob_1", "email": "bob@example.com", "password": "Secret123"})
    assert r.status_code == 201
    return c
