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


## Person B — Sohan Sarkate (`sohan-30`) | Event Catalogue, Event Details & Registration

**Branch** `sohan_b_events`  
**Tools** ChatGPT for planning and review, Codex in VS Code for implementation

The three development prompts below are condensed from my chat history.

### Prompt 1 — Build the catalogue and event detail pages

> Read the Events blueprint, shared database and role helpers, and `schema.sql`.
> Edit only the Events routes and templates. Add participant-only pages with
> event-name search and filters for date, category and availability. Read seats
> left from `event_seats`. Keep full events visible by default and preserve
> filters when the participant returns from an event’s detail page.

**Why I gave this prompt**  
The catalogue, organiser dashboard and FestBot all need to show the same seat count. Using the shared `event_seats` view also means a cancellation shows up the next time a participant opens the page.

### Prompt 2 — Validate the whole team and create one ticket

> Implement `register_team()` in `modules/events/rules.py`. Start
> `BEGIN IMMEDIATE` before reading availability or allocating a ticket ID.
> Check team size, participant IDs, duplicates, existing bookings and
> schedule clashes for every member. Allow back-to-back events and ignore
> cancelled bookings. Reserve one seat per person. Save the ticket and all
> members in one transaction, rolling back if any check or insert fails.

**Why I gave this prompt**  
Two participants could try to book the last seat at the same time. Starting the transaction before checking availability makes the second booking wait for the first. Checking every member also catches a clash when the leader is free but a teammate is already booked.

### Prompt 3 — Connect the registration form to the rules

> Take the leader ID from `current_user()`. Read all `teammate_ids` from
> the form, skip empty slots and preserve repeated IDs for validation.
> Call `register_team()` once. On success, show the ticket ID and redirect
> to My Registrations. On rejection, show the reason, reload availability
> and keep the team name and selections so the participant can correct them.

**Why I gave this prompt**  
The signed-in user should own the ticket. Redirecting after success lets the participant refresh without resubmitting the booking. Keeping the form filled after an error makes it easy to replace one teammate.

### AI mistake I caught and corrected

The AI-generated route stub suggested removing duplicate IDs before validation. For example, if Rahul (`U14`) selected Tanvi (`U15`) twice for CodeSprint, removing the duplicate would turn three submitted entries into a valid two-person booking without telling Rahul.

I corrected the stub and kept repeated IDs in the submitted list. `check_members_valid()` now identifies the repeated ID and rejects the booking so the participant can correct it.

### Verification

Using the supplied CSVs and a temporary SQLite database, I checked that:

- Selecting `U15` twice was rejected.
- A clash affecting only a teammate blocked the whole booking.
- Registering `U14` and `U15` once each for `EV01` created one ticket and reduced seats left from 57 to 55.
- A repeat solo booking was rejected.

The route checks used simulated Flask request and response helpers. In a separate rollback test, forcing the second member insert to fail left the database exactly as it was before the booking.
