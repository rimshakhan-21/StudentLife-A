import json
from datetime import date, datetime, timedelta

from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for

from database.db import execute, query
from services import assistant_service, gamification_service, planner_service, student_service
from services.ai_service import AIError
from services.student_service import CATEGORIES, PRIORITIES, REMINDER_CATEGORIES
from utils import (
    ValidationError, choice, clean_text, login_required, now_str, owned_or_404, parse_date,
    parse_datetime, parse_float, parse_int, parse_time, safe_next, today,
)

bp = Blueprint("studentlife", __name__)


def back(default_endpoint):
    return redirect(safe_next(request.form.get("next"), url_for(default_endpoint)))


def ai_json(builder):
    try:
        return jsonify(ok=True, data=builder())
    except AIError as exc:
        return jsonify(ok=False, error=str(exc)), 502


@bp.route("/")
def home():
    return redirect(url_for("studentlife.dashboard"))


@bp.route("/dashboard")
@login_required
def dashboard():
    uid = g.user["id"]
    data = student_service.dashboard_data(uid)
    hour = datetime.now().hour
    data["greeting"] = "Good Morning" if hour < 12 else "Good Afternoon" if hour < 17 else "Good Evening"
    streak = gamification_service.streaks(uid)
    goals = gamification_service.daily_goals(uid)
    counts = data["counts"]
    total_tasks = counts["pending"] + counts["completed"]
    all_badges = gamification_service.badges(uid, streak["best"])
    data.update(
        streak=streak,
        goals=goals,
        weekly_days=gamification_service.weekly_progress(uid),
        weekly=student_service.weekly_study(uid),
        message=gamification_service.motivation(streak, goals, counts["overdue"]),
        completion={"done": counts["completed"], "total": total_tasks, "percent": round(100 * counts["completed"] / total_tasks) if total_tasks else 0},
        deadlines=[t for t in data["tasks"]][:3],
        earned=[b for b in all_badges if b["earned"]][:4],
        next_badge=next((b for b in sorted(all_badges, key=lambda b: -b["percent"]) if not b["earned"]), None),
        badge_totals=(sum(1 for b in all_badges if b["earned"]), len(all_badges)),
    )
    data["today_label"] = date.today().strftime("%A, %d %B")
    return render_template("dashboard.html", **data)


@bp.route("/my-day")
@login_required
def my_day():
    uid = g.user["id"]
    return render_template("my_day.html", today=student_service.today_overview(uid), upcoming=student_service.upcoming_activities(uid), goals=gamification_service.daily_goals(uid), today_date=date.today().isoformat(), today_label=date.today().strftime("%A, %d %B"))


@bp.route("/academics")
@login_required
def academics():
    uid = g.user["id"]
    target = g.user["attendance_target"]
    subjects = student_service.subjects_with_stats(uid, target)
    return render_template(
        "academics.html", subjects=subjects, overall=student_service.overall_attendance(subjects, target), target=target,
        exams=student_service.exam_readiness(uid), weekly=student_service.weekly_study(uid),
        learning=student_service.learning_stats(uid), streak=gamification_service.streaks(uid),
    )


@bp.route("/profile")
@login_required
def profile():
    uid = g.user["id"]
    streak = gamification_service.streaks(uid)
    all_badges = gamification_service.badges(uid, streak["best"])
    member = query("SELECT created_at FROM users WHERE id = ?", (uid,), one=True)["created_at"][:10]
    return render_template("profile.html", streak=streak, badges=all_badges, weekly_days=gamification_service.weekly_progress(uid), earned_count=sum(1 for b in all_badges if b["earned"]), member_since=member)


@bp.route("/api/ai/recommendations")
@login_required
def api_recommendations():
    refresh = request.args.get("refresh") == "1"
    return ai_json(lambda: assistant_service.daily_recommendations(g.user["id"], refresh))


