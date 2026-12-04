# FestFlow – Merge Guide

Read this before writing your module. Member A owns `shared/`, `templates/base.html`,
`static/css/app.css`, `requirements.txt` and `app.py`. Ask A for any change there.

## 1. Registering your module in `app.py`

`app.py` already has these lines commented out. When your module is merged, uncomment **your two lines**:

```python
# Module B
from module_b import module_b_bp
app.register_blueprint(module_b_bp)

# Module C
from module_c import module_c_bp
app.register_blueprint(module_c_bp)
```

## 2. Database

The schema lives in `shared/schema.sql` and is applied on every start (`CREATE ... IF NOT EXISTS`).
Do not create tables, alter tables or open your own connections.

```sql
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS users (
  user_id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT,
  role TEXT NOT NULL CHECK (role IN ('participant','organiser')));
CREATE TABLE IF NOT EXISTS events (
  event_id TEXT PRIMARY KEY, event_name TEXT NOT NULL, category TEXT NOT NULL,
  date TEXT NOT NULL, start_time TEXT NOT NULL, end_time TEXT NOT NULL, venue TEXT,
  capacity INTEGER NOT NULL CHECK (capacity > 0),
  team_size_min INTEGER NOT NULL DEFAULT 1, team_size_max INTEGER NOT NULL DEFAULT 1,
  fee_inr INTEGER NOT NULL DEFAULT 0, description TEXT, social_post TEXT,
  created_by TEXT REFERENCES users(user_id),
  CHECK (end_time > start_time), CHECK (team_size_min >= 1 AND team_size_min <= team_size_max));
CREATE TABLE IF NOT EXISTS registrations (
  registration_id TEXT PRIMARY KEY, event_id TEXT NOT NULL REFERENCES events(event_id),
  user_id TEXT NOT NULL REFERENCES users(user_id), team_name TEXT, registered_on TEXT,
  status TEXT NOT NULL DEFAULT 'confirmed' CHECK (status IN ('confirmed','cancelled')),
  checked_in_at TEXT, checked_in_by TEXT REFERENCES users(user_id));
CREATE TABLE IF NOT EXISTS registration_members (
  registration_id TEXT NOT NULL REFERENCES registrations(registration_id),
  user_id TEXT NOT NULL REFERENCES users(user_id),
  PRIMARY KEY (registration_id, user_id));
CREATE VIEW IF NOT EXISTS event_seats AS
SELECT e.event_id, e.capacity, COUNT(m.user_id) AS seats_taken, e.capacity - COUNT(m.user_id) AS seats_left
FROM events e
LEFT JOIN registrations r ON r.event_id = e.event_id AND r.status = 'confirmed'
LEFT JOIN registration_members m ON m.registration_id = r.registration_id
GROUP BY e.event_id;
```

**Who writes what**

| Owner | Writes |
|-------|--------|
| A | Seeds all tables from `data/` on first run. Cancelling sets `registrations.status = 'cancelled'` (never DELETE). |
| B | Inserts `registrations` + one `registration_members` row per person (leader included). |
| C | Inserts / updates `events`. Check-in sets `checked_in_at` and `checked_in_by`. |

- `event_seats` is the **only** source of seat counts. Never count seats any other way.
- **Capacity counts people**, not teams: a team of 3 takes 3 seats.
- Dates are `YYYY-MM-DD`, times are zero-padded `HH:MM`, so they compare correctly as text.

## 3. Contracts

- **Session keys:** `user_id`, `role` (`'participant'` or `'organiser'`), `name`.
- **`g.user`:** the logged-in user's row, loaded from the DB on every request (`None` if logged out).
  In templates it is `current_user`.
- **Flash categories:** `success`, `danger` (a rule blocked the action), `warning`, `info`.
- **New IDs:** only through `next_id()` inside `transaction()`:
  ```python
  from shared.db import get_db, transaction, next_id

  conn = get_db()
  with transaction(conn):                       # BEGIN IMMEDIATE ... COMMIT
      reg_id = next_id(conn, "registrations", "registration_id", "R", 3)   # R010, R011, ...
      conn.execute("INSERT INTO registrations (...) VALUES (?, ?, ...)", (...))
  # events: next_id(conn, "events", "event_id", "EV", 2)  -> EV16, EV17, ...
  ```
- **SQL:** always `?` placeholders. Never build SQL with f-strings or `+` from user input.

### Protecting routes: `login_required` + `role_required`

Every route except `module_a.home`, `module_a.login` and `module_a.logout` must have **both**:

```python
from shared.auth import login_required, role_required

@module_c_bp.route("/organiser")
@login_required
@role_required("organiser")          # or "participant"
def dashboard():
    ...
```

- Not logged in → flash "Please log in first." and redirect to login (comes back afterwards via `?next=`).
- Wrong role → flash "This page is only for organisers." and redirect home.
- JSON endpoints (request is JSON, or the path ends with `/ask`) get `{"ok": false, "error": "..."}`
  with 401 / 403 instead of a redirect.
- Errors (400/403/404/405/500, database busy) are handled centrally by `shared/errors.py`: users see
  a short message, the traceback goes to the console. Don't add your own error pages.

### Calling the AI: `call_llm`

```python
from shared.llm import call_llm, parse_json_reply

result = call_llm(prompt, system="You are …", json_mode=True, max_tokens=1024)
if not result["ok"]:
    return jsonify(ok=False, error=result["error"]), 503   # already a friendly message
ok, data = parse_json_reply(result["text"])               # (True, dict) or (False, message)
if not ok:
    return jsonify(ok=False, error=data), 502
# validate the keys you need, e.g. data["description"], data["social_post"] are non-empty strings
```

