# FestFlow – Campus Fest Event Manager

One web app for a 3-day college fest (15 events, 12–14 Feb 2027), replacing Google Forms and WhatsApp.

- **Participants** browse and filter events, register alone or as a team (getting a ticket ID),
  view and cancel their registrations, and ask **FestBot**, an AI assistant that answers from live data.
- **Organisers** create and edit events with an **AI event writer**, watch registrations and capacity
  on a dashboard, export registrations to CSV, and run the **check-in desk**.
- Each role sees only its own screens.

Built with Python 3.11+, Flask 3, SQLite (standard library, no ORM), Jinja2, Bootstrap 5.3 and Chart.js 4.

## Setup

**Windows (PowerShell)**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
pip install -r requirements.txt
copy .env.example .env              # then edit .env
```

**macOS / Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                # then edit .env
```

### Environment variables (`.env`)

| Variable | Purpose |
|----------|---------|
| `SECRET_KEY` | Signs the login cookie. Use a long random string: `python -c "import secrets; print(secrets.token_hex(32))"` |
| `GEMINI_API_KEY` | Google Gemini key (first choice for AI features) |
| `GEMINI_MODEL` | Gemini model, default `gemini-3.5-flash-lite` |
| `GROQ_API_KEY` | Groq key (used automatically if Gemini fails) |
| `GROQ_MODEL` | Groq model, default `openai/gpt-oss-120b` |
| `LLM_TIMEOUT_SECONDS` | Seconds to wait for an AI answer, default `20` |
| `FLASK_DEBUG` | `1` = auto-reload while developing |

At least one AI key is needed for FestBot and the AI writer; the rest of the app works without one.
Never commit `.env`.

## Run

| Command | URL | What runs |
|---------|-----|-----------|
| `python app.py` | http://127.0.0.1:5000 | The full app (all merged modules) |
| `python run_module_a.py` | http://127.0.0.1:5001 | Module A only (for testing A on its own) |

- On first start the database `instance/festflow.db` is created and filled from `data/*.csv`.
  Restarts keep your data.
- Start over with fresh data: `flask --app app reset-db`.
- Check your AI keys: `python -m shared.llm "Say hello"`.
- Log in by picking any user (no passwords): **U01** is an organiser, **U03–U20** are participants.

## Team

| Member | GitHub username | Module |
|--------|-----------------|--------|
| _Member A name_ | _@username_ | **A** – shared core (database, seeding, login & roles, error pages, LLM client), My Registrations + cancel, FestBot |
| _Member B name_ | _@username_ | **B** – Event Catalogue, Event Detail & Register (capacity, clash and team-size rules) |
| _Member C name_ | _@username_ | **C** – Organiser Dashboard, AI event writer, CSV export, Check-in desk |

## AI features

1. **FestBot (Module A)** – answers participant questions such as "Which technical events on 13 Feb
   still have seats?". The app rebuilds the event list with current seat counts from the database on
   every question and tells the model to copy numbers only from that data, so answers match the catalogue.
2. **AI event writer (Module C)** – turns an organiser's 3–4 bullet points into an event description
   and a short social-media post, which the organiser can edit before saving.

Both use `shared/llm.py`: Gemini first, Groq as automatic fallback. Timeouts, rate limits, bad keys and
malformed output show a clear message and never crash the app. Prompts are in [PROMPTS.md](PROMPTS.md).

## Business rules

| Rule | Where it is enforced |
|------|----------------------|
| No registration once an event is at capacity (capacity counts people, not teams) | Module B, using the `event_seats` view |
| A participant cannot register for two events whose times overlap | Module B |
| Team size within the event's min–max; every member must be a valid participant | Module B |
| Cancelling frees the seat: status becomes `cancelled` (never deleted), so `event_seats` stops counting it | Module A (`module_a/services.py`) |
| Only the team leader can cancel; checked-in tickets cannot be cancelled | Module A |
| A ticket can be checked in only once | Module C |
| Each role sees only its own screens (`login_required` + `role_required` on every route) | `shared/auth.py` |

Seat counts come only from the `event_seats` view, so the catalogue, dashboard and FestBot always agree.
For how modules plug together, see [MERGE_GUIDE.md](MERGE_GUIDE.md).
