import io
import json
import sqlite3
from datetime import date, timedelta

import pytest
from reportlab.pdfgen import canvas

from app import create_app
from services import ai_service, planner_service, quiz_service, student_service
from services.ai_service import AIError

TODAY = date.today().isoformat()
TOMORROW = (date.today() + timedelta(days=1)).isoformat()
YESTERDAY = (date.today() - timedelta(days=1)).isoformat()


class FakeAI:
    def __init__(self):
        self.calls = []
        self.fail = False
        self.handler = None

    def __call__(self, messages, system="", json_mode=False, temperature=0.5):
        self.calls.append({"messages": messages, "system": system, "json": json_mode})
        if self.fail:
            raise AIError("The AI provider's rate limit or quota was reached. Wait a minute and try again.")
        prompt = messages[-1]["content"]
        if self.handler:
            return self.handler(prompt, system, json_mode)
        if json_mode:
            return "{}"
        return "[SOURCE: DOCUMENT]\nAnswer from the document."


@pytest.fixture
def fake(monkeypatch):
    f = FakeAI()
    monkeypatch.setattr(ai_service, "complete", f)
    return f


@pytest.fixture
def app(tmp_path):
    return create_app({"TESTING": True, "DATABASE": str(tmp_path / "t.db"), "UPLOAD_FOLDER": str(tmp_path / "up"), "CSRF_ENABLED": False})


@pytest.fixture
def client(app):
    return app.test_client()


def register(client, email="a@example.com", name="Asha Rao"):
    return client.post("/register", data={"name": name, "email": email, "password": "password123", "confirm": "password123"}, follow_redirects=True)


@pytest.fixture
def user(client):
    register(client)
    return client


def make_pdf(text="Photosynthesis converts light energy into chemical energy in plants. " * 6):
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    y = 800
    for line in [text[i : i + 80] for i in range(0, len(text), 80)]:
        c.drawString(40, y, line)
        y -= 14
    c.save()
    return buf.getvalue()


def blank_pdf():
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.rect(50, 50, 100, 100)
    c.save()
    return buf.getvalue()


def upload(client, data, name="notes.pdf"):
    return client.post("/learnmate/pdf/upload", data={"pdf": (io.BytesIO(data), name)}, content_type="multipart/form-data", follow_redirects=True)


def db_rows_uid(app):
    return db_rows(app, "SELECT id FROM users")[0][0]


def db_rows(app, sql, args=()):
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    rows = conn.execute(sql, args).fetchall()
    conn.close()
    return rows


class TestStartupAndAuth:
    def test_app_starts_and_creates_tables(self, app):
        tables = {r["name"] for r in db_rows(app, "SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"users", "assignments", "documents", "quiz_attempts", "chat_messages"} <= tables

    def test_login_required(self, client):
        assert client.get("/dashboard").status_code == 302
        assert client.get("/api/reminders/due").status_code == 401

    def test_register_login_logout(self, client, app):
        r = register(client)
        assert b"Your academic life, organized in one place." in r.data
        stored = db_rows(app, "SELECT password_hash FROM users")[0][0]
        assert "password123" not in stored
        client.post("/logout", follow_redirects=True)
        assert client.get("/dashboard").status_code == 302
        bad = client.post("/login", data={"email": "a@example.com", "password": "wrong"})
        assert bad.status_code == 401
        good = client.post("/login", data={"email": "a@example.com", "password": "password123"}, follow_redirects=True)
        assert b"Good" in good.data

    def test_register_validation(self, client):
        r = client.post("/register", data={"name": "X", "email": "bad", "password": "password123", "confirm": "password123"}, follow_redirects=True)
        assert b"valid email" in r.data
        r = client.post("/register", data={"name": "X", "email": "x@y.com", "password": "short", "confirm": "short"}, follow_redirects=True)
        assert b"at least 8" in r.data
        register(client, "dup@example.com")
        client.post("/logout")
        r = register(client, "dup@example.com")
        assert b"already exists" in r.data

    def test_csrf_enforced(self, tmp_path):
        app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "c.db"), "UPLOAD_FOLDER": str(tmp_path / "u"), "CSRF_ENABLED": True})
        c = app.test_client()
        r = c.post("/register", data={"name": "A", "email": "a@b.com", "password": "password123", "confirm": "password123"})
        assert r.status_code in (400, 302)
        assert db_rows(app, "SELECT COUNT(*) FROM users")[0][0] == 0
        c.get("/login")
        with c.session_transaction() as s:
            token = s["csrf"]
        c.post("/register", data={"name": "A", "email": "a@b.com", "password": "password123", "confirm": "password123", "csrf_token": token})
        assert db_rows(app, "SELECT COUNT(*) FROM users")[0][0] == 1

    def test_all_pages_load(self, user):
        for path in ["/dashboard", "/tasks", "/attendance", "/planner", "/expenses", "/reminders", "/learnmate", "/learnmate/pdf",
                     "/learnmate/notes", "/learnmate/quiz", "/learnmate/chat", "/learnmate/progress", "/settings", "/my-day", "/academics", "/profile"]:
            r = user.get(path)
            assert r.status_code == 200, path
            assert b"sidebar" in r.data