@bp.route("/tasks")
@login_required
def tasks():
    f = {k: request.args.get(k, "").strip() for k in ("subject", "priority", "status", "q")}
    items = student_service.list_tasks(g.user["id"], f["subject"], f["priority"], f["status"], f["q"])
    subjects = [r["name"] for r in query("SELECT name FROM subjects WHERE user_id = ? ORDER BY name", (g.user["id"],))]
    extra = [r["subject"] for r in query("SELECT DISTINCT subject FROM assignments WHERE user_id = ? AND subject != ''", (g.user["id"],))]
    all_subjects = sorted(set(subjects + extra), key=str.lower)
    upcoming = [t for t in student_service.pending_tasks(g.user["id"]) if t["days_left"] >= 0][:5]
    return render_template("tasks.html", tasks=items, filters=f, subjects=all_subjects, counts=student_service.task_counts(g.user["id"]), upcoming=upcoming, priorities=PRIORITIES)


def _task_fields():
    return (
        clean_text(request.form.get("title"), "Title", 150),
        clean_text(request.form.get("subject"), "Subject", 80, False),
        clean_text(request.form.get("description"), "Description", 1000, False),
        parse_date(request.form.get("deadline"), "Deadline"),
        choice(request.form.get("priority"), PRIORITIES, "Priority"),
    )


@bp.route("/tasks/add", methods=["POST"])
@login_required
def task_add():
    title, subject, description, deadline, priority = _task_fields()
    execute(
        "INSERT INTO assignments (user_id, title, subject, description, deadline, priority) VALUES (?, ?, ?, ?, ?, ?)",
        (g.user["id"], title, subject, description, deadline, priority),
    )
    flash("Task added.", "success")
    return back("studentlife.tasks")


@bp.route("/tasks/<int:task_id>/edit", methods=["POST"])
@login_required
def task_edit(task_id):
    owned_or_404("assignments", task_id, g.user["id"])
    title, subject, description, deadline, priority = _task_fields()
    execute(
        "UPDATE assignments SET title=?, subject=?, description=?, deadline=?, priority=? WHERE id=? AND user_id=?",
        (title, subject, description, deadline, priority, task_id, g.user["id"]),
    )
    flash("Task updated.", "success")
    return back("studentlife.tasks")


@bp.route("/tasks/<int:task_id>/toggle", methods=["POST"])
@login_required
def task_toggle(task_id):
    task = owned_or_404("assignments", task_id, g.user["id"])
    done = task["status"] != "completed"
    before = gamification_service.earned_ids(g.user["id"])
    execute(
        "UPDATE assignments SET status=?, completed_at=? WHERE id=? AND user_id=?",
        ("completed" if done else "pending", now_str() if done else None, task_id, g.user["id"]),
    )
    if done:
        flash(gamification_service.cheer(g.user["id"], before, "Task completed! Nice work."), "success")
    else:
        flash("Task moved back to pending.", "success")
    return back("studentlife.tasks")


@bp.route("/tasks/<int:task_id>/delete", methods=["POST"])
@login_required
def task_delete(task_id):
    owned_or_404("assignments", task_id, g.user["id"])
    execute("DELETE FROM assignments WHERE id = ? AND user_id = ?", (task_id, g.user["id"]))
    flash("Task deleted.", "info")
    return back("studentlife.tasks")


@bp.route("/api/ai/tasks-advice", methods=["POST"])
@login_required
def api_tasks_advice():
    return ai_json(lambda: assistant_service.task_advice(g.user["id"]))


@bp.route("/attendance")
@login_required
def attendance():
    target = g.user["attendance_target"]
    subjects = student_service.subjects_with_stats(g.user["id"], target)
    records = query(
        """SELECT r.*, s.name AS subject FROM attendance_records r JOIN subjects s ON s.id = r.subject_id
           WHERE r.user_id = ? ORDER BY r.record_date DESC, r.id DESC LIMIT 20""",
        (g.user["id"],),
    )
    cal = query(
        """SELECT r.record_date, r.status, r."count" AS n, s.name AS subject FROM attendance_records r JOIN subjects s ON s.id = r.subject_id
           WHERE r.user_id = ? AND r.record_date >= date('now', '-100 day') ORDER BY r.record_date""",
        (g.user["id"],),
    )
    return render_template("attendance.html", subjects=subjects, overall=student_service.overall_attendance(subjects, target), records=records, target=target,
                           calendar=[dict(r) for r in cal])