- It **never raises**. It tries Gemini, then Groq; `result["provider"]` says which one answered.
- Timeout, rate limit (429), bad key and bad output all come back as `ok: False` with a clear message.
- Keys come from `.env` only. Never put a key, or a hard-coded AI answer, in code.
- Test your keys: `python -m shared.llm "Say hello"`.
- Put your final prompt in `PROMPTS.md`.

## 4. Endpoints

Navigation in `base.html` links to these names. Use exactly these names and URLs.

| Owner | Endpoint | Method + URL |
|-------|----------|--------------|
| A | `module_a.home` | GET `/` |
| A | `module_a.login` | GET, POST `/login` |
| A | `module_a.logout` | GET `/logout` |
| A | `module_a.my_registrations` | GET `/me/registrations` |
| A | `module_a.cancel` | POST `/me/registrations/<registration_id>/cancel` |
| A | `module_a.festbot` | GET `/festbot` |
| A | `module_a.festbot_ask` | POST `/festbot/ask` |
| B | `module_b.catalogue` | GET `/events` |
| B | `module_b.detail` | GET `/events/<event_id>` |
| C | `module_c.dashboard` | GET `/organiser` |
| C | `module_c.checkin` | GET `/checkin` |

Every nav link is wrapped in `{% if has_endpoint('...') %}`, so a page never crashes while a
teammate's module is not merged yet.

## 5. Rules for B and C

- Blueprint names: `module_b` / `module_c`. Folder layout:
  ```
  module_b/__init__.py      module_b_bp = Blueprint("module_b", __name__, template_folder="templates")
                            from . import routes          # at the bottom
  module_b/routes.py
  module_b/templates/module_b/catalogue.html ...
  ```
  Templates go in `templates/module_b/` (or `module_c/`) so names never clash. Render them as
  `render_template("module_b/catalogue.html")`.
- Every page starts with `{% extends "base.html" %}` and fills `{% block content %}`
  (optional: `title`, `scripts`). Chart.js 4 and Bootstrap 5.3 are already loaded.
- Shared look (in `static/css/app.css`, use these instead of writing your own):
  `page-title` + `page-subtitle` for headings, `card card-hover` for clickable cards, `fade-up` for a
  soft entrance, `stat-pill` for small counters, `date-block` (see My Registrations) for dates.
- Template helpers: `{{ event.date|day_label }}` → "Sat 13 Feb"; `{{ user.name|initials }}` → "AS".
- Success/info flash messages fade out after 5 s; `danger`/`warning` stay until closed.
- Import from `shared`: `get_db`, `transaction`, `next_id` (`shared.db`), `login_required`,
  `role_required` (`shared.auth`), `call_llm`, `parse_json_reply` (`shared.llm`).
- Never create tables or your own DB connections.
- Never edit `shared/`, `templates/base.html` or `requirements.txt`. Ask A.
- To run your module on its own, copy `run_module_a.py` to `run_module_b.py` (port **5002**) or
  `run_module_c.py` (port **5003**), and register your blueprint instead of (or as well as) A's.

## 6. Merge order

1. A – Steps 1–2 (shared core, login, roles)
2. B – Event Catalogue + Event Detail & Register
3. C – Organiser Dashboard + AI writer + Check-in
4. A – Steps 3–4 (My Registrations, cancel, FestBot)
5. Change request
6. Final integration

## 7. Before every merge

```bash
git pull --rebase origin main
python app.py            # open http://127.0.0.1:5000 and click through your screens
```

Never commit `.env` or any `.db` file (both are in `.gitignore`).
To start the database fresh: `flask --app app reset-db`.

## 8. Post-merge smoke test (= the demo flow)

Run after **every** merge, on a fresh database: `flask --app app reset-db`, then `python app.py`
and open http://127.0.0.1:5000. Every line must pass.

| # | Do this | Expect |
|---|---------|--------|
| 1 | Log in as **U14 Rahul Joshi** (participant) | Lands on the Event Catalogue; navbar shows Events · My Registrations · FestBot only |
| 2 | Filter events (e.g. day 13 Feb, category Technical) | Only matching events; seats left shown per event |
| 3 | Open **EV11 Cloud 101 Workshop** and try to register | Blocked: event is full (0 seats left) |
| 4 | Register for one event, then try a clashing one (same day, overlapping time) | Second one blocked with a clash message |
| 5 | Register successfully for a non-clashing event | Confirmation with a new ticket ID (R010…); seats left drops by the team size |
| 6 | Open **My Registrations** | The new ticket is listed as Confirmed |
| 7 | Log out, log in as **U01 Fest Admin** (organiser) | Lands on the Dashboard; participant links are not shown |
| 8 | Create an event using the **AI writer** (3–4 bullets → description + social post, edit, save) | New event (EV16…) appears in the participant catalogue straight away |
| 9 | Dashboard | Shows the registration from step 5 and the capacity chart |
| 10 | Check-in desk: enter the ticket ID from step 5, then enter it **again** | First: checked in, count +1. Second: blocked "already checked in" |
| 11 | Log in as a participant, ask FestBot **"Which technical events on 13 Feb still have seats?"** | Answer matches the catalogue's seat counts; caption shows provider + time |
| 12 | As U01, open `/me/registrations`; as a participant, open `/organiser` | Both blocked with "This page is only for …" |
