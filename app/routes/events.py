from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from ..services import events as event_service
from ..services.errors import ServiceError
from ..services.inventory import get_event_with_counts, list_events_with_counts
from ..services.validation import validate_capacity, validate_event_create

bp = Blueprint("events", __name__, url_prefix="/api/events")


@bp.get("")
def list_events():
    """Public: anyone can browse. Availability is recalculated on every request."""
    rows = list_events_with_counts()
    return jsonify(events=[event_service.event_to_dict(*row[:3], row[3]) for row in rows])


@bp.get("/<int:event_id>")
def event_detail(event_id):
    row = get_event_with_counts(event_id)
    if row is None:
        return jsonify(error="not_found", message="Event not found."), 404
    event, held, booked, organiser = row
    return jsonify(event=event_service.event_to_dict(event, held, booked, organiser))


@bp.post("")
@login_required
def create_event():
    clean, errors = validate_event_create(request.get_json(silent=True))
    if errors:
        return jsonify(error="validation_failed", details=errors), 422
    return jsonify(event=event_service.create_event(current_user, clean)), 201


@bp.patch("/<int:event_id>")
@login_required
def update_event(event_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or "capacity" not in data:
        return jsonify(error="validation_failed", details={"capacity": "Capacity is required."}), 422
    capacity, err = validate_capacity(data["capacity"])
    if err:
        return jsonify(error="validation_failed", details={"capacity": err}), 422
    try:
        event = event_service.change_capacity(event_id, current_user, capacity)
    except ServiceError as e:
        body, status = e.to_response()
        return jsonify(body), status
    return jsonify(event=event)
