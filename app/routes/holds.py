from flask import Blueprint, current_app, jsonify, request
from flask_login import current_user, login_required

from ..services import holds as hold_service
from ..services.validation import validate_hold_quantity

bp = Blueprint("holds", __name__, url_prefix="/api")


@bp.post("/events/<int:event_id>/holds")
@login_required
def create_hold(event_id):
    quantity, err = validate_hold_quantity(
        request.get_json(silent=True), current_app.config["MAX_SEATS_PER_HOLD"]
    )
    if err:
        return jsonify(error="validation_failed", details={"quantity": err}), 422
    return jsonify(hold=hold_service.create_hold(current_user, event_id, quantity)), 201


@bp.get("/holds/<int:hold_id>")
@login_required
def get_hold(hold_id):
    return jsonify(hold=hold_service.get_hold(current_user, hold_id))


@bp.delete("/holds/<int:hold_id>")
@login_required
def cancel_hold(hold_id):
    return jsonify(hold=hold_service.cancel_hold(current_user, hold_id))
