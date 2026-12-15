import json
import re
from datetime import date

from flask import Blueprint, current_app, flash, g, jsonify, redirect, render_template, request, send_file, url_for

from database.db import execute, query
from services import assistant_service, gamification_service, notes_service, pdf_service, quiz_service, student_service
from services.ai_service import AIError
from utils import ValidationError, choice, clean_text, login_required, owned_or_404, parse_int

bp = Blueprint("learnmate", __name__)


def _documents():
    return query(
        "SELECT id, original_name, pages, char_count, uploaded_at FROM documents WHERE user_id = ? ORDER BY id DESC",
        (g.user["id"],),
    )


def _optional_document(value):
    if value in (None, "", 0, "0"):
        return None
    return owned_or_404("documents", parse_int(value, "Document"), g.user["id"])


@bp.route("/learnmate")
@login_required
def hub():
    uid = g.user["id"]
    count = lambda table: query(f"SELECT COUNT(*) AS n FROM {table} WHERE user_id = ?", (uid,), one=True)["n"]
    learning = student_service.learning_stats(uid)
    return render_template(
        "learnmate.html",
        stats={"documents": count("documents"), "notes": count("notes"), "quizzes": count("quizzes"), "average": learning["average"]},
        weak=learning["weak_topics"][:4],
    )


@bp.route("/learnmate/pdf")
@login_required
def pdf_analyzer():
    return render_template("pdf_analyzer.html", documents=_documents(), max_mb=current_app.config["MAX_UPLOAD_MB"])


@bp.route("/learnmate/pdf/upload", methods=["POST"])
@login_required
def pdf_upload():
    try:
        saved = pdf_service.save_pdf(request.files.get("pdf"), current_app.config["UPLOAD_FOLDER"], current_app.config["MAX_UPLOAD_MB"])
    except pdf_service.PDFError as exc:
        raise ValidationError(str(exc))
    doc_id = execute(
        "INSERT INTO documents (user_id, original_name, stored_name, pages, char_count, text) VALUES (?, ?, ?, ?, ?, ?)",
        (g.user["id"], saved["original_name"], saved["stored_name"], saved["pages"], len(saved["text"]), saved["text"]),
    )
    student_service.log_activity(g.user["id"], "doc_uploaded", f"Uploaded {saved['original_name']}")
    flash(f"Uploaded {saved['original_name']} ({saved['pages']} pages, {len(saved['text']):,} characters extracted).", "success")
    return redirect(url_for("learnmate.pdf_analyzer", doc=doc_id))


@bp.route("/learnmate/pdf/<int:doc_id>/delete", methods=["POST"])
@login_required
def pdf_delete(doc_id):
    doc = owned_or_404("documents", doc_id, g.user["id"])
    execute("DELETE FROM documents WHERE id = ? AND user_id = ?", (doc_id, g.user["id"]))
    pdf_service.delete_file(current_app.config["UPLOAD_FOLDER"], doc["stored_name"])
    flash("Document deleted.", "info")
    return redirect(url_for("learnmate.pdf_analyzer"))


@bp.route("/api/documents/<int:doc_id>")
@login_required
def api_document(doc_id):
    doc = owned_or_404("documents", doc_id, g.user["id"])
    preview_limit = 8000
    return jsonify(
        ok=True,
        id=doc["id"],
        name=doc["original_name"],
        pages=doc["pages"],
        chars=doc["char_count"],
        uploaded_at=doc["uploaded_at"],
        preview=doc["text"][:preview_limit],
        truncated=len(doc["text"]) > preview_limit,
    )


@bp.route("/learnmate/notes")
@login_required
def notes():
    saved = query(
        """SELECT n.id, n.title, n.style, n.created_at FROM notes n WHERE n.user_id = ? ORDER BY n.id DESC""",
        (g.user["id"],),
    )
    return render_template("notes.html", documents=_documents(), saved=saved, styles=notes_service.NOTE_STYLES)


def _note_response(note_id):
    note = query("SELECT * FROM notes WHERE id = ?", (note_id,), one=True)
    return jsonify(ok=True, id=note["id"], title=note["title"], style=note["style"], style_label=notes_service.NOTE_STYLES[note["style"]][0], content=note["content"], created_at=note["created_at"])


def _create_note(title, style, source, document_id, source_text):
    content = notes_service.generate_notes(source, style, title, current_app.config["MAX_AI_SOURCE_CHARS"])
    note_id = execute(
        "INSERT INTO notes (user_id, document_id, title, style, content, source_text) VALUES (?, ?, ?, ?, ?, ?)",
        (g.user["id"], document_id, title[:120], style, content, source_text),
    )
    student_service.log_activity(g.user["id"], "note_created", f"{notes_service.NOTE_STYLES[style][0]}: {title[:70]}")
    return note_id