@bp.route("/attendance/subjects/add", methods=["POST"])
@login_required
def subject_add():
    name = clean_text(request.form.get("name"), "Subject name", 80)
    difficulty = choice(request.form.get("difficulty") or "medium", ["easy", "medium", "hard"], "Difficulty")
    if query("SELECT id FROM subjects WHERE user_id = ? AND lower(name) = lower(?)", (g.user["id"], name), one=True):
        raise ValidationError("You already have a subject with that name.")
    execute("INSERT INTO subjects (user_id, name, difficulty) VALUES (?, ?, ?)", (g.user["id"], name, difficulty))
    flash(f"Subject '{name}' added.", "success")
    return back("studentlife.attendance")


@bp.route("/attendance/subjects/<int:subject_id>/edit", methods=["POST"])
@login_required
def subject_edit(subject_id):
    old = owned_or_404("subjects", subject_id, g.user["id"])
    name = clean_text(request.form.get("name"), "Subject name", 80)
    difficulty = choice(request.form.get("difficulty"), ["easy", "medium", "hard"], "Difficulty")
    clash = query("SELECT id FROM subjects WHERE user_id = ? AND lower(name) = lower(?) AND id != ?", (g.user["id"], name, subject_id), one=True)
    if clash:
        raise ValidationError("You already have a subject with that name.")
    execute("UPDATE subjects SET name = ?, difficulty = ? WHERE id = ? AND user_id = ?", (name, difficulty, subject_id, g.user["id"]))
    if old["name"] != name:
        execute("UPDATE assignments SET subject = ? WHERE user_id = ? AND subject = ?", (name, g.user["id"], old["name"]))
    flash("Subject updated.", "success")
    return back("studentlife.attendance")


@bp.route("/attendance/subjects/<int:subject_id>/delete", methods=["POST"])
@login_required
def subject_delete(subject_id):
    owned_or_404("subjects", subject_id, g.user["id"])
    execute("DELETE FROM subjects WHERE id = ? AND user_id = ?", (subject_id, g.user["id"]))
    flash("Subject and its attendance records deleted.", "info")
    return back("studentlife.attendance")


@bp.route("/attendance/mark", methods=["POST"])
@login_required
def attendance_mark():
    subject = owned_or_404("subjects", parse_int(request.form.get("subject_id"), "Subject"), g.user["id"])
    status = choice(request.form.get("status"), ["attended", "missed"], "Status")
    count = parse_int(request.form.get("count") or 1, "Number of classes", 1, 200)
    record_date = parse_date(request.form.get("record_date") or today(), "Date")
    execute(
        "INSERT INTO attendance_records (user_id, subject_id, record_date, status, count) VALUES (?, ?, ?, ?, ?)",
        (g.user["id"], subject["id"], record_date, status, count),
    )
    flash(f"Recorded {count} {status} class(es) for {subject['name']}.", "success")
    return back("studentlife.attendance")


@bp.route("/attendance/records/<int:record_id>/delete", methods=["POST"])
@login_required
def attendance_record_delete(record_id):
    owned_or_404("attendance_records", record_id, g.user["id"])
    execute("DELETE FROM attendance_records WHERE id = ? AND user_id = ?", (record_id, g.user["id"]))
    flash("Attendance record removed.", "info")
    return back("studentlife.attendance")


@bp.route("/attendance/target", methods=["POST"])
@login_required
def attendance_target():
    target = parse_int(request.form.get("target"), "Attendance target", 1, 100)
    execute("UPDATE profiles SET attendance_target = ? WHERE user_id = ?", (target, g.user["id"]))
    flash(f"Attendance target set to {target}%.", "success")
    return back("studentlife.attendance")