class TestTasks:
    def add(self, client, title="Write report", deadline=TOMORROW, priority="high", subject="DBMS"):
        return client.post("/tasks/add", data={"title": title, "subject": subject, "description": "d", "deadline": deadline, "priority": priority}, follow_redirects=True)

    def test_crud_and_status(self, user, app):
        assert b"Task added" in self.add(user).data
        task_id = db_rows(app, "SELECT id FROM assignments")[0][0]
        user.post(f"/tasks/{task_id}/edit", data={"title": "Updated", "subject": "ADA", "description": "", "deadline": TODAY, "priority": "low"})
        row = db_rows(app, "SELECT * FROM assignments")[0]
        assert (row["title"], row["priority"], row["subject"]) == ("Updated", "low", "ADA")
        user.post(f"/tasks/{task_id}/toggle")
        assert db_rows(app, "SELECT status FROM assignments")[0][0] == "completed"
        user.post(f"/tasks/{task_id}/delete")
        assert db_rows(app, "SELECT COUNT(*) FROM assignments")[0][0] == 0

    def test_validation(self, user, app):
        r = self.add(user, title="", deadline=TOMORROW)
        assert b"Title is required" in r.data
        r = self.add(user, deadline="not-a-date")
        assert b"valid date" in r.data
        r = self.add(user, priority="urgent")
        assert b"Priority must be" in r.data
        assert db_rows(app, "SELECT COUNT(*) FROM assignments")[0][0] == 0

    def test_filters_and_overdue(self, user, app):
        self.add(user, "Old", YESTERDAY, "low", "Maths")
        self.add(user, "Soon", TOMORROW, "high", "DBMS")
        with app.app_context():
            uid = db_rows_uid(app)
            titles = lambda **kw: [t["title"] for t in student_service.list_tasks(uid, **kw)]
            assert titles(status="overdue") == ["Old"]
            assert titles(priority="high") == ["Soon"]
            assert titles(subject="Maths") == ["Old"]
            assert titles(search="soo") == ["Soon"]
            assert titles(status="pending") == ["Old", "Soon"]
            assert student_service.task_counts(uid)["overdue"] == 1
        page = user.get("/tasks?status=overdue").data
        assert b"overdue by 1 day" in page
        assert user.get("/tasks?priority=bogus").status_code == 200

    def test_cannot_touch_another_students_task(self, client, app):
        register(client, "one@example.com")
        self.add(client, "Private")
        task_id = db_rows(app, "SELECT id FROM assignments")[0][0]
        client.post("/logout")
        register(client, "two@example.com", "Other")
        assert client.post(f"/tasks/{task_id}/delete").status_code == 404
        assert client.post(f"/tasks/{task_id}/toggle").status_code == 404
        assert b"Private" not in client.get("/tasks").data
        assert db_rows(app, "SELECT COUNT(*) FROM assignments")[0][0] == 1

    def test_ai_advice_validated(self, user, fake):
        assert user.post("/api/ai/tasks-advice").status_code == 502
        self.add(user)
        fake.handler = lambda p, s, j: json.dumps({"summary": "s", "do_first": {"id": 1, "title": "Write report", "reason": "closest"},
                                                    "urgent": ["Write report"], "schedule": [{"time": "4 PM", "task": "Write report", "note": "n"}], "warnings": []})
        data = user.post("/api/ai/tasks-advice").get_json()
        assert data["ok"] and data["data"]["do_first"]["title"] == "Write report"
        fake.handler = lambda p, s, j: json.dumps({"summary": "no do_first"})
        assert user.post("/api/ai/tasks-advice").status_code == 502


class TestAttendance:
    def test_math(self):
        s = student_service.attendance_stats(6, 10, 75)
        assert s["percentage"] == 60.0 and s["status"] == "low" and s["needed"] == 6
        assert (6 + 6) / (10 + 6) >= 0.75 > (6 + 5) / (10 + 5)
        s = student_service.attendance_stats(9, 10, 75)
        assert s["status"] == "safe" and s["can_miss"] == 2
        assert 9 / 12 >= 0.75 > 9 / 13
        assert student_service.attendance_stats(0, 0, 75)["status"] == "none"
        impossible = student_service.attendance_stats(9, 10, 100)
        assert impossible["possible"] is False
        assert student_service.attendance_stats(10, 10, 100)["status"] == "safe"

    def test_flow(self, user, app):
        user.post("/attendance/subjects/add", data={"name": "DBMS", "difficulty": "hard"})
        dup = user.post("/attendance/subjects/add", data={"name": "dbms"}, follow_redirects=True)
        assert b"already have a subject" in dup.data
        sid = db_rows(app, "SELECT id FROM subjects")[0][0]
        user.post("/attendance/mark", data={"subject_id": sid, "status": "attended", "count": 6, "record_date": TODAY})
        user.post("/attendance/mark", data={"subject_id": sid, "status": "missed", "count": 4, "record_date": TODAY})
        page = user.get("/attendance").data
        assert b"60.0%" in page and b"Attend the next <strong>6</strong>" in page
        user.post("/attendance/target", data={"target": 50})
        assert b"On track" in user.get("/attendance").data
        assert b"must be at most 100" in user.post("/attendance/target", data={"target": 150}, follow_redirects=True).data
        rec = db_rows(app, "SELECT id FROM attendance_records")[0][0]
        user.post(f"/attendance/records/{rec}/delete")
        assert db_rows(app, "SELECT COUNT(*) FROM attendance_records")[0][0] == 1
        user.post(f"/attendance/subjects/{sid}/delete")
        assert db_rows(app, "SELECT COUNT(*) FROM attendance_records")[0][0] == 0


