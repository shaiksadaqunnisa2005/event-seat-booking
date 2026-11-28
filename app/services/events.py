from ..extensions import db
from ..models import Event
from .errors import ServiceError
from .inventory import committed_seats, lock_event


def event_to_dict(event, held, booked, organiser_name):
    held, booked = int(held), int(booked)
    return {
        "id": event.id,
        "name": event.name,
        "description": event.description,
        "starts_at": event.starts_at.isoformat(),
        "location": event.location,
        "capacity": event.capacity,
        "held_seats": held,
        "booked_seats": booked,
        "available_seats": event.capacity - held - booked,
        "organiser": organiser_name,
        "organiser_id": event.organiser_id,
        "created_at": event.created_at.isoformat() if event.created_at else None,
    }


def create_event(user, clean):
    event = Event(
        organiser_id=user.id,
        name=clean["name"],
        description=clean["description"],
        starts_at=clean["starts_at"],
        location=clean["location"],
        capacity=clean["capacity"],
    )
    db.session.add(event)
    db.session.commit()
    return event_to_dict(event, 0, 0, user.username)


def change_capacity(event_id, user, new_capacity):
    """Change capacity, but never below seats already committed.

    We lock the event row first, so no one can create a hold between our
    'how many seats are committed?' check and our update.
    """
    event = lock_event(event_id)
    if event is None:
        db.session.rollback()
        raise ServiceError("not_found", "Event not found.", 404)
    if event.organiser_id != user.id:
        db.session.rollback()
        raise ServiceError("forbidden", "Only the organiser can change this event.", 403)

    held, booked = committed_seats(event.id)
    committed = held + booked
    if new_capacity < committed:
        db.session.rollback()
        raise ServiceError(
            "capacity_below_committed",
            f"Capacity cannot be below {committed} seats already held or booked.",
            409,
            {"committed_seats": committed, "held_seats": held, "booked_seats": booked},
        )

    event.capacity = new_capacity
    db.session.commit()
    return event_to_dict(event, held, booked, user.username)
