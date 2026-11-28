from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db
from ..models import User
from ..services.validation import validate_login, validate_registration

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

# Used so that "unknown email" takes about as long as "wrong password".
_DUMMY_HASH = generate_password_hash("not-a-real-password")


def _find_by_email(email: str):
    return db.session.execute(
        select(User).where(func.lower(User.email) == email)
    ).scalar_one_or_none()


@bp.post("/register")
def register():
    clean, errors = validate_registration(request.get_json(silent=True))
    if errors:
        return jsonify(error="validation_failed", details=errors), 422

    if _find_by_email(clean["email"]):
        return jsonify(error="email_taken", message="An account with this email already exists."), 409

    user = User(username=clean["username"], email=clean["email"])
    user.set_password(clean["password"])
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        # Two people registering the same email at the same instant:
        # the database unique index is the final judge.
        db.session.rollback()
        return jsonify(error="email_taken", message="An account with this email already exists."), 409

    login_user(user)
    return jsonify(user=user.to_dict()), 201


@bp.post("/login")
def login():
    clean, errors = validate_login(request.get_json(silent=True))
    if errors:
        return jsonify(error="validation_failed", details=errors), 422

    user = _find_by_email(clean["email"])
    if user is None:
        check_password_hash(_DUMMY_HASH, clean["password"])
        ok = False
    else:
        ok = user.check_password(clean["password"])

    if not ok:
        # Same message either way, so attackers can't discover which emails exist.
        return jsonify(error="invalid_credentials", message="Invalid email or password."), 401

    login_user(user)
    return jsonify(user=user.to_dict()), 200


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    return jsonify(message="Logged out."), 200


@bp.get("/me")
@login_required
def me():
    return jsonify(user=current_user.to_dict()), 200