class TestPlanner:
    def make_subjects(self, client, app):
        client.post("/attendance/subjects/add", data={"name": "DBMS", "difficulty": "hard"})
        client.post("/attendance/subjects/add", data={"name": "ADA", "difficulty": "medium"})
        return [r[0] for r in db_rows(app, "SELECT id FROM subjects ORDER BY id")]

    def test_clean_sessions_validation(self):
        raw = {"sessions": [
            {"date": TODAY, "start": "09:00", "duration_min": 60, "subject": "dbms", "topic": "ER", "type": "study"},
            {"date": TODAY, "start": "09:30", "duration_min": 60, "subject": "ADA", "topic": "Sorting", "type": "study"},
            {"date": TODAY, "start": "10:30", "duration_min": 15, "subject": "x", "type": "break"},
            {"date": "1999-01-01", "start": "09:00", "duration_min": 30, "subject": "DBMS", "type": "study"},
            {"date": TODAY, "start": "25:00", "duration_min": 30, "subject": "DBMS", "type": "study"},
            {"date": TODAY, "start": "12:00", "duration_min": 30, "subject": "Unknown", "type": "study"},
            {"date": TODAY, "start": "13:00", "duration_min": 600, "subject": "DBMS", "type": "study"},
            "junk",
        ]}
        out = planner_service.clean_sessions(raw, TODAY, TODAY, ["DBMS", "ADA"], 3)
        assert [s["subject"] for s in out] == ["DBMS", "ADA", "Break"]
        assert out[0]["subject"] == "DBMS"
        assert out[1]["start"] == "10:00"
        with pytest.raises(AIError):
            planner_service.clean_sessions({"sessions": []}, TODAY, TODAY, ["DBMS"], 3)
        with pytest.raises(AIError):
            planner_service.clean_sessions("nonsense", TODAY, TODAY, ["DBMS"], 3)

    def test_daily_cap(self):
        raw = {"sessions": [{"date": TODAY, "start": f"{8 + i * 2:02d}:00", "duration_min": 90, "subject": "DBMS", "type": "study"} for i in range(5)]}
        out = planner_service.clean_sessions(raw, TODAY, TODAY, ["DBMS"], 3)
        assert sum(s["duration_min"] for s in out) <= 3 * 60 * 1.15

    def test_generate_edit_complete_and_progress(self, user, app, fake):
        ids = self.make_subjects(user, app)
        user.post("/planner/exams/add", data={"subject": "DBMS", "exam_date": (date.today() + timedelta(days=5)).isoformat()})
        fake.handler = lambda p, s, j: json.dumps({"summary": "Plan", "goals": ["Finish ER"], "sessions": [
            {"date": TODAY, "start": "09:00", "duration_min": 50, "subject": "DBMS", "topic": "ER diagrams", "type": "study"},
            {"date": TODAY, "start": "09:50", "duration_min": 10, "subject": "Break", "topic": "", "type": "break"},
            {"date": TOMORROW, "start": "10:00", "duration_min": 45, "subject": "ADA", "topic": "Sorting", "type": "revision"}]})
        body = {"subjects": [{"id": ids[0], "topics": "ER, Normalization"}, {"id": ids[1], "topics": ""}], "hours": 3, "days": 7, "start_date": TODAY, "note": ""}
        res = user.post("/api/planner/generate", json=body).get_json()
        assert res["ok"] and res["data"]["sessions"] == 3
        prompt = fake.calls[-1]["messages"][-1]["content"]
        assert "DBMS" in prompt and "ER, Normalization" in prompt and "hard" in prompt and "exam on" in prompt
        assert b"ER diagrams" in user.get("/planner?range=today").data
        sid = db_rows(app, "SELECT id FROM study_sessions WHERE subject='DBMS'")[0][0]
        user.post(f"/planner/sessions/{sid}/edit", data={"session_date": TODAY, "start_time": "11:00", "duration_min": 40, "subject": "DBMS", "topic": "Edited", "kind": "study"})
        assert db_rows(app, "SELECT start_time, topic FROM study_sessions WHERE id=?", (sid,))[0][:] == ("11:00", "Edited")
        user.post(f"/planner/sessions/{sid}/toggle")
        assert db_rows(app, "SELECT completed FROM study_sessions WHERE id=?", (sid,))[0][0] == 1
        assert db_rows(app, "SELECT COUNT(*) FROM activity_log WHERE kind='session_done'")[0][0] == 1
        user.post("/planner/sessions/add", data={"session_date": TODAY, "start_time": "15:00", "duration_min": 30, "subject": "Maths", "topic": "", "kind": "study"})
        assert db_rows(app, "SELECT COUNT(*) FROM study_sessions")[0][0] == 4

    def test_generate_rejects_bad_input(self, user, app, fake):
        assert user.post("/api/planner/generate", json={"subjects": [], "hours": 3, "days": 7}).status_code == 400
        ids = self.make_subjects(user, app)
        assert user.post("/api/planner/generate", json={"subjects": [{"id": ids[0]}], "hours": 99, "days": 7}).status_code == 400
        assert user.post("/api/planner/generate", json={"subjects": [{"id": 9999}], "hours": 3, "days": 7}).status_code == 404
        assert fake.calls == []

    def test_ai_failure_keeps_data(self, user, app, fake):
        ids = self.make_subjects(user, app)
        fake.fail = True
        r = user.post("/api/planner/generate", json={"subjects": [{"id": ids[0]}], "hours": 3, "days": 7})
        assert r.status_code == 502 and "quota" in r.get_json()["error"]
        assert db_rows(app, "SELECT COUNT(*) FROM study_plans")[0][0] == 0
        assert db_rows(app, "SELECT COUNT(*) FROM subjects")[0][0] == 2

    def test_reorganize_missed(self, user, app, fake):
        user.post("/planner/sessions/add", data={"session_date": YESTERDAY, "start_time": "09:00", "duration_min": 60, "subject": "DBMS", "topic": "Old", "kind": "study"})
        mid = db_rows(app, "SELECT id FROM study_sessions")[0][0]
        fake.handler = lambda p, s, j: json.dumps({"moves": [{"id": mid, "date": TOMORROW, "start": "08:00"}, {"id": 9999, "date": TOMORROW, "start": "08:00"}]})
        res = user.post("/api/planner/reorganize", json={"hours": 3}).get_json()
        assert res["ok"] and res["data"]["moved"] == 1
        row = db_rows(app, "SELECT session_date, start_time FROM study_sessions WHERE id=?", (mid,))[0]
        assert tuple(row) == (TOMORROW, "08:00")
        assert user.post("/api/planner/reorganize", json={"hours": 3}).status_code == 400


