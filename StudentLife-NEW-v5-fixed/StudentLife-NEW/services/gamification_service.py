from datetime import date, timedelta

from database.db import query
from services import student_service

LEARN_KINDS = ("session_done", "quiz_taken", "note_created", "doc_uploaded", "chat")
TODAY_LEARN_KINDS = ("quiz_taken", "note_created", "doc_uploaded", "chat")
MILESTONES = (3, 7, 14, 30)
WEEK_GOAL_DAYS = 5

QUOTES = [
    "Small steps every day add up to big results.",
    "You don't have to be perfect, just keep showing up.",
    "Ten focused minutes beat an hour of worrying.",
    "Future you will thank you for starting today.",
    "Progress, not perfection.",
    "One page, one problem, one task at a time.",
    "Rest is part of studying. Take your breaks.",
    "Every expert was once a beginner who kept going.",
    "Start with the easiest task to build momentum.",
    "Your effort today is tomorrow's confidence.",
]

BADGES = [
    ("first_task", "First Step", "fa-flag", "Complete your first task", "tasks", 1),
    ("task_master", "Task Master", "fa-list-check", "Complete 10 tasks", "tasks", 10),
    ("focused", "Focused", "fa-bullseye", "Finish 5 study sessions", "sessions", 5),
    ("streak3", "On a Roll", "fa-fire", "Study 3 days in a row", "best_streak", 3),
    ("streak7", "Week Warrior", "fa-fire-flame-curved", "Study 7 days in a row", "best_streak", 7),
    ("quiz80", "Quiz Whiz", "fa-circle-question", "Score 80% or more on a quiz", "best_quiz", 80),
    ("perfect", "Perfect Score", "fa-trophy", "Score 100% on a quiz", "best_quiz", 100),
    ("notes3", "Note Taker", "fa-note-sticky", "Generate 3 sets of notes", "notes", 3),
    ("curious", "Curious Mind", "fa-lightbulb", "Ask Study Buddy 10 questions", "chats", 10),
    ("attendance", "Attendance Star", "fa-star", "Meet your target in every subject", "att_star", 1),
    ("budget", "Budget Keeper", "fa-piggy-bank", "Stay within this month's budget", "budget_ok", 1),
]


def _placeholders(items):
    return ",".join("?" * len(items))


def active_dates(user_id):
    rows = query(
        f"""SELECT substr(created_at,1,10) AS d FROM activity_log WHERE user_id = ? AND kind IN ({_placeholders(LEARN_KINDS)})
            UNION SELECT substr(completed_at,1,10) FROM assignments WHERE user_id = ? AND completed_at IS NOT NULL
            UNION SELECT substr(completed_at,1,10) FROM study_sessions WHERE user_id = ? AND completed = 1 AND completed_at IS NOT NULL""",
        (user_id, *LEARN_KINDS, user_id, user_id),
    )
    return {r["d"] for r in rows}


def streaks(user_id):
    days = active_dates(user_id)
    today = date.today()
    cursor = today if today.isoformat() in days else today - timedelta(days=1)
    current = 0
    while cursor.isoformat() in days:
        current += 1
        cursor -= timedelta(days=1)
    best = run = 0
    previous = None
    for d in sorted(days):
        day = date.fromisoformat(d)
        run = run + 1 if previous and (day - previous).days == 1 else 1
        best = max(best, run)
        previous = day
    upcoming = next((m for m in MILESTONES if m > current), None)
    return {"current": current, "best": best, "active_today": today.isoformat() in days, "next_milestone": upcoming}