@bp.route("/planner")
@login_required
def planner():
    uid = g.user["id"]
    now = date.today()
    view = request.args.get("range", "week")
    if view not in ("today", "week", "all"):
        view = "week"
    end = {"today": now, "week": now + timedelta(days=6), "all": date(2100, 1, 1)}[view].isoformat()
    sessions = [dict(s) for s in student_service.study_sessions_between(uid, now.isoformat(), end)]
    grouped = {}
    for s in sessions:
        grouped.setdefault(s["session_date"], []).append(s)
    missed = query(
        "SELECT * FROM study_sessions WHERE user_id = ? AND session_date < ? AND completed = 0 AND kind != 'break' ORDER BY session_date, start_time",
        (uid, now.isoformat()),
    )
    subjects = [dict(s) for s in query("SELECT * FROM subjects WHERE user_id = ? ORDER BY name COLLATE NOCASE", (uid,))]
    plans = query("SELECT * FROM study_plans WHERE user_id = ? ORDER BY id DESC LIMIT 5", (uid,))
    plans = [{**dict(p), "goals": json.loads(p["goals"] or "[]")} for p in plans]
    return render_template(
        "planner.html", grouped=grouped, missed=missed, subjects=subjects, plans=plans, view=view,
        exams=student_service.upcoming_exams(uid), hours=student_service.study_hours(uid), today=now.isoformat(),
    )


@bp.route("/planner/exams/add", methods=["POST"])
@login_required
def exam_add():
    subject = clean_text(request.form.get("subject"), "Exam subject", 80)
    exam_date = parse_date(request.form.get("exam_date"), "Exam date")
    if exam_date < today():
        raise ValidationError("Exam date cannot be in the past.")
    execute("INSERT INTO exams (user_id, subject, exam_date) VALUES (?, ?, ?)", (g.user["id"], subject, exam_date))
    flash("Exam added.", "success")
    return back("studentlife.planner")


@bp.route("/planner/exams/<int:exam_id>/delete", methods=["POST"])
@login_required
def exam_delete(exam_id):
    owned_or_404("exams", exam_id, g.user["id"])
    execute("DELETE FROM exams WHERE id = ? AND user_id = ?", (exam_id, g.user["id"]))
    flash("Exam removed.", "info")
    return back("studentlife.planner")


@bp.route("/api/planner/generate", methods=["POST"])
@login_required
def api_planner_generate():
    body = request.get_json(silent=True) or {}
    try:
        hours = parse_float(body.get("hours"), "Study hours per day", 0.5, 12)
        days = parse_int(body.get("days"), "Number of days", 1, 14)
        start = parse_date(body.get("start_date") or today(), "Start date")
        note = clean_text(body.get("note"), "Notes", 300, False)
        chosen = body.get("subjects")
        if not isinstance(chosen, list) or not chosen:
            raise ValidationError("Select at least one subject.")
        subjects = []
        for item in chosen:
            subject = owned_or_404("subjects", parse_int(item.get("id"), "Subject"), g.user["id"])
            topics = [t.strip()[:60] for t in str(item.get("topics", "")).split(",") if t.strip()][:8]
            subjects.append({"name": subject["name"], "difficulty": subject["difficulty"], "topics": topics})
    except ValidationError as exc:
        return jsonify(ok=False, error=str(exc)), 400
    except (AttributeError, TypeError):
        return jsonify(ok=False, error="Invalid subject selection."), 400

    def build():
        _, count = planner_service.generate_plan(g.user["id"], subjects, hours, start, days, note)
        student_service.log_activity(g.user["id"], "plan_created", f"Created a {days}-day study plan")
        return {"sessions": count}

    return ai_json(build)


@bp.route("/api/planner/reorganize", methods=["POST"])
@login_required
def api_planner_reorganize():
    body = request.get_json(silent=True) or {}
    try:
        hours = parse_float(body.get("hours") or 3, "Study hours per day", 0.5, 12)
    except ValidationError as exc:
        return jsonify(ok=False, error=str(exc)), 400
    missed = query("SELECT COUNT(*) AS n FROM study_sessions WHERE user_id = ? AND session_date < ? AND completed = 0 AND kind != 'break'", (g.user["id"], today()), one=True)["n"]
    if not missed:
        return jsonify(ok=False, error="You have no missed sessions to reorganize."), 400
    return ai_json(lambda: {"moved": planner_service.reorganize_missed(g.user["id"], hours)})


