import json
import math
from collections import defaultdict
from datetime import date, datetime, timedelta

from database.db import execute, query

CATEGORIES = ["Food", "Transport", "Books", "Shopping", "Entertainment", "Others"]
PRIORITIES = ["high", "medium", "low"]
REMINDER_CATEGORIES = ["assignment", "exam", "study", "event", "other"]
WEAK_THRESHOLD = 60


def get_profile(user_id):
    return query("SELECT * FROM profiles WHERE user_id = ?", (user_id,), one=True)


def log_activity(user_id, kind, detail):
    execute("INSERT INTO activity_log (user_id, kind, detail) VALUES (?, ?, ?)", (user_id, kind, detail[:200]))


def _today():
    return date.today()


def attendance_stats(attended, total, target):
    pct = round(attended * 100 / total, 1) if total else 0.0
    stats = {
        "attended": attended,
        "total": total,
        "missed": total - attended,
        "percentage": pct,
        "status": "none",
        "needed": 0,
        "possible": True,
        "can_miss": None,
    }
    if total == 0:
        return stats
    if attended * 100 >= target * total:
        stats["status"] = "safe"
        stats["can_miss"] = (100 * attended) // target - total
    else:
        stats["status"] = "low"
        if target >= 100:
            stats["possible"] = False
        else:
            stats["needed"] = math.ceil((target * total - 100 * attended) / (100 - target))
    return stats


def subjects_with_stats(user_id, target):
    rows = query(
        """SELECT s.id, s.name, s.difficulty,
                  COALESCE(SUM(CASE WHEN r.status='attended' THEN r.count END), 0) AS attended,
                  COALESCE(SUM(r.count), 0) AS total
           FROM subjects s LEFT JOIN attendance_records r ON r.subject_id = s.id
           WHERE s.user_id = ? GROUP BY s.id ORDER BY s.name COLLATE NOCASE""",
        (user_id,),
    )
    result = []
    for row in rows:
        item = dict(row)
        item.update(attendance_stats(row["attended"], row["total"], target))
        result.append(item)
    return result


def overall_attendance(subjects, target):
    attended = sum(s["attended"] for s in subjects)
    total = sum(s["total"] for s in subjects)
    return attendance_stats(attended, total, target)


def _decorate_task(row):
    task = dict(row)
    deadline = datetime.strptime(task["deadline"], "%Y-%m-%d").date()
    task["days_left"] = (deadline - _today()).days
    task["overdue"] = task["status"] == "pending" and task["days_left"] < 0
    return task


def list_tasks(user_id, subject="", priority="", status="", search=""):
    sql = "SELECT * FROM assignments WHERE user_id = ?"
    args = [user_id]
    if subject:
        sql += " AND subject = ?"
        args.append(subject)
    if priority in PRIORITIES:
        sql += " AND priority = ?"
        args.append(priority)
    if status == "completed":
        sql += " AND status = 'completed'"
    elif status == "pending":
        sql += " AND status = 'pending'"
    elif status == "overdue":
        sql += " AND status = 'pending' AND deadline < ?"
        args.append(_today().isoformat())
    if search:
        sql += " AND (title LIKE ? OR description LIKE ?)"
        args += [f"%{search}%", f"%{search}%"]
    sql += (
        " ORDER BY status = 'completed', deadline ASC,"
        " CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END"
    )
    return [_decorate_task(r) for r in query(sql, args)]


def task_counts(user_id):
    today = _today().isoformat()
    row = query(
        """SELECT
             SUM(status='pending') AS pending,
             SUM(status='completed') AS completed,
             SUM(status='pending' AND deadline < ?) AS overdue,
             SUM(status='pending' AND deadline >= ? AND deadline <= ?) AS due_soon
           FROM assignments WHERE user_id = ?""",
        (today, today, (_today() + timedelta(days=3)).isoformat(), user_id),
        one=True,
    )
    return {k: row[k] or 0 for k in ("pending", "completed", "overdue", "due_soon")}


def pending_tasks(user_id):
    return list_tasks(user_id, status="pending")


def month_bounds(month=None):
    month = month or _today().strftime("%Y-%m")
    datetime.strptime(month, "%Y-%m")
    return month


