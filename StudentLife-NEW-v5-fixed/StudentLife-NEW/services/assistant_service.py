import json
import re
from datetime import date, datetime

from flask import current_app

from database.db import execute, query
from services import ai_service, pdf_service, planner_service, quiz_service, student_service
from services.ai_service import AIError

SOURCE_LABELS = {
    "DOCUMENT": "From your document",
    "BOTH": "Document + general knowledge",
    "GENERAL": "General AI knowledge",
}
TAG = re.compile(r"^\s*\[SOURCE:\s*(DOCUMENT|GENERAL|BOTH)\]\s*", re.IGNORECASE)

STUDY_SYSTEM = """You are LearnMate, a friendly study assistant for college students.
Explain difficult topics in simple language, give examples when useful, and tailor answers to exam preparation when asked.
Format answers in Markdown.
{doc_rules}
Begin every answer with exactly one tag on its own line: [SOURCE: DOCUMENT] if the answer comes only from the document, [SOURCE: BOTH] if it uses the document plus general knowledge, or [SOURCE: GENERAL] if it uses general knowledge only."""

DOC_RULES_WITH = """A DOCUMENT is selected. Prioritise its content. If the document does not cover the question, say so clearly and then answer from general knowledge using [SOURCE: GENERAL]. Never present general knowledge as if it came from the document.

DOCUMENT ({name}):
{text}"""

DOC_RULES_NONE = "No document is selected, so always use [SOURCE: GENERAL]."

ASSISTANT_SYSTEM = """You are the StudentLife AI assistant, a smart companion for a college student.
You have the student's REAL data below. Answer using that data: quote actual titles, dates, percentages and amounts. Do not invent records. If the data needed to answer is missing (for example no subjects or no expenses), say so and tell the student where in the app to add it.
Be concise and practical. Use Markdown with short lists. When asked what to do today, order tasks by deadline and priority and justify briefly.

STUDENT DATA
{context}
{document}"""


def _save_message(user_id, scope, document_id, role, content, label=""):
    execute(
        "INSERT INTO chat_messages (user_id, scope, document_id, role, content, source_label) VALUES (?, ?, ?, ?, ?, ?)",
        (user_id, scope, document_id, role, content, label),
    )


def history(user_id, scope, document_id=None, limit=40):
    sql = "SELECT role, content, source_label, created_at FROM chat_messages WHERE user_id = ? AND scope = ?"
    args = [user_id, scope]
    if scope == "study":
        sql += " AND document_id IS ?"
        args.append(document_id)
    rows = query(sql + " ORDER BY id DESC LIMIT ?", args + [limit])
    return [dict(r) for r in reversed(rows)]


def clear_history(user_id, scope, document_id=None):
    sql = "DELETE FROM chat_messages WHERE user_id = ? AND scope = ?"
    args = [user_id, scope]
    if scope == "study":
        sql += " AND document_id IS ?"
        args.append(document_id)
    execute(sql, args)


def _messages(past, new_message):
    messages = [{"role": m["role"], "content": m["content"]} for m in past[-10:]]
    while messages and messages[0]["role"] != "user":
        messages.pop(0)
    return messages + [{"role": "user", "content": new_message}]


def study_chat(user_id, message, document):
    if document:
        rules = DOC_RULES_WITH.format(name=document["original_name"], text=pdf_service.relevant_excerpt(document["text"], message))
    else:
        rules = DOC_RULES_NONE
    doc_id = document["id"] if document else None
    past = history(user_id, "study", doc_id)
    raw = ai_service.complete(_messages(past, message), STUDY_SYSTEM.format(doc_rules=rules), temperature=0.4)
    match = TAG.match(raw)
    if match:
        key = match.group(1).upper()
        answer = TAG.sub("", raw, count=1).strip()
    else:
        key, answer = ("GENERAL" if not document else ""), raw.strip()
    label = SOURCE_LABELS.get(key, "Source not specified")
    if not document and key != "GENERAL":
        label = SOURCE_LABELS["GENERAL"]
    _save_message(user_id, "study", doc_id, "user", message)
    _save_message(user_id, "study", doc_id, "assistant", answer, label)
    student_service.log_activity(user_id, "chat", f"Asked LearnMate: {message[:80]}")
    return {"reply": answer, "source": label}