@bp.route("/api/notes/generate", methods=["POST"])
@login_required
def api_notes_generate():
    body = request.get_json(silent=True) or {}
    style = choice(body.get("style"), list(notes_service.NOTE_STYLES), "Note style")
    doc = _optional_document(body.get("document_id"))
    if doc:
        note_id = _create_note(doc["original_name"], style, doc["text"], doc["id"], "")
    else:
        text = clean_text(body.get("text"), "Text or topic", 20000)
        if len(text) < 3:
            raise ValidationError("Enter a topic or paste some text.")
        title = re.sub(r"\s+", " ", text)[:60]
        note_id = _create_note(title, style, text, None, text)
    return _note_response(note_id)


@bp.route("/api/notes/<int:note_id>")
@login_required
def api_note(note_id):
    owned_or_404("notes", note_id, g.user["id"])
    return _note_response(note_id)


@bp.route("/api/notes/<int:note_id>/regenerate", methods=["POST"])
@login_required
def api_note_regenerate(note_id):
    note = owned_or_404("notes", note_id, g.user["id"])
    style = choice((request.get_json(silent=True) or {}).get("style"), list(notes_service.NOTE_STYLES), "Note style")
    doc = query("SELECT * FROM documents WHERE id = ? AND user_id = ?", (note["document_id"], g.user["id"]), one=True) if note["document_id"] else None
    if doc:
        new_id = _create_note(note["title"], style, doc["text"], doc["id"], "")
    elif note["source_text"]:
        new_id = _create_note(note["title"], style, note["source_text"], None, note["source_text"])
    else:
        raise ValidationError("The original source of these notes is no longer available.")
    return _note_response(new_id)


@bp.route("/learnmate/notes/<int:note_id>/delete", methods=["POST"])
@login_required
def note_delete(note_id):
    owned_or_404("notes", note_id, g.user["id"])
    execute("DELETE FROM notes WHERE id = ? AND user_id = ?", (note_id, g.user["id"]))
    flash("Notes deleted.", "info")
    return redirect(url_for("learnmate.notes"))


@bp.route("/learnmate/notes/<int:note_id>/download")
@login_required
def note_download(note_id):
    note = owned_or_404("notes", note_id, g.user["id"])
    label = notes_service.NOTE_STYLES[note["style"]][0]
    buffer = notes_service.notes_to_pdf(f"{note['title']} - {label}", note["content"])
    filename = re.sub(r"[^A-Za-z0-9_-]+", "_", note["title"]).strip("_")[:50] or "notes"
    return send_file(buffer, mimetype="application/pdf", as_attachment=True, download_name=f"{filename}_{note['style']}.pdf")


@bp.route("/learnmate/quiz")
@login_required
def quiz():
    quizzes = query(
        """SELECT q.id, q.title, q.difficulty, q.created_at, COUNT(a.id) AS attempts, MAX(a.score * 100.0 / a.total) AS best
           FROM quizzes q LEFT JOIN quiz_attempts a ON a.quiz_id = q.id
           WHERE q.user_id = ? GROUP BY q.id ORDER BY q.id DESC""",
        (g.user["id"],),
    )
    return render_template("quiz.html", documents=_documents(), quizzes=quizzes, preload=request.args.get("quiz", ""))


@bp.route("/api/quiz/generate", methods=["POST"])
@login_required
def api_quiz_generate():
    body = request.get_json(silent=True) or {}
    count = parse_int(body.get("count") or 5, "Number of questions", 3, 20)
    difficulty = choice(body.get("difficulty") or "medium", quiz_service.DIFFICULTIES, "Difficulty")
    doc = _optional_document(body.get("document_id"))
    cfg = current_app.config["MAX_AI_SOURCE_CHARS"]
    if doc:
        result = quiz_service.generate_quiz(doc["text"], count, difficulty, True, cfg)
        title = result["title"] or f"Quiz: {doc['original_name']}"
    else:
        topic = clean_text(body.get("topic"), "Topic", 5000)
        if len(topic) < 3:
            raise ValidationError("Enter a topic for the quiz.")
        result = quiz_service.generate_quiz(topic, count, difficulty, len(topic) >= 200, cfg)
        title = result["title"] or f"Quiz: {topic[:60]}"
    quiz_id = assistant_service.create_quiz_record(g.user["id"], title, difficulty, result["questions"], doc["id"] if doc else None)
    student_service.log_activity(g.user["id"], "quiz_created", f"Created quiz: {title[:80]}")
    return jsonify(ok=True, id=quiz_id, short=len(result["questions"]) < count, count=len(result["questions"]))


def _quiz_questions(quiz_row):
    return json.loads(quiz_row["questions"])


