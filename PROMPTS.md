# Prompts

Every AI feature's prompt, copied verbatim from the code. Update this file whenever a prompt changes.

## FestBot (Module A)

**Code:** `module_a/services.py` → `FESTBOT_SYSTEM_PROMPT`, `build_festbot_context()`, `festbot_answer()`
**Call:** `call_llm(prompt, system=FESTBOT_SYSTEM_PROMPT, max_tokens=1024)` – Gemini, Groq as fallback.

### System prompt

```
You are FestBot, the assistant for the FestFlow campus fest (12–14 Feb 2027). Answer ONLY from the JSON data provided. Copy seat counts, times and fees exactly from the data; never estimate. Write seat counts as digits followed by "seats left", e.g. "49 seats left" (never spell numbers out). If the answer is not in the data, say so and suggest the Event Catalogue. Only if the user asks to register or cancel, say they must do it themselves on the event page or My Registrations. Keep answers under 120 words; use a short bullet list when listing events.
```

### User message format

The data is rebuilt from the database **on every question**, so seat counts are always live and match
the Event Catalogue (both read the `event_seats` view).

```
Question from <user name>: <question, 3–300 characters>

DATA (JSON, live at HH:MM:SS):
{"current_time":"2027-02-12 10:05",
 "events":[{"id":"EV04","name":"GenAI Prompt Battle","category":"Technical","date":"2027-02-13",
            "day":"Sat 13 Feb","start":"10:00","end":"12:00","part_of_day":"morning",
            "venue":"Seminar Hall A",
            "seats_left":49,"capacity":50,"team_size":"1–2","fee_inr":100}, …all events…],
 "my_confirmed_registrations":[{"event_id":"EV11","date":"2027-02-12","start":"10:30","end":"12:30"}]}
```

- `part_of_day` comes from the start time: before 12:00 `"morning"`, before 17:00 `"afternoon"`,
  otherwise `"evening"`. It lets FestBot answer "what's on in the afternoon?" without guessing.
- `team_size` is `"solo"` when the maximum is 1, otherwise `"min–max"` (or one number if min = max).
- `my_confirmed_registrations` lets FestBot answer "what am I registered for?" and spot clashes.
- The JSON is compact (no spaces) to keep the request small.

## AI event writer (Module C)

## Person C — Chethan (`chethan999955`) | Organiser Dashboard, AI Writer & Check-in Desk

### Prompt 1: Building Person C's Full Module Within Strict File Boundaries
**Prompt used:**
> "We are building FestFlow – Campus Fest Event Manager (Flask + SQLite + Jinja2 + Bootstrap 5 + Chart.js). I am Person C, working on branch `chethan_micrland`. First, inspect `app.py`, `schema.sql`, `core/`, `modules/`, `templates/`, and `README.md` so you follow the exact database schema, CSV seed loader path, helper functions (`core/db.py`, `core/auth.py`, `core/llm.py`), and shared URL/endpoint contracts without touching any files owned by Person A or Person B. Then implement all of Person C's features inside my owned module/template files only: Organiser Dashboard (`GET /organiser`), CSV export (`GET /organiser/events/<id>/export.csv`), Create & Edit Events (`GET, POST /organiser/events/new`, `/edit`) enforcing capacity >= seats_taken, AI Event Content Writer (`POST /organiser/ai-write`), and Check-in Desk (`GET, POST /checkin`) enforcing once-only check-in. Do NOT modify `app.py`, `schema.sql`, `base.html`, `core/`, or Person B's module files."

**Why I gave this prompt:**
To enforce module isolation before writing any code. By instructing the AI to inspect the shared schema and contracts first and restricting edits strictly to `modules/organiser` and `modules/checkin`, I prevented merge conflicts with Person A and Person B while ensuring all business rules (role protection, edit capacity validation, and atomic single check-in) were enforced.

---

### Prompt 2: Fixing the Deprecated Gemini Model (HTTP 404) Without Touching Shared Code
**Prompt used:**
> "`core/llm.py` defaults to `gemini-2.5-flash` which returns HTTP 404. Without modifying `core/llm.py`, inspect `core/llm.py` to see how `call_llm()` accepts a model parameter (or temporarily override the model constant/env lookup inside `modules/organiser/routes.py` when calling `call_llm()`), so `organiser.ai_write` uses `os.getenv('LLM_MODEL', 'gemini-3.5-flash-lite')`."

**Why I gave this prompt:**
During live browser testing of the AI Event Content Writer, the Gemini API returned an HTTP 404 error because `gemini-2.5-flash` was deprecated. Because `core/llm.py` is owned and frozen by Person A, I prompted the AI to resolve the model override safely inside my own `modules/organiser/routes.py` (with a `try/finally` block to restore environment state) so I wouldn't break the team's merge contract.

---

### Issues Caught & Fixed During AI Review
1. **CSV Seed Directory Mismatch:** While verifying the initial build, I noticed `core/seed.py` expected `events.csv`, `users.csv`, and `registrations.csv` inside a `data/` subfolder rather than the repository root. Instead of altering Person A's `core/seed.py`, I created `data/` and moved the CSV files there so database seeding worked on startup.
2. **Preventing Accidental API Key Exposure in `.env.example`:** After updating `.env` with `LLM_MODEL=gemini-3.5-flash-lite`, I caught that `.env.example` had been modified in Git and reverted it via `git checkout -- .env.example` so no real API key could be committed to GitHub.
