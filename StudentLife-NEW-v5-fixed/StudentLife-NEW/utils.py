import re
import secrets
from datetime import date, datetime
from functools import wraps

from flask import abort, current_app, g, jsonify, redirect, request, session, url_for


class ValidationError(Exception):
    pass


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            if request.path.startswith("/api/"):
                return jsonify(error="Your session has expired. Please log in again."), 401
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


def check_csrf():
    if not current_app.config.get("CSRF_ENABLED", True):
        return
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        sent = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token") or ""
        expected = session.get("csrf", "")
        if not expected or not secrets.compare_digest(sent, expected):
            abort(400, "Security token missing or expired. Refresh the page and try again.")


def safe_next(target, default):
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return default


def clean_text(value, label, max_len=200, required=True):
    value = (value or "").strip()
    if required and not value:
        raise ValidationError(f"{label} is required.")
    if len(value) > max_len:
        raise ValidationError(f"{label} must be at most {max_len} characters.")
    return value


def parse_date(value, label="Date", required=True):
    value = (value or "").strip()
    if not value and not required:
        return ""
    try:
        return datetime.strptime(value, "%Y-%m-%d").date().isoformat()
    except ValueError:
        raise ValidationError(f"{label} must be a valid date.")


def parse_datetime(value, label="Date and time"):
    value = (value or "").strip().replace("T", " ")
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M").strftime("%Y-%m-%d %H:%M")
    except ValueError:
        raise ValidationError(f"{label} must be a valid date and time.")


def parse_time(value, label="Time"):
    value = (value or "").strip()
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", value):
        raise ValidationError(f"{label} must be in HH:MM format.")
    return value


def parse_float(value, label, minimum=None, maximum=None):
    try:
        number = float(str(value).strip())
    except (TypeError, ValueError):
        raise ValidationError(f"{label} must be a number.")
    if number != number or number in (float("inf"), float("-inf")):
        raise ValidationError(f"{label} must be a valid number.")
    if minimum is not None and number < minimum:
        raise ValidationError(f"{label} must be at least {minimum:g}.")
    if maximum is not None and number > maximum:
        raise ValidationError(f"{label} must be at most {maximum:g}.")
    return number


def parse_int(value, label, minimum=None, maximum=None):
    number = parse_float(value, label, minimum, maximum)
    if number != int(number):
        raise ValidationError(f"{label} must be a whole number.")
    return int(number)


def choice(value, options, label):
    value = (value or "").strip().lower()
    if value not in options:
        raise ValidationError(f"{label} must be one of: {', '.join(options)}.")
    return value


def today():
    return date.today().isoformat()


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def owned_or_404(table, row_id, user_id):
    from database.db import query

    row = query(f"SELECT * FROM {table} WHERE id = ? AND user_id = ?", (row_id, user_id), one=True)
    if row is None:
        abort(404)
    return row