def _session_fields():
    return (
        parse_date(request.form.get("session_date"), "Date"),
        parse_time(request.form.get("start_time"), "Start time"),
        parse_int(request.form.get("duration_min"), "Duration (minutes)", 5, 240),
        clean_text(request.form.get("subject"), "Subject", 80),
        clean_text(request.form.get("topic"), "Topic", 120, False),
        choice(request.form.get("kind") or "study", ["study", "revision", "break"], "Type"),
    )


@bp.route("/planner/sessions/add", methods=["POST"])
@login_required
def session_add():
    execute(
        "INSERT INTO study_sessions (user_id, session_date, start_time, duration_min, subject, topic, kind) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (g.user["id"], *_session_fields()),
    )
    flash("Study session added.", "success")
    return back("studentlife.planner")


@bp.route("/planner/sessions/<int:session_id>/edit", methods=["POST"])
@login_required
def session_edit(session_id):
    owned_or_404("study_sessions", session_id, g.user["id"])
    execute(
        "UPDATE study_sessions SET session_date=?, start_time=?, duration_min=?, subject=?, topic=?, kind=? WHERE id=? AND user_id=?",
        (*_session_fields(), session_id, g.user["id"]),
    )
    flash("Session updated.", "success")
    return back("studentlife.planner")


@bp.route("/planner/sessions/<int:session_id>/toggle", methods=["POST"])
@login_required
def session_toggle(session_id):
    session_row = owned_or_404("study_sessions", session_id, g.user["id"])
    done = not session_row["completed"]
    before = gamification_service.earned_ids(g.user["id"])
    execute("UPDATE study_sessions SET completed = ?, completed_at = ? WHERE id = ? AND user_id = ?", (int(done), now_str() if done else None, session_id, g.user["id"]))
    if done and session_row["kind"] != "break":
        student_service.log_activity(g.user["id"], "session_done", f"Completed {session_row['subject']} ({session_row['duration_min']} min)")
    if done:
        flash(gamification_service.cheer(g.user["id"], before, "Session completed. Well done!"), "success")
    else:
        flash("Session marked as not done.", "success")
    return back("studentlife.planner")


@bp.route("/planner/sessions/<int:session_id>/delete", methods=["POST"])
@login_required
def session_delete(session_id):
    owned_or_404("study_sessions", session_id, g.user["id"])
    execute("DELETE FROM study_sessions WHERE id = ? AND user_id = ?", (session_id, g.user["id"]))
    flash("Session deleted.", "info")
    return back("studentlife.planner")


@bp.route("/planner/plans/<int:plan_id>/delete", methods=["POST"])
@login_required
def plan_delete(plan_id):
    owned_or_404("study_plans", plan_id, g.user["id"])
    execute("DELETE FROM study_plans WHERE id = ? AND user_id = ?", (plan_id, g.user["id"]))
    flash("Plan and its sessions deleted.", "info")
    return back("studentlife.planner")


@bp.route("/expenses")
@login_required
def expenses():
    month = request.args.get("month") or date.today().strftime("%Y-%m")
    try:
        summary = student_service.expense_summary(g.user["id"], month)
    except ValueError:
        flash("Invalid month selected.", "danger")
        return redirect(url_for("studentlife.expenses"))
    category = request.args.get("category", "")
    items = student_service.list_expenses(g.user["id"], month, category)
    return render_template("expenses.html", summary=summary, items=items, categories=CATEGORIES, category=category, month=month, today=today())


def _expense_fields():
    return (
        parse_float(request.form.get("amount"), "Amount", 0.01, 10000000),
        choice((request.form.get("category") or "").lower(), [c.lower() for c in CATEGORIES], "Category").title(),
        clean_text(request.form.get("description"), "Description", 150, False),
        parse_date(request.form.get("expense_date") or today(), "Date"),
    )


@bp.route("/expenses/add", methods=["POST"])
@login_required
def expense_add():
    execute("INSERT INTO expenses (user_id, amount, category, description, expense_date) VALUES (?, ?, ?, ?, ?)", (g.user["id"], *_expense_fields()))
    flash("Expense added.", "success")
    return back("studentlife.expenses")


