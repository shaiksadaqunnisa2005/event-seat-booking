"""HTML pages. They are thin shells: the data comes from the JSON API via fetch()."""
from flask import Blueprint, abort, redirect, render_template
from flask_login import current_user, login_required

from ..extensions import db
from ..models import Event

bp = Blueprint("pages", __name__)


@bp.get("/")
def home():
    return render_template("home.html")


@bp.get("/events")
def events_page():
    return render_template("events.html")


@bp.get("/events/new")
@login_required
def new_event_page():
    return render_template("create_event.html")


@bp.get("/events/<int:event_id>")
def event_page(event_id):
    if db.session.get(Event, event_id) is None:
        abort(404)
    return render_template("event_detail.html", event_id=event_id)


@bp.get("/my-bookings")
@login_required
def my_bookings_page():
    return render_template("my_bookings.html")


@bp.get("/bookings/<string:booking_ref>")
@login_required
def booking_page(booking_ref):
    return render_template("booking.html", booking_ref=booking_ref)


@bp.get("/login")
def login_page():
    if current_user.is_authenticated:
        return redirect("/events")
    return render_template("login.html")


@bp.get("/register")
def register_page():
    if current_user.is_authenticated:
        return redirect("/events")
    return render_template("register.html")
