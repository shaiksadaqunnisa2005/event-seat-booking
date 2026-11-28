from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from ..services import bookings as booking_service
from ..services.validation import validate_idempotency_key

bp = Blueprint("bookings", __name__, url_prefix="/api")


@bp.post("/holds/<int:hold_id>/confirm")
@login_required
def confirm_hold(hold_id):
    key, problem = validate_idempotency_key(request.headers.get("Idempotency-Key"))
    if problem == "missing":
        return jsonify(
            error="idempotency_key_required",
            message="Send an Idempotency-Key header (8-128 characters).",
        ), 400
    if problem == "malformed":
        return jsonify(
            error="validation_failed",
            details={"idempotency_key": "Use 8-128 characters: letters, numbers, - _ . :"},
        ), 422
    booking, created = booking_service.confirm_hold(current_user, hold_id, key)
    return jsonify(booking=booking, replayed=not created), (201 if created else 200)


@bp.get("/bookings/<string:booking_ref>")
@login_required
def get_booking(booking_ref):
    return jsonify(booking=booking_service.get_booking(current_user, booking_ref))


@bp.delete("/bookings/<string:booking_ref>")
@login_required
def cancel_booking(booking_ref):
    return jsonify(booking=booking_service.cancel_booking(current_user, booking_ref))