@bp.route("/expenses/<int:expense_id>/edit", methods=["POST"])
@login_required
def expense_edit(expense_id):
    owned_or_404("expenses", expense_id, g.user["id"])
    execute("UPDATE expenses SET amount=?, category=?, description=?, expense_date=? WHERE id=? AND user_id=?", (*_expense_fields(), expense_id, g.user["id"]))
    flash("Expense updated.", "success")
    return back("studentlife.expenses")


@bp.route("/expenses/<int:expense_id>/delete", methods=["POST"])
@login_required
def expense_delete(expense_id):
    owned_or_404("expenses", expense_id, g.user["id"])
    execute("DELETE FROM expenses WHERE id = ? AND user_id = ?", (expense_id, g.user["id"]))
    flash("Expense deleted.", "info")
    return back("studentlife.expenses")


@bp.route("/expenses/budget", methods=["POST"])
@login_required
def expense_budget():
    budget = parse_float(request.form.get("budget"), "Monthly budget", 0, 10000000)
    execute("UPDATE profiles SET monthly_budget = ? WHERE user_id = ?", (budget, g.user["id"]))
    flash("Monthly budget updated.", "success")
    return back("studentlife.expenses")


@bp.route("/api/ai/expenses-advice", methods=["POST"])
@login_required
def api_expense_advice():
    month = (request.get_json(silent=True) or {}).get("month") or date.today().strftime("%Y-%m")
    try:
        datetime.strptime(month, "%Y-%m")
    except ValueError:
        return jsonify(ok=False, error="Invalid month."), 400
    return ai_json(lambda: assistant_service.expense_advice(g.user["id"], month))


@bp.route("/reminders")
@login_required
def reminders():
    show = request.args.get("show", "upcoming")
    if show not in ("upcoming", "completed", "all"):
        show = "upcoming"
    return render_template("reminders.html", reminders=student_service.list_reminders(g.user["id"], show), show=show, categories=REMINDER_CATEGORIES)


def _reminder_fields():
    return (
        clean_text(request.form.get("title"), "Title", 150),
        choice(request.form.get("category") or "other", REMINDER_CATEGORIES, "Category"),
        parse_datetime(request.form.get("remind_at"), "Reminder time"),
        clean_text(request.form.get("notes"), "Notes", 500, False),
    )


@bp.route("/reminders/add", methods=["POST"])
@login_required
def reminder_add():
    execute("INSERT INTO reminders (user_id, title, category, remind_at, notes) VALUES (?, ?, ?, ?, ?)", (g.user["id"], *_reminder_fields()))
    flash("Reminder created.", "success")
    return back("studentlife.reminders")


@bp.route("/reminders/<int:reminder_id>/edit", methods=["POST"])
@login_required
def reminder_edit(reminder_id):
    owned_or_404("reminders", reminder_id, g.user["id"])
    execute("UPDATE reminders SET title=?, category=?, remind_at=?, notes=? WHERE id=? AND user_id=?", (*_reminder_fields(), reminder_id, g.user["id"]))
    flash("Reminder updated.", "success")
    return back("studentlife.reminders")


@bp.route("/reminders/<int:reminder_id>/toggle", methods=["POST"])
@login_required
def reminder_toggle(reminder_id):
    row = owned_or_404("reminders", reminder_id, g.user["id"])
    execute("UPDATE reminders SET completed = ? WHERE id = ? AND user_id = ?", (0 if row["completed"] else 1, reminder_id, g.user["id"]))
    flash("Reminder updated.", "success")
    return back("studentlife.reminders")


@bp.route("/reminders/<int:reminder_id>/delete", methods=["POST"])
@login_required
def reminder_delete(reminder_id):
    owned_or_404("reminders", reminder_id, g.user["id"])
    execute("DELETE FROM reminders WHERE id = ? AND user_id = ?", (reminder_id, g.user["id"]))
    flash("Reminder deleted.", "info")
    return back("studentlife.reminders")


@bp.route("/api/reminders/due")
@login_required
def api_due_reminders():
    due = student_service.due_reminders(g.user["id"])
    return jsonify(count=len(due), reminders=[{"id": r["id"], "title": r["title"], "remind_at": r["remind_at"], "category": r["category"]} for r in due[:10]])
