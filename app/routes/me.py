from flask import Blueprint, jsonify
from flask_login import current_user, login_required

from ..services.me import my_bookings

bp = Blueprint("me", __name__, url_prefix="/api/me")


@bp.get("/bookings")
@login_required
def bookings():
    return jsonify(my_bookings(current_user))