def daily_goals(user_id):
    today = date.today().isoformat()
    sessions = query(
        "SELECT COUNT(*) AS planned, COALESCE(SUM(completed), 0) AS done FROM study_sessions WHERE user_id = ? AND session_date = ? AND kind != 'break'",
        (user_id, today), one=True,
    )
    tasks_done = query("SELECT COUNT(*) AS n FROM assignments WHERE user_id = ? AND substr(completed_at,1,10) = ?", (user_id, today), one=True)["n"]
    pending = query("SELECT COUNT(*) AS n FROM assignments WHERE user_id = ? AND status = 'pending'", (user_id,), one=True)["n"]
    learned = query(
        f"SELECT COUNT(*) AS n FROM activity_log WHERE user_id = ? AND substr(created_at,1,10) = ? AND kind IN ({_placeholders(TODAY_LEARN_KINDS)})",
        (user_id, today, *TODAY_LEARN_KINDS), one=True,
    )["n"]
    goals = []
    if sessions["planned"]:
        goals.append({"key": "study", "label": "Finish today's study sessions", "done": sessions["done"], "total": sessions["planned"],
                      "met": sessions["done"] >= sessions["planned"], "url": "/planner", "icon": "fa-book-open"})
    if pending or tasks_done:
        goals.append({"key": "task", "label": "Complete a task", "done": min(tasks_done, 1), "total": 1,
                      "met": tasks_done >= 1, "url": "/tasks", "icon": "fa-list-check"})
    goals.append({"key": "learn", "label": "Learn something with Study Buddy", "done": min(learned, 1), "total": 1,
                  "met": learned >= 1, "url": "/learnmate", "icon": "fa-robot"})
    met = sum(1 for g in goals if g["met"])
    return {"goals": goals, "met": met, "percent": round(100 * met / len(goals)), "all_met": met == len(goals)}


def weekly_progress(user_id):
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    days = active_dates(user_id)
    week = []
    for i in range(7):
        d = monday + timedelta(days=i)
        week.append({"label": d.strftime("%a")[0], "active": d.isoformat() in days, "today": d == today, "future": d > today})
    count = sum(1 for d in week if d["active"])
    return {"days": week, "active_days": count, "goal": WEEK_GOAL_DAYS, "percent": min(100, round(100 * count / WEEK_GOAL_DAYS))}


def _scalar(sql, args):
    return query(sql, args, one=True)[0]


def _stats(user_id, streak_best):
    profile = student_service.get_profile(user_id)
    subjects = [s for s in student_service.subjects_with_stats(user_id, profile["attendance_target"]) if s["total"] > 0]
    expenses = student_service.expense_summary(user_id)
    has_expense = bool(expenses["by_category"])
    return {
        "tasks": _scalar("SELECT COUNT(*) FROM assignments WHERE user_id = ? AND status = 'completed'", (user_id,)),
        "sessions": _scalar("SELECT COUNT(*) FROM study_sessions WHERE user_id = ? AND completed = 1 AND kind != 'break'", (user_id,)),
        "best_quiz": round(_scalar("SELECT COALESCE(MAX(score * 100.0 / total), 0) FROM quiz_attempts WHERE user_id = ?", (user_id,))),
        "notes": _scalar("SELECT COUNT(*) FROM notes WHERE user_id = ?", (user_id,)),
        "chats": _scalar("SELECT COUNT(*) FROM chat_messages WHERE user_id = ? AND scope = 'study' AND role = 'user'", (user_id,)),
        "best_streak": streak_best,
        "att_star": int(bool(subjects) and all(s["status"] == "safe" for s in subjects)),
        "budget_ok": int(has_expense and expenses["level"] != "over"),
    }


def badges(user_id, streak_best=None):
    if streak_best is None:
        streak_best = streaks(user_id)["best"]
    stats = _stats(user_id, streak_best)
    result = []
    for badge_id, name, icon, desc, key, target in BADGES:
        value = stats[key]
        result.append({"id": badge_id, "name": name, "icon": icon, "desc": desc, "value": min(value, target), "target": target,
                       "earned": value >= target, "percent": min(100, round(100 * value / target))})
    return result


def earned_ids(user_id):
    return {b["id"] for b in badges(user_id) if b["earned"]}


def motivation(streak, goals, overdue):
    if goals["all_met"]:
        return "All of today's goals are done. Enjoy a well-earned break!"
    if streak["current"] >= 7:
        return f"{streak['current']} days in a row. You're building a real habit!"
    if streak["current"] >= 3:
        return f"{streak['current']}-day streak. Keep the momentum going!"
    if overdue:
        return "Start with the smallest overdue task. Momentum beats perfection."
    return QUOTES[date.today().toordinal() % len(QUOTES)]


def cheer(user_id, before_ids, base):
    parts = [base]
    new = [b["name"] for b in badges(user_id) if b["earned"] and b["id"] not in before_ids]
    if new:
        parts.append("Badge unlocked: " + ", ".join(new) + "!")
    streak = streaks(user_id)["current"]
    if streak in MILESTONES:
        parts.append(f"{streak}-day streak!")
    if daily_goals(user_id)["all_met"]:
        parts.append("All of today's goals are complete. Great day!")
    return " ".join(parts)