class TestExpenses:
    def test_flow_and_summary(self, user, app):
        user.post("/expenses/budget", data={"budget": 1000})
        for amount, cat in [(300, "food"), (200, "Transport"), (350, "Books")]:
            user.post("/expenses/add", data={"amount": amount, "category": cat, "description": "x", "expense_date": TODAY})
        page = user.get("/expenses").data
        assert b"85.0%" in page and b"used 85.0%" not in page
        assert b"Careful" in page
        user.post("/expenses/add", data={"amount": 200, "category": "Shopping", "expense_date": TODAY})
        assert b"over budget by" in user.get("/expenses").data
        assert db_rows(app, "SELECT category FROM expenses ORDER BY id")[0][0] == "Food"
        eid = db_rows(app, "SELECT id FROM expenses")[0][0]
        user.post(f"/expenses/{eid}/edit", data={"amount": 100, "category": "Others", "description": "e", "expense_date": TODAY})
        assert db_rows(app, "SELECT amount FROM expenses WHERE id=?", (eid,))[0][0] == 100
        user.post(f"/expenses/{eid}/delete")
        assert db_rows(app, "SELECT COUNT(*) FROM expenses")[0][0] == 3
        assert b"Books" in user.get("/expenses?category=Books").data

    def test_validation(self, user, app):
        for bad in [{"amount": "-5"}, {"amount": "abc"}, {"amount": "0"}, {"amount": "10", "category": "Gambling"}]:
            data = {"amount": "10", "category": "Food", "expense_date": TODAY, **bad}
            user.post("/expenses/add", data=data)
        assert db_rows(app, "SELECT COUNT(*) FROM expenses")[0][0] == 0
        assert user.get("/expenses?month=garbage", follow_redirects=True).status_code == 200

    def test_ai_insights(self, user, fake):
        assert user.post("/api/ai/expenses-advice", json={}).status_code == 502
        user.post("/expenses/add", data={"amount": 500, "category": "Food", "description": "Pizza", "expense_date": TODAY})
        fake.handler = lambda p, s, j: json.dumps({"summary": "Food heavy", "unnecessary": ["Pizza"], "tips": ["Cook"], "warning": ""})
        data = user.post("/api/ai/expenses-advice", json={}).get_json()["data"]
        assert data["tips"] == ["Cook"]
        assert "Pizza" in fake.calls[-1]["messages"][-1]["content"]


class TestReminders:
    def test_flow_and_due(self, user, app):
        past = (date.today() - timedelta(days=1)).isoformat() + "T09:00"
        future = (date.today() + timedelta(days=2)).isoformat() + "T09:00"
        user.post("/reminders/add", data={"title": "Past one", "category": "exam", "remind_at": past, "notes": ""})
        user.post("/reminders/add", data={"title": "Future one", "category": "study", "remind_at": future, "notes": "n"})
        due = user.get("/api/reminders/due").get_json()
        assert due["count"] == 1 and due["reminders"][0]["title"] == "Past one"
        rid = db_rows(app, "SELECT id FROM reminders WHERE title='Past one'")[0][0]
        user.post(f"/reminders/{rid}/toggle")
        assert user.get("/api/reminders/due").get_json()["count"] == 0
        assert b"Past one" in user.get("/reminders?show=completed").data
        assert b"Past one" not in user.get("/reminders").data
        user.post(f"/reminders/{rid}/edit", data={"title": "Renamed", "category": "event", "remind_at": future, "notes": ""})
        assert db_rows(app, "SELECT title FROM reminders WHERE id=?", (rid,))[0][0] == "Renamed"
        user.post(f"/reminders/{rid}/delete")
        assert db_rows(app, "SELECT COUNT(*) FROM reminders")[0][0] == 1
        assert b"valid date and time" in user.post("/reminders/add", data={"title": "x", "category": "exam", "remind_at": "bad"}, follow_redirects=True).data


class TestPDF:
    def test_upload_extract_and_list(self, user, app):
        r = upload(user, make_pdf())
        assert b"Uploaded notes.pdf" in r.data
        doc = db_rows(app, "SELECT * FROM documents")[0]
        assert "Photosynthesis" in doc["text"] and doc["pages"] == 1
        info = user.get(f"/api/documents/{doc['id']}").get_json()
        assert info["name"] == "notes.pdf" and "Photosynthesis" in info["preview"]
        assert b"notes.pdf" in user.get("/learnmate/pdf").data

    def test_rejects_bad_files(self, user, app):
        assert b"Only PDF files" in upload(user, b"hello", "x.txt").data
        assert b"not a valid PDF" in upload(user, b"just text", "fake.pdf").data
        assert b"scanned or image-only" in upload(user, blank_pdf(), "scan.pdf").data
        assert b"could not be read" in upload(user, b"%PDF-1.4 garbage garbage", "bad.pdf").data
        assert db_rows(app, "SELECT COUNT(*) FROM documents")[0][0] == 0
        import os
        assert not os.listdir(app.config["UPLOAD_FOLDER"])

    def test_size_limit(self, user, app):
        app.config["MAX_UPLOAD_MB"] = 0.0001
        assert b"larger than" in upload(user, make_pdf()).data

    def test_delete_and_isolation(self, client, app):
        register(client, "p1@example.com")
        upload(client, make_pdf())
        doc_id = db_rows(app, "SELECT id FROM documents")[0][0]
        client.post("/logout")
        register(client, "p2@example.com", "Other")
        assert client.get(f"/api/documents/{doc_id}").status_code == 404
        assert client.post(f"/learnmate/pdf/{doc_id}/delete").status_code == 404
        client.post("/logout")
        client.post("/login", data={"email": "p1@example.com", "password": "password123"})
        client.post(f"/learnmate/pdf/{doc_id}/delete")
        assert db_rows(app, "SELECT COUNT(*) FROM documents")[0][0] == 0


