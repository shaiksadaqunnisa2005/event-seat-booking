"""Input validation. The backend NEVER trusts the browser's validation."""
import re

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,30}$")


def validate_registration(data):
    """Return (clean_values, errors). errors is {} when everything is valid."""
    errors = {}
    if not isinstance(data, dict):
        return {}, {"body": "Request body must be a JSON object."}

    username = data.get("username")
    email = data.get("email")
    password = data.get("password")

    if not isinstance(username, str) or not USERNAME_RE.match(username.strip()):
        errors["username"] = "Username must be 3-30 characters: letters, numbers, underscore."
    if not isinstance(email, str) or len(email.strip()) > 255 or not EMAIL_RE.match(email.strip()):
        errors["email"] = "Enter a valid email address."
    if not isinstance(password, str):
        errors["password"] = "Password is required."
    elif len(password) < 8 or len(password) > 128:
        errors["password"] = "Password must be 8-128 characters."
    elif not (re.search(r"[A-Za-z]", password) and re.search(r"\d", password)):
        errors["password"] = "Password must contain at least one letter and one number."

    if errors:
        return {}, errors
    return {"username": username.strip(), "email": email.strip().lower(), "password": password}, {}


def validate_login(data):
    if not isinstance(data, dict):
        return {}, {"body": "Request body must be a JSON object."}
    email, password = data.get("email"), data.get("password")
    if not isinstance(email, str) or not email.strip() or not isinstance(password, str) or not password:
        return {}, {"credentials": "Email and password are required."}
    return {"email": email.strip().lower(), "password": password}, {}


# ---------------------------------------------------------------- events
from datetime import datetime, timezone  # noqa: E402

MAX_CAPACITY = 100_000


def _is_real_int(value):
    # bool is a subclass of int in Python, so True would sneak through otherwise.
    return isinstance(value, int) and not isinstance(value, bool)


def validate_capacity(value):
    if not _is_real_int(value) or value < 1 or value > MAX_CAPACITY:
        return None, f"Capacity must be a whole number between 1 and {MAX_CAPACITY}."
    return value, None


def validate_event_create(data, now=None):
    errors = {}
    if not isinstance(data, dict):
        return {}, {"body": "Request body must be a JSON object."}
    now = now or datetime.now(timezone.utc)

    name = data.get("name")
    description = data.get("description", "")
    location = data.get("location")

    if not isinstance(name, str) or not (3 <= len(name.strip()) <= 150):
        errors["name"] = "Name must be 3-150 characters."
    if not isinstance(description, str) or len(description) > 2000:
        errors["description"] = "Description must be text of at most 2000 characters."
    if not isinstance(location, str) or not (2 <= len(location.strip()) <= 200):
        errors["location"] = "Location must be 2-200 characters."

    starts_at = None
    raw = data.get("starts_at")
    if not isinstance(raw, str):
        errors["starts_at"] = "Date and time is required (ISO 8601 with timezone)."
    else:
        try:
            starts_at = datetime.fromisoformat(raw)
        except ValueError:
            errors["starts_at"] = "Date and time is not a valid ISO 8601 value."
        else:
            if starts_at.tzinfo is None:
                errors["starts_at"] = "Date and time must include a timezone, e.g. 2026-12-20T18:00:00+05:30."
            elif starts_at <= now:
                errors["starts_at"] = "Event must start in the future."
            else:
                starts_at = starts_at.astimezone(timezone.utc)

    capacity, cap_err = validate_capacity(data.get("capacity"))
    if cap_err:
        errors["capacity"] = cap_err

    if errors:
        return {}, errors
    return {
        "name": name.strip(),
        "description": description.strip(),
        "location": location.strip(),
        "starts_at": starts_at,
        "capacity": capacity,
    }, {}


# ----------------------------------------------------------------- holds
def validate_hold_quantity(data, max_seats):
    if not isinstance(data, dict):
        return None, "Request body must be a JSON object."
    qty = data.get("quantity")
    if not _is_real_int(qty) or qty < 1 or qty > max_seats:
        return None, f"Quantity must be a whole number between 1 and {max_seats}."
    return qty, None


# ------------------------------------------------------- idempotency key
IDEMPOTENCY_KEY_RE = re.compile(r"[A-Za-z0-9_.:\-]{8,128}")


def validate_idempotency_key(raw):
    """Return (key, problem). problem is None, 'missing' or 'malformed'."""
    if raw is None or raw == "":
        return None, "missing"
    if not IDEMPOTENCY_KEY_RE.fullmatch(raw):
        return None, "malformed"
    return raw, None
