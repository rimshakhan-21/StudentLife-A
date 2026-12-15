# StudentLife AI - Your Smart Student Companion

> Manage Your Student Life. Learn Smarter. Achieve More.

StudentLife AI is a Flask web application that combines two products in one dashboard:

1. **StudentLife** - smart student management (tasks, attendance, study planner, expenses, reminders).
2. **LearnMate AI** - a personal learning assistant (PDF analyzer, notes, quizzes, study chat, progress tracking).

A central AI assistant (the floating button on every page) reads the student's real data from the database before it answers.

## Objectives

- Bring assignments, attendance, study plans, expenses and learning material into one place.
- Use AI to analyse the student's own data and give specific, actionable advice.
- Turn uploaded PDFs into notes, quizzes and answers.
- Stay simple enough to install, demonstrate and explain in a college mini-project review.

## Features

| Module | What it does |
|---|---|
| Tasks & Assignments | Add/edit/delete/complete tasks, filter by subject, priority, status, search, overdue detection, AI analysis (what to do first, today's schedule, deadline warnings) |
| Attendance | Subjects, present/absent records, per-subject %, progress bars with target marker, chart, "attend N classes in a row to reach target", "you can miss N classes" |
| Study Planner | Subjects + difficulty, topics, exam dates, daily/weekly/two-week AI timetable with revision sessions and breaks, edit sessions, mark done, AI reorganisation of missed sessions |
| Expenses | Categories, monthly budget, remaining budget, category chart, month/category filter, AI spending insights and budget warnings |
| Reminders | Create/edit/delete/complete reminders. In-app pop-ups and a bell badge while the app is open |
| PDF Analyzer | PDF upload with type, signature and size validation, PyMuPDF text extraction, upload history, preview |
| Notes Generator | 5 styles (Detailed, Short, Quick Revision, Exam-Oriented, Q&A), reading view, copy, PDF download, saved history, regenerate in another style |
| Quiz Generator | 3-20 MCQs, easy/medium/difficult, interactive quiz, scoring, explanations, history, weak-topic detection |
| Study Chat | Chat with a selected PDF or general knowledge. Each answer is labelled "From your document", "General AI knowledge" or "Document + general knowledge" |
| Learning Progress | Score history, topic accuracy, weak topics, activity chart, revision suggestions |
| Central Assistant | Answers questions about tasks, attendance, budget, plans and weak topics from real data; can create a quiz or a 7-day study plan from chat |

## Navigation and design

The floating dock has five sections, and each section shows its pages as tabs at the top:

| Section | Pages |
|---|---|
| Home | Dashboard: greeting, daily goals ring, attendance rings, upcoming deadlines, weekly study chart, badges, AI tips |
| My Day | Today's tasks, study sessions and reminders, plus the next 7 days of activities. Tasks, Reminders and Daily Planner live under it |
| Academics | Attendance, exam preparation, study statistics, quiz progress |
| Study Buddy | LearnMate AI hub, PDF Analyzer, Notes, Quizzes, Study Chat |
| My Space | Profile and achievements, Expenses, Settings |

Design: a scrapbook-style student journal. Floating icon dock (bottom bar on phones), sticker cards, notebook-paper pages, and Pip the study owl, drawn as inline SVG in `illustrations.py` (mascot, subject doodles, empty states). Palette: lavender, baby blue, peach, cream, mint. All styling lives in `static/css/style.css`.

## Colour palettes

Click the palette button next to the bell to switch between 7 palettes (Lavender, Ocean, Sunset, Forest, Berry, Sunny, Midnight). Pip and every illustration recolour with the palette. "Surprise me" picks a random one, and the checkbox gives you a new palette every time you open the app. The choice is saved in your browser. To add your own, copy a `[data-theme="..."]` block in `static/css/style.css` and add it to `SL.themes` (and the list in the `<head>` script of `base.html`).

## Streaks and badges

Everything is calculated from data you already have (completed tasks, finished study sessions, quizzes, notes, attendance). Nothing extra is stored and nothing is awarded for just opening the app. A day counts toward the streak when you complete a task, finish a study session, take a quiz, or generate notes or a document summary. Weekly goal: 5 active days.

## Technology stack

- **Frontend:** HTML5, CSS3, JavaScript, Bootstrap 5, Font Awesome, Chart.js
- **Backend:** Python 3.10+, Flask
- **Database:** SQLite (created automatically)
- **AI:** Google Gemini (primary), Groq (optional alternative), called through their REST APIs
- **Libraries:** PyMuPDF (PDF text), ReportLab (PDF downloads), python-dotenv, Werkzeug (password hashing)

## Folder structure

```
studentlife-ai/
    app.py                  Flask app factory and error handlers
    config.py               Settings loaded from .env
    utils.py                Validation helpers, login and CSRF protection
    requirements.txt
    .env.example
    database/db.py          SQLite schema and helpers
    routes/
        auth.py             Register, login, settings
        studentlife.py      Dashboard, tasks, attendance, planner, expenses, reminders
        learnmate.py        PDFs, notes, quizzes, chat, progress, assistant API
    services/
        ai_service.py       Gemini / Groq client, JSON parsing
        student_service.py  Data queries, attendance maths, AI context builder
        planner_service.py  Study plan generation + validation
        pdf_service.py      Upload validation and text extraction
        notes_service.py    Notes prompts and PDF export
        quiz_service.py     Quiz generation, validation, scoring
        assistant_service.py Central assistant, study chat, AI insights
    templates/              16 Jinja pages + base layout
    static/css/style.css    Design system (the six official colours as CSS variables)
    static/js/script.js     Shared JS: markdown renderer, API helper, assistant widget
    uploads/                Uploaded PDFs (git-ignored)
    tests/test_app.py       Automated tests
```

## Installation (Windows PowerShell, VS Code)

1. Open the `studentlife-ai` folder in VS Code (File > Open Folder).
2. Open the integrated terminal (Ctrl + `).
3. Create and activate a virtual environment:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks the script, run this once and activate again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

4. Install the requirements:

```powershell
pip install -r requirements.txt
```

5. Create your `.env` file:

```powershell
Copy-Item .env.example .env
```

6. Add your API key (next section), then run:

```powershell
python app.py
```

7. Open **http://127.0.0.1:5000** in your browser, create an account and start using the app.

## API key configuration

1. Get a free Gemini key at https://aistudio.google.com/apikey.
2. Open `.env` and replace `your_gemini_api_key_here` with the key (no quotes, no spaces).
3. Optional: add a Groq key (https://console.groq.com/keys) as `GROQ_API_KEY`. Set `AI_PROVIDER=groq` or pick the provider in Settings.
4. Restart `python app.py` after editing `.env`.

Keys stay on the server. They are never put in HTML or JavaScript. Without a key, all non-AI features work and AI buttons show a clear error.

## Database

SQLite file at `instance/studentlife.db`, created automatically at startup. Main tables: `users`, `profiles`, `subjects`, `assignments`, `attendance_records`, `exams`, `study_plans`, `study_sessions`, `expenses`, `reminders`, `documents`, `notes`, `quizzes`, `quiz_attempts`, `chat_messages`, `activity_log`, `ai_cache`. Every row carries `user_id` and every query filters on it, so students cannot see each other's records. All SQL is parameterised.

To reset everything, stop the app and delete the `instance` folder.

## Running the tests

```powershell
python -m pytest tests -q
```

The tests replace the AI call with a stub, so they run offline and need no API key.

## Troubleshooting

| Problem | Fix |
|---|---|
| `No AI API key is configured` | Add `GEMINI_API_KEY` to `.env` and restart |
| `API key rejected` | The key is wrong or revoked. Create a new one |
| `rate limit or quota reached` | Free tier limit. Wait a minute or switch provider in Settings |
| `ModuleNotFoundError` | The virtual environment is not active. Run `.\venv\Scripts\Activate.ps1`, then `pip install -r requirements.txt` |
| `No readable text was found` | The PDF is scanned images. OCR is not supported. Use a PDF with selectable text |
| Page looks unstyled | Bootstrap, icons, fonts and Chart.js load from a CDN. Connect to the internet |
| Port 5000 busy | Add `PORT=5001` to `.env` |

## Known limitations

- Scanned/image-only PDFs are rejected (no OCR).
- Reminders work inside the app only (pop-up and bell while a page is open). There are no browser, SMS or email notifications.
- Very long PDFs: notes and quizzes use the first 60,000 characters; chat sends the most relevant passages.
- Notes PDF export uses Arial or DejaVu if found on the machine; otherwise non-Latin characters are dropped.
- AI answers can be wrong. Check important facts.
- The app uses the Flask development server, which is fine for demonstration but not for public hosting.