NOTE_MD = "# Photosynthesis\n\n## Definition\n- **Photosynthesis** converts light into energy.\n\n## Summary\nPlants make food. Unicode: café → ok"


class TestNotes:
    def test_generate_regenerate_download(self, user, app, fake):
        upload(user, make_pdf())
        doc_id = db_rows(app, "SELECT id FROM documents")[0][0]
        fake.handler = lambda p, s, j: NOTE_MD
        res = user.post("/api/notes/generate", json={"document_id": doc_id, "style": "exam"}).get_json()
        assert res["ok"] and res["style_label"] == "Exam-Oriented Notes"
        prompt = fake.calls[-1]["messages"][-1]["content"]
        assert "ONLY information found in the SOURCE" in prompt and "Photosynthesis converts" in prompt
        nid = res["id"]
        res2 = user.post(f"/api/notes/{nid}/regenerate", json={"style": "qa"}).get_json()
        assert res2["style"] == "qa" and res2["id"] != nid
        pdf = user.get(f"/learnmate/notes/{nid}/download")
        assert pdf.status_code == 200 and pdf.data.startswith(b"%PDF") and pdf.mimetype == "application/pdf"
        assert user.get(f"/api/notes/{nid}").get_json()["content"] == NOTE_MD
        assert b"notes.pdf" in user.get("/learnmate/notes").data
        user.post(f"/learnmate/notes/{nid}/delete")
        assert db_rows(app, "SELECT COUNT(*) FROM notes")[0][0] == 1

    def test_manual_topic_and_validation(self, user, fake):
        fake.handler = lambda p, s, j: NOTE_MD
        r = user.post("/api/notes/generate", json={"text": "Normalization in DBMS", "style": "short"}).get_json()
        assert r["ok"]
        assert "standard textbook knowledge" in fake.calls[-1]["messages"][-1]["content"]
        assert user.post("/api/notes/generate", json={"text": "x", "style": "short"}).status_code == 400
        assert user.post("/api/notes/generate", json={"text": "topic here", "style": "weird"}).status_code == 400
        assert user.post("/api/notes/generate", json={"style": "short"}).status_code == 400
        r = user.post(f"/api/notes/{r['id']}/regenerate", json={"style": "detailed"}).get_json()
        assert r["ok"]

    def test_ai_failure_and_short_output(self, user, app, fake):
        fake.fail = True
        r = user.post("/api/notes/generate", json={"text": "Normalization", "style": "short"})
        assert r.status_code == 502 and not r.get_json()["ok"]
        fake.fail = False
        fake.handler = lambda p, s, j: "tiny"
        assert user.post("/api/notes/generate", json={"text": "Normalization", "style": "short"}).status_code == 502
        assert db_rows(app, "SELECT COUNT(*) FROM notes")[0][0] == 0

    def test_pdf_render_helper(self):
        from services.notes_service import notes_to_pdf
        out = notes_to_pdf("Title <&>", "# H\n1. one\n- **b** `c` <tag>\n> quote\n---\n| a |")
        assert out.read(4) == b"%PDF"


QUIZ = {"title": "Python Quiz", "questions": [
    {"question": "Q1?", "options": ["a", "b", "c", "d"], "correct_index": 1, "explanation": "because b", "topic": "Lists"},
    {"question": "Q2?", "options": ["a", "b", "c", "d"], "correct_index": 2, "explanation": "because c", "topic": "Lists"},
    {"question": "Q3?", "options": ["a", "b", "c", "d"], "correct_index": 0, "explanation": "because a", "topic": "Loops"},
    {"question": "bad", "options": ["a", "a", "c", "d"], "correct_index": 0, "explanation": "dup options", "topic": "X"},
    {"question": "bad2", "options": ["a", "b", "c", "d"], "correct_index": 7, "explanation": "range", "topic": "X"},
]}


