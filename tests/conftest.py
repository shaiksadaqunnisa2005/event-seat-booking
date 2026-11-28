"""Test setup. Tests run against a REAL PostgreSQL database (TEST_DATABASE_URL)."""
from datetime import datetime, timedelta, timezone

import pytest

from app import create_app
from app.config import TestConfig
from app.extensions import db
from app.models import Event, User


@pytest.fixture()
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.drop_all()
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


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
    return app.test_client()
