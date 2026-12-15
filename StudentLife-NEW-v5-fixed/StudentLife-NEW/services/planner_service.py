import json
from collections import defaultdict
from datetime import date, datetime, timedelta

from database.db import execute, query
from services import ai_service
from services.ai_service import AIError

SESSION_KINDS = ("study", "revision", "break")

SYSTEM = (
    "You are an expert academic coach who builds realistic study timetables. "
    "Respond with a single JSON object only, no commentary."
)


def _to_minutes(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _to_hhmm(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _valid_time(value):
    try:
        datetime.strptime(str(value), "%H:%M")
        return True
    except ValueError:
        return False


def _resolve_subject(name, allowed):
    lookup = {a.lower(): a for a in allowed}
    return lookup.get(str(name).strip().lower())


def clean_sessions(raw, start, end, allowed_subjects, hours_per_day):
    if not isinstance(raw, dict) or not isinstance(raw.get("sessions"), list):
        raise AIError("The AI did not return a usable study plan. Please try again.")
    cap = int(hours_per_day * 60 * 1.15)
    by_day = defaultdict(list)
    for item in raw["sessions"]:
        if not isinstance(item, dict):
            continue
        kind = str(item.get("type", "study")).lower()
        if kind not in SESSION_KINDS:
            kind = "study"
        try:
            day = datetime.strptime(str(item.get("date")), "%Y-%m-%d").date().isoformat()
            duration = int(item.get("duration_min"))
        except (ValueError, TypeError):
            continue
        if not (start <= day <= end) or not _valid_time(item.get("start")) or not 5 <= duration <= 240:
            continue
        if kind == "break":
            subject = "Break"
        else:
            subject = _resolve_subject(item.get("subject", ""), allowed_subjects)
            if not subject:
                continue
        by_day[day].append(
            {
                "date": day,
                "start": item["start"],
                "duration_min": duration,
                "subject": subject,
                "topic": str(item.get("topic", ""))[:120],
                "type": kind,
            }
        )
    cleaned = []
    for day in sorted(by_day):
        cursor, studied = 0, 0
        for s in sorted(by_day[day], key=lambda x: x["start"]):
            begin = max(_to_minutes(s["start"]), cursor)
            if begin + s["duration_min"] > 24 * 60:
                continue
            if s["type"] != "break":
                if studied + s["duration_min"] > cap:
                    continue
                studied += s["duration_min"]
            s["start"] = _to_hhmm(begin)
            cursor = begin + s["duration_min"]
            cleaned.append(s)
    if not any(s["type"] != "break" for s in cleaned):
        raise AIError("The AI did not return a usable study plan. Please try again.")
    return cleaned


def generate_plan(user_id, subjects, hours_per_day, start_date, days, note=""):
    end_date = (datetime.strptime(start_date, "%Y-%m-%d").date() + timedelta(days=days - 1)).isoformat()
    exams = query(
        "SELECT subject, exam_date FROM exams WHERE user_id = ? AND exam_date >= ? ORDER BY exam_date",
        (user_id, start_date),
    )
    subject_lines = []
    for s in subjects:
        topics = ", ".join(s["topics"]) if s["topics"] else "choose sensible topics for this subject"
        subject_lines.append(f"- {s['name']} (difficulty: {s['difficulty']}; topics: {topics})")
    exam_lines = [f"- {e['subject']}: exam on {e['exam_date']}" for e in exams] or ["- no exams entered"]
    prompt = f"""Create a study timetable.

Date range: {start_date} to {end_date} ({days} day(s)).
Available study time: at most {hours_per_day} hours of study per day (breaks not counted).
Subjects:
{chr(10).join(subject_lines)}
Exams:
{chr(10).join(exam_lines)}
Student note: {note or 'none'}

Rules:
- Give more time to hard subjects and subjects whose exam is nearest.
- Add "revision" sessions for subjects in the 2 days before their exam; schedule nothing for a subject after its exam date.
- Study sessions last 25 to 90 minutes. Put a "break" session (10 to 20 minutes) after long study blocks.
- Start times between 06:00 and 22:00, no overlapping sessions, never exceed the daily limit.
- The "subject" of study and revision sessions must be exactly one of the subject names above.

Return JSON:
{{"summary": "2-3 sentence overview",
  "goals": ["3 to 5 realistic goals"],
  "sessions": [{{"date": "YYYY-MM-DD", "start": "HH:MM", "duration_min": 45, "subject": "...", "topic": "...", "type": "study|revision|break"}}]}}"""
    raw = ai_service.generate_json(prompt, SYSTEM)
    sessions = clean_sessions(raw, start_date, end_date, [s["name"] for s in subjects], hours_per_day)
    goals = [str(g)[:200] for g in raw.get("goals", []) if isinstance(g, str)][:6]
    title = f"Plan {start_date} to {end_date}" if days > 1 else f"Plan for {start_date}"
    plan_id = execute(
        "INSERT INTO study_plans (user_id, title, summary, goals) VALUES (?, ?, ?, ?)",
        (user_id, title, str(raw.get("summary", ""))[:600], json.dumps(goals)),
    )
    for s in sessions:
        execute(
            """INSERT INTO study_sessions (user_id, plan_id, session_date, start_time, duration_min, subject, topic, kind)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (user_id, plan_id, s["date"], s["start"], s["duration_min"], s["subject"], s["topic"], s["type"]),
        )
    return plan_id, len(sessions)


def reorganize_missed(user_id, hours_per_day, days_ahead=7):
    today = date.today().isoformat()
    horizon = (date.today() + timedelta(days=days_ahead - 1)).isoformat()
    missed = query(
        "SELECT * FROM study_sessions WHERE user_id = ? AND session_date < ? AND completed = 0 AND kind != 'break'",
        (user_id, today),
    )
    if not missed:
        return 0
    upcoming = query(
        "SELECT * FROM study_sessions WHERE user_id = ? AND session_date BETWEEN ? AND ? ORDER BY session_date, start_time",
        (user_id, today, horizon),
    )
    missed_lines = [f"- id {m['id']}: {m['subject']} / {m['topic'] or 'general'} ({m['duration_min']} min, originally {m['session_date']})" for m in missed]
    busy_lines = [f"- {u['session_date']} {u['start_time']} for {u['duration_min']} min ({u['subject']})" for u in upcoming] or ["- nothing scheduled"]
    prompt = f"""A student missed these study sessions:
{chr(10).join(missed_lines)}

Already scheduled between {today} and {horizon}:
{chr(10).join(busy_lines)}

Reschedule every missed session into a free slot between {today} and {horizon}.
Limit: {hours_per_day} hours of study per day including sessions already scheduled. Start times 06:00-22:00, no overlaps.
Return JSON: {{"moves": [{{"id": 12, "date": "YYYY-MM-DD", "start": "HH:MM"}}]}}"""
    raw = ai_service.generate_json(prompt, SYSTEM)
    moves = raw.get("moves") if isinstance(raw, dict) else None
    if not isinstance(moves, list):
        raise AIError("The AI did not return a usable reschedule. Please try again.")
    missed_map = {m["id"]: m for m in missed}
    occupied = defaultdict(list)
    studied = defaultdict(int)
    for u in upcoming:
        occupied[u["session_date"]].append((_to_minutes(u["start_time"]), _to_minutes(u["start_time"]) + u["duration_min"]))
        if u["kind"] != "break":
            studied[u["session_date"]] += u["duration_min"]
    cap = int(hours_per_day * 60 * 1.25)
    applied = 0
    for move in moves:
        try:
            mid, day, start = int(move["id"]), str(move["date"]), str(move["start"])
            datetime.strptime(day, "%Y-%m-%d")
        except (KeyError, ValueError, TypeError):
            continue
        session = missed_map.get(mid)
        if not session or not (today <= day <= horizon) or not _valid_time(start):
            continue
        begin = _to_minutes(start)
        duration = session["duration_min"]
        for a, b in sorted(occupied[day]):
            if begin < b and begin + duration > a:
                begin = b
        if begin + duration > 24 * 60 or studied[day] + duration > cap:
            continue
        occupied[day].append((begin, begin + duration))
        studied[day] += duration
        execute(
            "UPDATE study_sessions SET session_date = ?, start_time = ? WHERE id = ? AND user_id = ?",
            (day, _to_hhmm(begin), mid, user_id),
        )
        applied += 1
    if not applied:
        raise AIError("The AI could not find valid slots for the missed sessions. Try again or move them manually.")
    return applied