class TestQuiz:
    def generate(self, user, fake, **extra):
        fake.handler = lambda p, s, j: json.dumps(QUIZ)
        return user.post("/api/quiz/generate", json={"topic": "Python", "count": 5, "difficulty": "medium", **extra})

    def test_validation_drops_bad_questions(self):
        assert len(quiz_service.validate_quiz(QUIZ, 10)["questions"]) == 3
        with pytest.raises(AIError):
            quiz_service.validate_quiz({"questions": []}, 5)
        with pytest.raises(AIError):
            quiz_service.validate_quiz("x", 5)

    def test_generate_take_score_history(self, user, app, fake):
        res = self.generate(user, fake).get_json()
        assert res["ok"] and res["count"] == 3 and res["short"] is True
        qid = res["id"]
        shown = user.get(f"/api/quiz/{qid}").get_json()
        assert len(shown["questions"]) == 3
        assert "correct_index" not in json.dumps(shown) and "explanation" not in json.dumps(shown)
        out = user.post(f"/api/quiz/{qid}/submit", json={"answers": [1, 0, None]}).get_json()
        assert out["score"] == 1 and out["total"] == 3 and out["percent"] == 33
        assert out["revise"] == ["Lists", "Loops"]
        assert out["results"][1]["is_correct"] is False and out["results"][1]["explanation"] == "because c"
        user.post(f"/api/quiz/{qid}/submit", json={"answers": [1, 2, 0]})
        page = user.get("/learnmate/progress").data
        assert b"Python Quiz" in page and b"Lists" in page
        attempt = db_rows(app, "SELECT id FROM quiz_attempts ORDER BY id")[0][0]
        review = user.get(f"/api/attempts/{attempt}").get_json()
        assert review["score"] == 1 and len(review["results"]) == 3
        assert db_rows(app, "SELECT COUNT(*) FROM activity_log WHERE kind='quiz_taken'")[0][0] == 2

    def test_submit_validation(self, user, fake):
        qid = self.generate(user, fake).get_json()["id"]
        assert user.post(f"/api/quiz/{qid}/submit", json={"answers": [1]}).status_code == 400
        assert user.post(f"/api/quiz/{qid}/submit", json={"answers": [1, 2, 9]}).status_code == 400
        assert user.post(f"/api/quiz/{qid}/submit", json={"answers": "abc"}).status_code == 400
        assert user.post(f"/api/quiz/{qid}/submit", json={"answers": [True, 1, 1]}).status_code == 400

    def test_weak_topics(self, user, app, fake):
        qid = self.generate(user, fake).get_json()["id"]
        user.post(f"/api/quiz/{qid}/submit", json={"answers": [0, 0, 0]})
        with app.app_context():
            from database.db import query
            uid = query("SELECT id FROM users", one=True)["id"]
            stats = student_service.learning_stats(uid)
        weak = {t["topic"]: t["accuracy"] for t in stats["weak_topics"]}
        assert weak == {"Lists": 0}
        assert stats["average"] == 33

    def test_from_document_and_errors(self, user, app, fake):
        upload(user, make_pdf())
        doc_id = db_rows(app, "SELECT id FROM documents")[0][0]
        self.generate(user, fake, document_id=doc_id)
        prompt = fake.calls[-1]["messages"][-1]["content"]
        assert "strictly on the SOURCE" in prompt
        assert user.post("/api/quiz/generate", json={"topic": "x", "count": 5}).status_code == 400
        assert user.post("/api/quiz/generate", json={"topic": "Python", "count": 99}).status_code == 400
        assert user.post("/api/quiz/generate", json={"topic": "Python", "count": 5, "difficulty": "insane"}).status_code == 400
        fake.fail = True
        assert user.post("/api/quiz/generate", json={"topic": "Python", "count": 5}).status_code == 502
        fake.fail = False
        fake.handler = lambda p, s, j: "this is not json at all"
        assert user.post("/api/quiz/generate", json={"topic": "Python", "count": 5}).status_code == 502

    def test_isolation(self, client, app, fake):
        register(client, "q1@example.com")
        qid = self.generate(client, fake).get_json()["id"]
        client.post("/logout")
        register(client, "q2@example.com", "Other")
        assert client.get(f"/api/quiz/{qid}").status_code == 404
        assert client.post(f"/api/quiz/{qid}/submit", json={"answers": [0, 0, 0]}).status_code == 404


class TestChat:
    def test_source_labels_and_history(self, user, app, fake):
        upload(user, make_pdf())
        doc_id = db_rows(app, "SELECT id FROM documents")[0][0]
        res = user.post("/api/chat", json={"message": "What is photosynthesis?", "document_id": doc_id}).get_json()
        assert res["source"] == "From your document" and not res["reply"].startswith("[SOURCE")
        assert "Photosynthesis converts" in fake.calls[-1]["system"]
        fake.handler = lambda p, s, j: "[SOURCE: GENERAL]\nGeneral answer."
        res = user.post("/api/chat", json={"message": "Not in doc?", "document_id": doc_id}).get_json()
        assert res["source"] == "General AI knowledge"
        hist = user.get(f"/api/chat/history?document_id={doc_id}").get_json()["messages"]
        assert [m["role"] for m in hist] == ["user", "assistant", "user", "assistant"]
        assert len(fake.calls[-1]["messages"]) == 3
        assert user.get("/api/chat/history").get_json()["messages"] == []
        user.post("/api/chat/clear", json={"document_id": doc_id})
        assert user.get(f"/api/chat/history?document_id={doc_id}").get_json()["messages"] == []

    def test_no_document_is_always_general(self, user, fake):
        fake.handler = lambda p, s, j: "[SOURCE: DOCUMENT]\nPretending."
        res = user.post("/api/chat", json={"message": "Explain recursion"}).get_json()
        assert res["source"] == "General AI knowledge"
        assert "No document is selected" in fake.calls[-1]["system"]

    def test_errors_do_not_save_messages(self, user, app, fake):
        fake.fail = True
        r = user.post("/api/chat", json={"message": "Hi"})
        assert r.status_code == 502
        assert db_rows(app, "SELECT COUNT(*) FROM chat_messages")[0][0] == 0
        assert user.post("/api/chat", json={"message": "  "}).status_code == 400
        assert user.post("/api/chat", json={"message": "x", "document_id": 999}).status_code == 404