def expense_summary(user_id, month=None):
    month = month_bounds(month)
    profile = get_profile(user_id)
    budget = float(profile["monthly_budget"])
    rows = query(
        "SELECT category, SUM(amount) AS total FROM expenses WHERE user_id = ? AND substr(expense_date,1,7) = ? GROUP BY category ORDER BY total DESC",
        (user_id, month),
    )
    by_category = {r["category"]: round(r["total"], 2) for r in rows}
    total = round(sum(by_category.values()), 2)
    daily = query(
        "SELECT expense_date, SUM(amount) AS total FROM expenses WHERE user_id = ? AND substr(expense_date,1,7) = ? GROUP BY expense_date ORDER BY expense_date",
        (user_id, month),
    )
    return {
        "month": month,
        "budget": budget,
        "total": total,
        "remaining": round(budget - total, 2),
        "percent_used": round(total * 100 / budget, 1) if budget else 0,
        "by_category": by_category,
        "daily": [{"date": d["expense_date"], "total": round(d["total"], 2)} for d in daily],
        "level": "over" if total > budget else "warning" if budget and total >= 0.8 * budget else "ok",
    }


def list_expenses(user_id, month, category=""):
    sql = "SELECT * FROM expenses WHERE user_id = ? AND substr(expense_date,1,7) = ?"
    args = [user_id, month]
    if category in CATEGORIES:
        sql += " AND category = ?"
        args.append(category)
    return query(sql + " ORDER BY expense_date DESC, id DESC", args)


def list_reminders(user_id, show="upcoming"):
    sql = "SELECT * FROM reminders WHERE user_id = ?"
    if show == "completed":
        sql += " AND completed = 1 ORDER BY remind_at DESC"
    elif show == "all":
        sql += " ORDER BY completed, remind_at"
    else:
        sql += " AND completed = 0 ORDER BY remind_at"
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    items = []
    for row in query(sql, (user_id,)):
        item = dict(row)
        item["due"] = not row["completed"] and row["remind_at"] <= now
        items.append(item)
    return items


def due_reminders(user_id):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    return query(
        "SELECT * FROM reminders WHERE user_id = ? AND completed = 0 AND remind_at <= ? ORDER BY remind_at",
        (user_id, now),
    )


def study_sessions_between(user_id, start, end):
    return query(
        "SELECT * FROM study_sessions WHERE user_id = ? AND session_date BETWEEN ? AND ? ORDER BY session_date, start_time",
        (user_id, start, end),
    )


def study_hours(user_id):
    week_start = (_today() - timedelta(days=_today().weekday())).isoformat()
    row = query(
        """SELECT COALESCE(SUM(CASE WHEN completed=1 THEN duration_min END),0) AS done,
                  COALESCE(SUM(duration_min),0) AS planned
           FROM study_sessions WHERE user_id = ? AND kind != 'break' AND session_date >= ? AND session_date <= ?""",
        (user_id, week_start, (datetime.strptime(week_start, "%Y-%m-%d") + timedelta(days=6)).strftime("%Y-%m-%d")),
        one=True,
    )
    return {"done_hours": round(row["done"] / 60, 1), "planned_hours": round(row["planned"] / 60, 1)}


def upcoming_exams(user_id):
    today = _today().isoformat()
    rows = query("SELECT * FROM exams WHERE user_id = ? AND exam_date >= ? ORDER BY exam_date", (user_id, today))
    exams = []
    for row in rows:
        item = dict(row)
        item["days_left"] = (datetime.strptime(row["exam_date"], "%Y-%m-%d").date() - _today()).days
        exams.append(item)
    return exams


