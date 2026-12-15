import re

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from database.db import execute, query
from services import ai_service
from utils import ValidationError, choice, clean_text, login_required, parse_float, parse_int, safe_next

bp = Blueprint("auth", __name__)
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("studentlife.dashboard"))
    if request.method == "POST":
        name = clean_text(request.form.get("name"), "Name", 80)
        email = clean_text(request.form.get("email"), "Email", 120).lower()
        password = request.form.get("password", "")
        if not EMAIL.match(email):
            raise ValidationError("Enter a valid email address.")
        if len(password) < 8:
            raise ValidationError("Password must be at least 8 characters.")
        if password != request.form.get("confirm", ""):
            raise ValidationError("Passwords do not match.")
        if query("SELECT id FROM users WHERE email = ?", (email,), one=True):
            raise ValidationError("An account with this email already exists.")
        user_id = execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, generate_password_hash(password)),
        )
        execute("INSERT INTO profiles (user_id) VALUES (?)", (user_id,))
        session.clear()
        session["user_id"] = user_id
        flash("Welcome to StudentLife AI! Your account is ready.", "success")
        return redirect(url_for("studentlife.dashboard"))
    return render_template("register.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("studentlife.dashboard"))
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        user = query("SELECT * FROM users WHERE email = ?", (email,), one=True)
        if user is None or not check_password_hash(user["password_hash"], request.form.get("password", "")):
            flash("Incorrect email or password.", "danger")
            return render_template("login.html", email=email), 401
        session.clear()
        session["user_id"] = user["id"]
        return redirect(safe_next(request.args.get("next"), url_for("studentlife.dashboard")))
    return render_template("login.html", email="")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


@bp.route("/settings")
@login_required
def settings():
    return render_template("settings.html", ai=ai_service.ai_status())


@bp.route("/settings/profile", methods=["POST"])
@login_required
def update_profile():
    name = clean_text(request.form.get("name"), "Name", 80)
    execute("UPDATE users SET name = ? WHERE id = ?", (name, g.user["id"]))
    execute(
        "UPDATE profiles SET college = ?, course = ?, semester = ?, attendance_target = ?, monthly_budget = ? WHERE user_id = ?",
        (
            clean_text(request.form.get("college"), "College", 120, False),
            clean_text(request.form.get("course"), "Course", 120, False),
            clean_text(request.form.get("semester"), "Semester", 30, False),
            parse_int(request.form.get("attendance_target"), "Attendance target", 1, 100),
            parse_float(request.form.get("monthly_budget"), "Monthly budget", 0, 10000000),
            g.user["id"],
        ),
    )
    flash("Profile updated.", "success")
    return redirect(url_for("auth.settings"))


@bp.route("/settings/ai", methods=["POST"])
@login_required
def update_ai():
    provider = choice(request.form.get("ai_provider") or "gemini", ["gemini", "groq"], "AI provider")
    execute("UPDATE profiles SET ai_provider = ? WHERE user_id = ?", (provider, g.user["id"]))
    flash("AI provider preference saved.", "success")
    return redirect(url_for("auth.settings"))


@bp.route("/settings/password", methods=["POST"])
@login_required
def change_password():
    user = query("SELECT password_hash FROM users WHERE id = ?", (g.user["id"],), one=True)
    if not check_password_hash(user["password_hash"], request.form.get("current", "")):
        raise ValidationError("Current password is incorrect.")
    new = request.form.get("new", "")
    if len(new) < 8:
        raise ValidationError("New password must be at least 8 characters.")
    if new != request.form.get("confirm", ""):
        raise ValidationError("New passwords do not match.")
    execute("UPDATE users SET password_hash = ? WHERE id = ?", (generate_password_hash(new), g.user["id"]))
    flash("Password changed.", "success")
    return redirect(url_for("auth.settings"))