class TestAssistant:
    def seed(self, user, app):
        TestTasks().add(user, "Submit DBMS record", TOMORROW, "high", "DBMS")
        user.post("/attendance/subjects/add", data={"name": "ADA", "difficulty": "hard"})
        sid = db_rows(app, "SELECT id FROM subjects")[0][0]
        user.post("/attendance/mark", data={"subject_id": sid, "status": "attended", "count": 6, "record_date": TODAY})
        user.post("/attendance/mark", data={"subject_id": sid, "status": "missed", "count": 4, "record_date": TODAY})
        user.post("/expenses/budget", data={"budget": 1000})
        user.post("/expenses/add", data={"amount": 1234, "category": "Shopping", "description": "Shoes", "expense_date": TODAY})

    def test_uses_real_data(self, user, app, fake):
        self.seed(user, app)
        fake.handler = lambda p, s, j: "ok"
        res = user.post("/api/assistant", json={"message": "How is my attendance?"}).get_json()
        assert res["ok"] and res["reply"] == "ok"
        system = fake.calls[-1]["system"]
        assert "Submit DBMS record" in system
        assert "ADA: 60.0% (6/10) BELOW target, needs 6 consecutive classes" in system
        assert "spent 1234.00 of 1000.00" in system
        hist = user.get("/api/assistant/history").get_json()["messages"]
        assert len(hist) == 2
        user.post("/api/assistant/clear")
        assert user.get("/api/assistant/history").get_json()["messages"] == []

    def test_quiz_intent_creates_real_quiz(self, user, app, fake):
        fake.handler = lambda p, s, j: json.dumps(QUIZ)
        res = user.post("/api/assistant", json={"message": "Generate a quiz about Python"}).get_json()
        assert res["action"]["url"].startswith("/learnmate/quiz?quiz=")
        assert db_rows(app, "SELECT COUNT(*) FROM quizzes")[0][0] == 1
        ask = user.post("/api/assistant", json={"message": "make me a quiz"}).get_json()
        assert "Which topic" in ask["reply"]

    def test_plan_intent(self, user, app, fake):
        res = user.post("/api/assistant", json={"message": "Create a study plan for this week"}).get_json()
        assert "subjects first" in res["reply"]
        user.post("/attendance/subjects/add", data={"name": "ADA", "difficulty": "hard"})
        fake.handler = lambda p, s, j: json.dumps({"summary": "s", "goals": [], "sessions": [{"date": TODAY, "start": "09:00", "duration_min": 45, "subject": "ADA", "topic": "t", "type": "study"}]})
        res = user.post("/api/assistant", json={"message": "Create a study plan for this week"}).get_json()
        assert res["action"]["url"] == "/planner"
        assert db_rows(app, "SELECT COUNT(*) FROM study_sessions")[0][0] == 1

    def test_pdf_question_includes_document(self, user, app, fake):
        upload(user, make_pdf())
        fake.handler = lambda p, s, j: "explained"
        user.post("/api/assistant", json={"message": "Explain this uploaded PDF"})
        assert "Photosynthesis converts" in fake.calls[-1]["system"]

    def test_recommendations_cached(self, user, fake):
        fake.handler = lambda p, s, j: json.dumps({"recommendations": ["Do A", "Do B"]})
        assert user.get("/api/ai/recommendations").get_json()["data"] == ["Do A", "Do B"]
        n = len(fake.calls)
        user.get("/api/ai/recommendations")
        assert len(fake.calls) == n
        user.get("/api/ai/recommendations?refresh=1")
        assert len(fake.calls) == n + 1
        fake.handler = lambda p, s, j: json.dumps({"recommendations": []})
        assert user.get("/api/ai/recommendations?refresh=1").status_code == 502


class TestSettingsAndAI:
    def test_profile_and_password(self, user, app):
        user.post("/settings/profile", data={"name": "New Name", "college": "VTU", "course": "CSE", "semester": "5", "attendance_target": 80, "monthly_budget": 3000})
        p = db_rows(app, "SELECT * FROM profiles")[0]
        assert p["attendance_target"] == 80 and p["monthly_budget"] == 3000
        assert b"New Name" in user.get("/settings").data
        assert b"incorrect" in user.post("/settings/password", data={"current": "nope", "new": "newpassword1", "confirm": "newpassword1"}, follow_redirects=True).data
        user.post("/settings/password", data={"current": "password123", "new": "newpassword1", "confirm": "newpassword1"})
        user.post("/logout")
        assert user.post("/login", data={"email": "a@example.com", "password": "newpassword1"}).status_code == 302

    def test_missing_key_error(self, user, monkeypatch):
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        r = user.post("/api/chat", json={"message": "hello"})
        assert r.status_code == 502 and "No AI API key" in r.get_json()["error"]
        assert b"No AI API key found" in user.get("/dashboard").data

    def test_placeholder_key_ignored(self, monkeypatch):
        monkeypatch.setenv("GEMINI_API_KEY", "your_gemini_api_key_here")
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        assert ai_service.available_providers() == []

    def test_gemini_request_shape_and_errors(self, monkeypatch):
        monkeypatch.setenv("GEMINI_API_KEY", "real-key")
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        seen = {}

        class Resp:
            def __init__(self, code, body):
                self.status_code, self._b, self.text = code, body, str(body)

            def json(self):
                return self._b

        def ok_post(url, headers=None, json=None, timeout=None):
            seen.update(url=url, headers=headers, payload=json)
            return Resp(200, {"candidates": [{"content": {"parts": [{"text": '```json\n{"a": 1}\n```'}]}}]})

        monkeypatch.setattr(ai_service.requests, "post", ok_post)
        assert ai_service.generate_json("hi", "sys") == {"a": 1}
        assert seen["headers"]["x-goog-api-key"] == "real-key" and "key=" not in seen["url"]
        assert seen["payload"]["generationConfig"]["responseMimeType"] == "application/json"
        monkeypatch.setattr(ai_service.requests, "post", lambda *a, **k: Resp(403, {"error": {"message": "bad"}}))
        with pytest.raises(AIError, match="rejected the API key"):
            ai_service.generate_text("x")
        monkeypatch.setattr(ai_service.requests, "post", lambda *a, **k: Resp(200, {"candidates": []}))
        with pytest.raises(AIError, match="declined"):
            ai_service.generate_text("x")
        monkeypatch.setattr(ai_service.time, "sleep", lambda s: None)
        monkeypatch.setattr(ai_service.requests, "post", lambda *a, **k: Resp(429, {"error": {"message": "quota"}}))
        with pytest.raises(AIError, match="rate limit"):
            ai_service.generate_text("x")

    def test_network_failure_message(self, monkeypatch):
        monkeypatch.setenv("GEMINI_API_KEY", "real-key")
        monkeypatch.setattr(ai_service.time, "sleep", lambda s: None)

        def boom(*a, **k):
            raise ai_service.requests.ConnectionError()

        monkeypatch.setattr(ai_service.requests, "post", boom)
        with pytest.raises(AIError, match="internet connection"):
            ai_service.generate_text("x")

    def test_groq_path(self, monkeypatch):
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        monkeypatch.setenv("GROQ_API_KEY", "gk")

        class Resp:
            status_code = 200

            def json(self):
                return {"choices": [{"message": {"content": "hello"}}]}

        captured = {}
        monkeypatch.setattr(ai_service.requests, "post", lambda url, headers=None, json=None, timeout=None: captured.update(url=url, h=headers) or Resp())
        assert ai_service.generate_text("x") == "hello"
        assert "groq.com" in captured["url"] and captured["h"]["Authorization"] == "Bearer gk"

    def test_extract_json_variants(self):
        assert ai_service.extract_json('Here you go: {"a": [1, 2]} thanks') == {"a": [1, 2]}
        assert ai_service.extract_json("[1, 2]") == [1, 2]
        with pytest.raises(ValueError):
            ai_service.extract_json("nothing")

    def test_html_is_escaped_not_executed(self, user):
        TestTasks().add(user, "<script>alert(1)</script>")
        assert b"<script>alert(1)</script>" not in user.get("/tasks").data

    def test_dashboard_with_data(self, user, app, fake):
        TestAssistant().seed(user, app)
        page = user.get("/dashboard").data
        assert b"Submit DBMS record" in page and b"AI Daily Recommendations" in page

    def test_404_pages(self, user):
        assert user.get("/nope").status_code == 404
        assert user.get("/api/nope").get_json()["ok"] is False