def _intent_quiz(message):
    lower = message.lower()
    if not re.search(r"\b(quiz|mcqs?|test me)\b", lower):
        return None
    if not re.search(r"\b(generate|create|make|give|prepare|build|set)\b", lower):
        return None
    count = re.search(r"(\d+)\s*(?:questions?|mcqs?)", lower)
    topic = re.search(r"\b(?:about|on|for|of)\s+(.+?)[\s.?!]*$", message, re.IGNORECASE)
    return {
        "count": max(3, min(int(count.group(1)), 15)) if count else 5,
        "topic": topic.group(1).strip() if topic else "",
        "from_pdf": bool(re.search(r"\b(pdf|document|upload)", lower)),
    }


def _intent_plan(message):
    lower = message.lower()
    return bool(re.search(r"(study|revision)\s+(plan|schedule|timetable)", lower)) and bool(
        re.search(r"\b(create|make|generate|build|prepare|give|need|plan my)\b", lower)
    )


def _latest_document(user_id):
    return query("SELECT * FROM documents WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,), one=True)


def create_quiz_record(user_id, title, difficulty, questions, document_id=None):
    return execute(
        "INSERT INTO quizzes (user_id, document_id, title, difficulty, questions) VALUES (?, ?, ?, ?, ?)",
        (user_id, document_id, title[:100], difficulty, quiz_service.dumps(questions)),
    )


def _handle_quiz(user_id, intent):
    document = _latest_document(user_id) if intent["from_pdf"] else None
    if not intent["topic"] and not document:
        return {"reply": "Which topic should the quiz cover? For example: *Generate a quiz about Python.* You can also upload a PDF and ask for a quiz from it."}
    cfg = current_app.config["MAX_AI_SOURCE_CHARS"]
    if document:
        source, doc_based, title = document["text"], True, document["original_name"]
    else:
        source, doc_based, title = intent["topic"], False, intent["topic"]
    result = quiz_service.generate_quiz(source, intent["count"], "medium", doc_based, cfg)
    quiz_id = create_quiz_record(user_id, result["title"] or f"Quiz: {title}", "medium", result["questions"], document["id"] if document else None)
    student_service.log_activity(user_id, "quiz_created", f"Created quiz: {title[:80]}")
    return {
        "reply": f"I created a {len(result['questions'])}-question medium quiz on **{title}**.",
        "action": {"label": "Take the quiz", "url": f"/learnmate/quiz?quiz={quiz_id}"},
    }


def _handle_plan(user_id):
    subjects = query("SELECT name, difficulty FROM subjects WHERE user_id = ? ORDER BY name", (user_id,))
    if not subjects:
        return {"reply": "I need your subjects first. Add them on the Attendance page, then ask me again."}
    data = [{"name": s["name"], "difficulty": s["difficulty"], "topics": []} for s in subjects]
    _, count = planner_service.generate_plan(user_id, data, 3, date.today().isoformat(), 7, "Created from the assistant chat.")
    student_service.log_activity(user_id, "plan_created", "Created a 7-day study plan")
    return {
        "reply": f"I built a 7-day plan with {count} sessions using your subjects, difficulty levels and exam dates (3 study hours per day).",
        "action": {"label": "Open Study Planner", "url": "/planner"},
    }


def central_assistant(user_id, message):
    quiz_intent = _intent_quiz(message)
    if quiz_intent:
        result = _handle_quiz(user_id, quiz_intent)
    elif _intent_plan(message):
        result = _handle_plan(user_id)
    else:
        document = ""
        if re.search(r"\b(pdf|document|upload|notes)\b", message.lower()):
            latest = _latest_document(user_id)
            if latest:
                excerpt = pdf_service.relevant_excerpt(latest["text"], message, 10000)
                document = f"\nLATEST UPLOADED DOCUMENT ({latest['original_name']}):\n{excerpt}"
        system = ASSISTANT_SYSTEM.format(context=student_service.build_context(user_id), document=document)
        past = history(user_id, "assistant")
        reply = ai_service.complete(_messages(past, message), system, temperature=0.4)
        result = {"reply": reply.strip()}
    _save_message(user_id, "assistant", None, "user", message)
    _save_message(user_id, "assistant", None, "assistant", result["reply"])
    return result


def _cached(user_id, key, builder, refresh=False):
    today = date.today().isoformat()
    if not refresh:
        row = query("SELECT content FROM ai_cache WHERE user_id = ? AND cache_key = ? AND cache_date = ?", (user_id, key, today), one=True)
        if row:
            return json.loads(row["content"])
    data = builder()
    execute("DELETE FROM ai_cache WHERE user_id = ? AND cache_key = ?", (user_id, key))
    execute("INSERT INTO ai_cache (user_id, cache_key, cache_date, content) VALUES (?, ?, ?, ?)", (user_id, key, today, json.dumps(data)))
    return data


def _string_list(value, limit=6):
    if not isinstance(value, list):
        return []
    return [str(v).strip()[:300] for v in value if isinstance(v, (str, int, float)) and str(v).strip()][:limit]


def daily_recommendations(user_id, refresh=False):
    def build():
        prompt = f"""Using this student's real data, give 3 to 5 specific, actionable recommendations for today. Mention actual task names, subjects, amounts or dates.

{student_service.build_context(user_id)}

Return JSON: {{"recommendations": ["..."]}}"""
        raw = ai_service.generate_json(prompt, "You are a supportive academic coach. Respond with JSON only.")
        items = _string_list(raw.get("recommendations") if isinstance(raw, dict) else None)
        if not items:
            raise AIError("The AI did not return usable recommendations.")
        return items

    return _cached(user_id, "daily_recommendations", build, refresh)


def task_advice(user_id):
    tasks = student_service.pending_tasks(user_id)
    if not tasks:
        raise AIError("You have no pending tasks to analyse. Add a task first.")
    lines = [f"- id {t['id']}: {t['title']} [{t['subject'] or 'general'}], deadline {t['deadline']}, {t['days_left']} day(s) left{' OVERDUE' if t['overdue'] else ''}, priority {t['priority']}" for t in tasks[:25]]
    prompt = f"""Today is {date.today().isoformat()}. The student's pending assignments:
{chr(10).join(lines)}

Analyse them. Return JSON:
{{"summary": "2 sentence assessment",
  "do_first": {{"id": 0, "title": "...", "reason": "..."}},
  "urgent": ["titles needing attention now"],
  "schedule": [{{"time": "e.g. 4:00 PM - 5:00 PM", "task": "...", "note": "..."}}],
  "warnings": ["deadline warnings"]}}
Plan a realistic schedule for today (at most 4 blocks, with breaks implied)."""
    raw = ai_service.generate_json(prompt, "You are a practical study coach. Respond with JSON only.")
    if not isinstance(raw, dict) or not isinstance(raw.get("do_first"), dict):
        raise AIError("The AI returned an incomplete analysis. Please try again.")
    do_first = raw["do_first"]
    schedule = [
        {"time": str(b.get("time", ""))[:40], "task": str(b.get("task", ""))[:150], "note": str(b.get("note", ""))[:200]}
        for b in raw.get("schedule", [])
        if isinstance(b, dict) and b.get("task")
    ][:6]
    return {
        "summary": str(raw.get("summary", ""))[:500],
        "do_first": {"title": str(do_first.get("title", ""))[:150], "reason": str(do_first.get("reason", ""))[:400]},
        "urgent": _string_list(raw.get("urgent")),
        "schedule": schedule,
        "warnings": _string_list(raw.get("warnings")),
    }


def expense_advice(user_id, month):
    summary = student_service.expense_summary(user_id, month)
    if not summary["by_category"]:
        raise AIError("There are no expenses in this month to analyse yet.")
    rows = query(
        "SELECT expense_date, category, description, amount FROM expenses WHERE user_id = ? AND substr(expense_date,1,7) = ? ORDER BY amount DESC LIMIT 25",
        (user_id, summary["month"]),
    )
    lines = [f"- {r['expense_date']} {r['category']}: {r['description'] or 'no note'} = {r['amount']:.2f}" for r in rows]
    prompt = f"""A student's spending for {summary['month']}: budget {summary['budget']:.2f}, spent {summary['total']:.2f} ({summary['percent_used']}% used), remaining {summary['remaining']:.2f}.
By category: {json.dumps(summary['by_category'])}
Largest expenses:
{chr(10).join(lines)}

Return JSON: {{"summary": "analysis of the spending pattern", "unnecessary": ["specific expenses that look avoidable and why"], "tips": ["practical saving habits for a student"], "warning": "budget warning or empty string"}}"""
    raw = ai_service.generate_json(prompt, "You are a friendly student finance coach. Respond with JSON only.")
    if not isinstance(raw, dict) or not raw.get("summary"):
        raise AIError("The AI returned an incomplete analysis. Please try again.")
    warning = str(raw.get("warning", ""))[:300]
    if summary["level"] == "over" and not warning:
        warning = "You have exceeded your monthly budget."
    return {
        "summary": str(raw["summary"])[:600],
        "unnecessary": _string_list(raw.get("unnecessary")),
        "tips": _string_list(raw.get("tips")),
        "warning": warning,
    }