def learning_stats(user_id):
    attempts = query(
        """SELECT a.*, q.title FROM quiz_attempts a JOIN quizzes q ON q.id = a.quiz_id
           WHERE a.user_id = ? ORDER BY a.taken_at, a.id""",
        (user_id,),
    )
    topics = defaultdict(lambda: {"correct": 0, "total": 0})
    history = []
    for a in attempts:
        history.append(
            {
                "id": a["id"],
                "title": a["title"],
                "score": a["score"],
                "total": a["total"],
                "percent": round(a["score"] * 100 / a["total"]) if a["total"] else 0,
                "taken_at": a["taken_at"],
            }
        )
        for topic, res in json.loads(a["topic_results"] or "{}").items():
            topics[topic]["correct"] += res.get("correct", 0)
            topics[topic]["total"] += res.get("total", 0)
    topic_stats = []
    for topic, res in topics.items():
        accuracy = round(res["correct"] * 100 / res["total"]) if res["total"] else 0
        topic_stats.append({"topic": topic, "accuracy": accuracy, **res})
    topic_stats.sort(key=lambda t: t["accuracy"])
    weak = [t for t in topic_stats if t["accuracy"] < WEAK_THRESHOLD]
    sessions = query(
        "SELECT COUNT(*) AS n, COALESCE(SUM(duration_min),0) AS minutes FROM study_sessions WHERE user_id = ? AND completed = 1 AND kind != 'break'",
        (user_id,),
        one=True,
    )
    counts = {
        r["kind"]: r["n"]
        for r in query("SELECT kind, COUNT(*) AS n FROM activity_log WHERE user_id = ? GROUP BY kind", (user_id,))
    }
    days = [(_today() - timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
    per_day = {r["d"]: r["n"] for r in query(
        "SELECT substr(created_at,1,10) AS d, COUNT(*) AS n FROM activity_log WHERE user_id = ? AND substr(created_at,1,10) >= ? GROUP BY d",
        (user_id, days[0]),
    )}
    recent = query("SELECT kind, detail, created_at FROM activity_log WHERE user_id = ? ORDER BY id DESC LIMIT 8", (user_id,))
    average = round(sum(h["percent"] for h in history) / len(history)) if history else None
    return {
        "history": history,
        "average": average,
        "quizzes_taken": len(history),
        "topic_stats": topic_stats,
        "weak_topics": weak,
        "sessions_done": sessions["n"],
        "minutes_done": sessions["minutes"],
        "counts": counts,
        "weekly_labels": days,
        "weekly_values": [per_day.get(d, 0) for d in days],
        "recent": [dict(r) for r in recent],
    }


def dashboard_data(user_id):
    profile = get_profile(user_id)
    target = profile["attendance_target"]
    subjects = subjects_with_stats(user_id, target)
    today = _today().isoformat()
    learning = learning_stats(user_id)
    return {
        "profile": profile,
        "counts": task_counts(user_id),
        "tasks": pending_tasks(user_id)[:5],
        "subjects": subjects,
        "attendance": overall_attendance(subjects, target),
        "today_sessions": study_sessions_between(user_id, today, today),
        "expenses": expense_summary(user_id),
        "reminders": list_reminders(user_id)[:5],
        "exams": upcoming_exams(user_id),
        "study_hours": study_hours(user_id),
        "learning": learning,
    }


def build_context(user_id):
    profile = get_profile(user_id)
    target = profile["attendance_target"]
    now = datetime.now()
    lines = [f"Today is {now.strftime('%A, %d %B %Y')}, local time {now.strftime('%H:%M')}."]
    lines.append(f"Attendance target: {target}%. Monthly budget: {profile['monthly_budget']:.0f}.")

    tasks = pending_tasks(user_id)
    lines.append(f"\nPENDING ASSIGNMENTS ({len(tasks)}):")
    for t in tasks[:15]:
        when = f"OVERDUE by {-t['days_left']} day(s)" if t["overdue"] else f"due in {t['days_left']} day(s)"
        lines.append(f"- {t['title']} [{t['subject'] or 'no subject'}] deadline {t['deadline']} ({when}), priority {t['priority']}")
    if not tasks:
        lines.append("- none")

    subjects = subjects_with_stats(user_id, target)
    lines.append("\nATTENDANCE:")
    for s in subjects:
        if s["total"] == 0:
            lines.append(f"- {s['name']}: no classes recorded")
        elif s["status"] == "low":
            need = f"needs {s['needed']} consecutive classes to reach {target}%" if s["possible"] else "target cannot be reached"
            lines.append(f"- {s['name']}: {s['percentage']}% ({s['attended']}/{s['total']}) BELOW target, {need}")
        else:
            lines.append(f"- {s['name']}: {s['percentage']}% ({s['attended']}/{s['total']}), can still miss {s['can_miss']} class(es)")
    if not subjects:
        lines.append("- no subjects added")

    exp = expense_summary(user_id)
    lines.append(f"\nEXPENSES THIS MONTH ({exp['month']}): spent {exp['total']:.2f} of {exp['budget']:.2f}, remaining {exp['remaining']:.2f} ({exp['percent_used']}% used).")
    for cat, amount in exp["by_category"].items():
        lines.append(f"- {cat}: {amount:.2f}")

    today = _today().isoformat()
    sessions = study_sessions_between(user_id, today, (_today() + timedelta(days=6)).isoformat())
    lines.append("\nSTUDY SESSIONS (next 7 days):")
    for s in sessions[:20]:
        if s["kind"] != "break":
            lines.append(f"- {s['session_date']} {s['start_time']} {s['subject']} / {s['topic']} ({s['duration_min']} min, {'done' if s['completed'] else 'planned'})")
    if not sessions:
        lines.append("- none planned")

    exams = upcoming_exams(user_id)
    lines.append("\nUPCOMING EXAMS:")
    lines += [f"- {e['subject']} on {e['exam_date']} ({e['days_left']} days)" for e in exams] or ["- none"]

    reminders = list_reminders(user_id)[:8]
    lines.append("\nREMINDERS:")
    lines += [f"- {r['title']} at {r['remind_at']}{' (DUE NOW)' if r['due'] else ''}" for r in reminders] or ["- none"]

    learning = learning_stats(user_id)
    lines.append(f"\nLEARNING: {learning['quizzes_taken']} quizzes taken, average {learning['average'] if learning['average'] is not None else 'n/a'}%.")
    lines.append("Weak topics: " + (", ".join(f"{t['topic']} ({t['accuracy']}%)" for t in learning["weak_topics"][:8]) or "none identified"))

    docs = query("SELECT original_name FROM documents WHERE user_id = ? ORDER BY id DESC LIMIT 5", (user_id,))
    lines.append("Uploaded documents: " + (", ".join(d["original_name"] for d in docs) or "none"))
    return "\n".join(lines)


def weekly_study(user_id):
    today = _today()
    monday = today - timedelta(days=today.weekday())
    days = [monday + timedelta(days=i) for i in range(7)]
    rows = query(
        """SELECT session_date, COALESCE(SUM(CASE WHEN completed = 1 THEN duration_min END), 0) AS done, SUM(duration_min) AS planned
           FROM study_sessions WHERE user_id = ? AND kind != 'break' AND session_date BETWEEN ? AND ? GROUP BY session_date""",
        (user_id, days[0].isoformat(), days[-1].isoformat()),
    )
    by_day = {r["session_date"]: r for r in rows}
    done = [round((by_day[d.isoformat()]["done"] if d.isoformat() in by_day else 0) / 60, 1) for d in days]
    planned = [round((by_day[d.isoformat()]["planned"] if d.isoformat() in by_day else 0) / 60, 1) for d in days]
    return {"labels": [d.strftime("%a") for d in days], "done": done, "planned": planned, "total_done": round(sum(done), 1), "total_planned": round(sum(planned), 1)}


def upcoming_activities(user_id, days=7):
    start = _today()
    end = start + timedelta(days=days)
    s, e = start.isoformat(), end.isoformat()
    items = []
    for t in query("SELECT * FROM assignments WHERE user_id = ? AND status = 'pending' AND deadline BETWEEN ? AND ?", (user_id, s, e)):
        items.append({"date": t["deadline"], "time": "", "kind": "task", "icon": "fa-list-check", "title": t["title"], "sub": t["subject"] or "Deadline", "url": "/tasks"})
    for r in query("SELECT * FROM reminders WHERE user_id = ? AND completed = 0 AND substr(remind_at,1,10) BETWEEN ? AND ?", (user_id, s, e)):
        items.append({"date": r["remind_at"][:10], "time": r["remind_at"][11:], "kind": "reminder", "icon": "fa-bell", "title": r["title"], "sub": r["category"].capitalize(), "url": "/reminders"})
    for x in query("SELECT * FROM study_sessions WHERE user_id = ? AND completed = 0 AND kind != 'break' AND session_date BETWEEN ? AND ?", (user_id, s, e)):
        items.append({"date": x["session_date"], "time": x["start_time"], "kind": "study", "icon": "fa-book-open", "title": x["subject"] + (f" · {x['topic']}" if x["topic"] else ""), "sub": f"{x['duration_min']} min", "url": "/planner"})
    for ex in query("SELECT * FROM exams WHERE user_id = ? AND exam_date BETWEEN ? AND ?", (user_id, s, e)):
        items.append({"date": ex["exam_date"], "time": "", "kind": "exam", "icon": "fa-file-pen", "title": f"{ex['subject']} exam", "sub": "Exam", "url": "/planner"})
    items.sort(key=lambda i: (i["date"], i["time"] or "99:99"))
    grouped = {}
    for item in items:
        grouped.setdefault(item["date"], []).append(item)
    return grouped


def exam_readiness(user_id):
    result = []
    for exam in upcoming_exams(user_id):
        row = query(
            """SELECT COUNT(*) AS planned, COALESCE(SUM(completed), 0) AS done FROM study_sessions
               WHERE user_id = ? AND lower(subject) = lower(?) AND kind != 'break' AND session_date <= ?""",
            (user_id, exam["subject"], exam["exam_date"]), one=True,
        )
        exam["planned"], exam["done"] = row["planned"], row["done"]
        exam["readiness"] = round(100 * row["done"] / row["planned"]) if row["planned"] else None
        result.append(exam)
    return result


def today_overview(user_id):
    today = _today().isoformat()
    tasks = [t for t in pending_tasks(user_id) if t["deadline"] <= today]
    sessions = study_sessions_between(user_id, today, today)
    reminders = [r for r in list_reminders(user_id) if r["remind_at"][:10] <= today]
    return {"tasks": tasks, "sessions": sessions, "reminders": reminders}
