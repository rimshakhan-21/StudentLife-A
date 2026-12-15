import logging
import os

from flask import Flask, flash, g, jsonify, redirect, render_template, request, session, url_for
from werkzeug.exceptions import HTTPException

import illustrations
from config import Config
from database import db
from routes import auth, learnmate, studentlife
from services import ai_service
from services.ai_service import AIError
from utils import ValidationError, check_csrf, csrf_token


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    with app.app_context():
        db.init_db()

    @app.before_request
    def load_user():
        g.user = None
        g.ai_provider = ""
        user_id = session.get("user_id")
        if user_id:
            row = db.query(
                """SELECT u.id, u.name, u.email, p.college, p.course, p.semester,
                          p.attendance_target, p.monthly_budget, p.ai_provider
                   FROM users u JOIN profiles p ON p.user_id = u.id WHERE u.id = ?""",
                (user_id,),
                one=True,
            )
            if row is None:
                session.clear()
            else:
                g.user = row
                g.ai_provider = row["ai_provider"] or ""
        check_csrf()

    app.jinja_env.globals.update(art=illustrations.art, pip=illustrations.pip, subject_art=illustrations.subject_art)

    NAV = [
        ("home", "Home", "fa-house", "studentlife.dashboard", []),
        ("myday", "My Day", "fa-sun", "studentlife.my_day", [
            ("studentlife.tasks", "Tasks", "fa-list-check"), ("studentlife.reminders", "Reminders", "fa-bell"),
            ("studentlife.planner", "Daily Planner", "fa-calendar-days")]),
        ("academics", "Academics", "fa-graduation-cap", "studentlife.academics", [
            ("studentlife.attendance", "Attendance", "fa-user-check"), ("learnmate.progress", "Progress & Stats", "fa-chart-line")]),
        ("buddy", "Study Buddy", "fa-robot", "learnmate.hub", [
            ("learnmate.pdf_analyzer", "PDF Analyzer", "fa-file-pdf"), ("learnmate.notes", "Notes", "fa-note-sticky"),
            ("learnmate.quiz", "Quizzes", "fa-circle-question"), ("learnmate.chat", "Study Chat", "fa-comments")]),
        ("space", "My Space", "fa-heart", "studentlife.profile", [
            ("studentlife.expenses", "Expenses", "fa-wallet"), ("auth.settings", "Settings", "fa-gear")]),
    ]

    @app.context_processor
    def inject():
        current = request.endpoint or ""
        sections = [
            {"id": sid, "label": label, "icon": icon, "url": url_for(landing), "children": children,
             "active": current == landing or current in {c[0] for c in children}, "landing_active": current == landing}
            for sid, label, icon, landing, children in NAV
        ]
        return {"csrf_token": csrf_token, "ai_ready": ai_service.ai_status()["configured"], "nav_sections": sections}

    @app.after_request
    def headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        return response

    app.register_blueprint(auth.bp)
    app.register_blueprint(studentlife.bp)
    app.register_blueprint(learnmate.bp)

    def wants_json():
        return request.path.startswith("/api/")

    @app.errorhandler(ValidationError)
    def handle_validation(exc):
        if wants_json():
            return jsonify(ok=False, error=str(exc)), 400
        flash(str(exc), "danger")
        return redirect(request.referrer or url_for("studentlife.dashboard"))

    @app.errorhandler(AIError)
    def handle_ai(exc):
        if wants_json():
            return jsonify(ok=False, error=str(exc)), 502
        flash(str(exc), "danger")
        return redirect(request.referrer or url_for("studentlife.dashboard"))

    @app.errorhandler(HTTPException)
    def handle_http(exc):
        if exc.code == 413:
            exc.description = f"That file is too large. The limit is {app.config['MAX_UPLOAD_MB']} MB."
        if wants_json():
            return jsonify(ok=False, error=exc.description), exc.code
        if exc.code in (400, 413) and request.method == "POST" and request.referrer:
            flash(exc.description, "danger")
            return redirect(request.referrer)
        return render_template("error.html", code=exc.code, message=exc.description), exc.code

    @app.errorhandler(Exception)
    def handle_unexpected(exc):
        app.logger.exception("Unhandled error")
        if wants_json():
            return jsonify(ok=False, error="Something went wrong on the server. Please try again."), 500
        return render_template("error.html", code=500, message="Something went wrong. Please try again."), 500

    return app


if __name__ == "__main__":
    app = create_app()
    logging.getLogger("werkzeug").setLevel(logging.INFO)
    cfg = Config
    print(f"\n  StudentLife AI is running at http://{cfg.HOST}:{cfg.PORT}\n")
    app.run(host=cfg.HOST, port=cfg.PORT, debug=cfg.DEBUG)