@bp.route("/api/quiz/<int:quiz_id>")
@login_required
def api_quiz(quiz_id):
    row = owned_or_404("quizzes", quiz_id, g.user["id"])
    return jsonify(ok=True, id=row["id"], title=row["title"], difficulty=row["difficulty"], questions=quiz_service.public_questions(_quiz_questions(row)))


@bp.route("/api/quiz/<int:quiz_id>/submit", methods=["POST"])
@login_required
def api_quiz_submit(quiz_id):
    row = owned_or_404("quizzes", quiz_id, g.user["id"])
    answers = (request.get_json(silent=True) or {}).get("answers")
    try:
        score, results, topics = quiz_service.score_quiz(_quiz_questions(row), answers)
    except ValueError as exc:
        raise ValidationError(str(exc))
    before = gamification_service.earned_ids(g.user["id"])
    attempt_id = execute(
        "INSERT INTO quiz_attempts (user_id, quiz_id, score, total, answers, topic_results) VALUES (?, ?, ?, ?, ?, ?)",
        (g.user["id"], quiz_id, score, len(results), json.dumps(answers), json.dumps(topics)),
    )
    student_service.log_activity(g.user["id"], "quiz_taken", f"Scored {score}/{len(results)} on {row['title'][:60]}")
    revise = sorted({r["topic"] for r in results if not r["is_correct"]})
    new_badges = [b["name"] for b in gamification_service.badges(g.user["id"]) if b["earned"] and b["id"] not in before]
    return jsonify(ok=True, new_badges=new_badges, attempt_id=attempt_id, score=score, total=len(results), percent=round(score * 100 / len(results)), results=results, revise=revise)


@bp.route("/api/attempts/<int:attempt_id>")
@login_required
def api_attempt(attempt_id):
    attempt = owned_or_404("quiz_attempts", attempt_id, g.user["id"])
    quiz_row = owned_or_404("quizzes", attempt["quiz_id"], g.user["id"])
    _, results, _ = quiz_service.score_quiz(_quiz_questions(quiz_row), json.loads(attempt["answers"]))
    return jsonify(ok=True, title=quiz_row["title"], score=attempt["score"], total=attempt["total"], percent=round(attempt["score"] * 100 / attempt["total"]), results=results, taken_at=attempt["taken_at"])


@bp.route("/learnmate/quiz/<int:quiz_id>/delete", methods=["POST"])
@login_required
def quiz_delete(quiz_id):
    owned_or_404("quizzes", quiz_id, g.user["id"])
    execute("DELETE FROM quizzes WHERE id = ? AND user_id = ?", (quiz_id, g.user["id"]))
    flash("Quiz and its attempts deleted.", "info")
    return redirect(url_for("learnmate.quiz"))


@bp.route("/learnmate/chat")
@login_required
def chat():
    return render_template("chat.html", documents=_documents(), selected=request.args.get("doc", ""))


@bp.route("/api/chat", methods=["POST"])
@login_required
def api_chat():
    body = request.get_json(silent=True) or {}
    message = clean_text(body.get("message"), "Message", 2000)
    doc = _optional_document(body.get("document_id"))
    result = assistant_service.study_chat(g.user["id"], message, doc)
    return jsonify(ok=True, **result)


@bp.route("/api/chat/history")
@login_required
def api_chat_history():
    doc = _optional_document(request.args.get("document_id"))
    return jsonify(ok=True, messages=assistant_service.history(g.user["id"], "study", doc["id"] if doc else None))


@bp.route("/api/chat/clear", methods=["POST"])
@login_required
def api_chat_clear():
    doc = _optional_document((request.get_json(silent=True) or {}).get("document_id"))
    assistant_service.clear_history(g.user["id"], "study", doc["id"] if doc else None)
    return jsonify(ok=True)


@bp.route("/api/assistant", methods=["POST"])
@login_required
def api_assistant():
    message = clean_text((request.get_json(silent=True) or {}).get("message"), "Message", 1500)
    return jsonify(ok=True, **assistant_service.central_assistant(g.user["id"], message))


@bp.route("/api/assistant/history")
@login_required
def api_assistant_history():
    return jsonify(ok=True, messages=assistant_service.history(g.user["id"], "assistant", limit=30))


@bp.route("/api/assistant/clear", methods=["POST"])
@login_required
def api_assistant_clear():
    assistant_service.clear_history(g.user["id"], "assistant")
    return jsonify(ok=True)


@bp.route("/learnmate/progress")
@login_required
def progress():
    uid = g.user["id"]
    st = gamification_service.streaks(uid)
    return render_template("progress.html", learning=student_service.learning_stats(uid), hours=student_service.study_hours(uid),
                           streak=st, badges=gamification_service.badges(uid, st["best"]))
