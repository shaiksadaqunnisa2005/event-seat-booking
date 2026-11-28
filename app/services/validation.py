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