class TestGamification:
    def test_new_user_has_empty_streak_and_no_badges(self, user, app):
        from services import gamification_service as gs
        uid = db_rows_uid(app)
        with app.app_context():
            assert gs.streaks(uid)["current"] == 0
            assert not any(b["earned"] for b in gs.badges(uid))

    def test_completing_task_earns_badge_streak_and_cheer(self, user, app):
        from services import gamification_service as gs
        user.post("/tasks/add", data={"title": "Lab record", "subject": "DBMS", "deadline": TOMORROW, "priority": "high"})
        tid = db_rows(app, "SELECT id FROM assignments")[0]["id"]
        r = user.post(f"/tasks/{tid}/toggle", data={"next": "/my-day"}, follow_redirects=True)
        assert r.status_code == 200
        assert b"Task completed" in r.data
        uid = db_rows_uid(app)
        with app.app_context():
            assert gs.streaks(uid)["current"] >= 1
            assert next(b for b in gs.badges(uid) if b["id"] == "first_task")["earned"]

    def test_dashboard_and_profile_show_real_data(self, user):
        user.post("/tasks/add", data={"title": "Read chapter", "subject": "ADA", "deadline": TOMORROW, "priority": "low"})
        d = user.get("/dashboard")
        assert b"Read chapter" in d.data and b"Your academic life, organized in one place." in d.data
        p = user.get("/profile")
        assert b"badges earned" in p.data and b"day streak" in p.data

    def test_my_day_and_academics_empty_states(self, user):
        assert b"Nothing due today" in user.get("/my-day").data
        assert b"No subjects yet" in user.get("/academics").data

    def test_art_renders_and_unknown_is_empty(self):
        import illustrations
        assert "<svg" in str(illustrations.art("student", "lg"))
        assert str(illustrations.art("nope")) == ""

    def test_new_pages_require_login(self, client):
        for path in ["/my-day", "/academics", "/profile"]:
            assert client.get(path).status_code in (302, 401)


class TestRedesign:
    def test_mascot_and_subject_art(self):
        import illustrations
        for mood in ("happy", "think", "cheer", "sleep"):
            assert "<svg" in str(illustrations.pip(mood))
        assert "<svg" in str(illustrations.pip("bogus"))
        assert str(illustrations.subject_art("DBMS")) != str(illustrations.subject_art("History"))

    def test_dock_navigation_and_subnav(self, user):
        html = user.get("/tasks").get_data(as_text=True)
        assert html.count('class="dk') >= 5
        assert "subnav" in html and "Daily Planner" in html

    def test_attendance_calendar_gets_real_records(self, user):
        user.post("/attendance/subjects/add", data={"name": "DBMS", "difficulty": "easy"})
        html = user.get("/attendance").get_data(as_text=True)
        assert "calGrid" in html

    def test_progress_page_shows_sticker_book(self, user):
        assert b"sticker book" in user.get("/learnmate/progress").data


class TestThemes:
    def test_palette_switcher_and_doodles_render(self, user):
        html = user.get("/dashboard").get_data(as_text=True)
        assert 'id="themeBtn"' in html and 'data-theme' in html and 'class="doodles"' in html

    def test_art_follows_theme_variables(self):
        import illustrations
        svg = str(illustrations.pip("happy"))
        assert "var(--lav-d)" in svg and "var(--ink)" in svg
