<!-- OWNER: A -->
# FestFlow – Campus Fest Event Manager

FestFlow is a small web app for running a campus fest.

- **Participants** browse and filter events, register solo or as a team, view and cancel their
  registrations (the registration ID is their ticket), and ask the AI assistant **FestBot**.
- **Organisers** create and edit events (with an AI event writer), monitor registrations, export
  CSVs and run the check-in desk.

Each role sees only its own screens.

**Stack:** Python 3.11, Flask 3 (Blueprints), SQLite (`sqlite3`, no ORM), Jinja2, Bootstrap 5 and
Chart.js from CDN, `requests` for LLM calls, `python-dotenv`. No build step.

## Setup and run

```bash
python -m venv venv
# Windows: venv\Scripts\activate      macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                  # then fill in LLM_API_KEY, LLM_MODEL, SECRET_KEY
flask --app app run                   # http://127.0.0.1:5000
```

- On first start the app creates `instance/festflow.db` from `schema.sql` and loads
  `data/events.csv`, `data/users.csv` and `data/registrations.csv`, but only if the events table is empty.
- To start over: `flask --app app reset-db`. This deletes the database and seeds it again.
- To log in, pick any user from the list. There are no passwords in this demo.

## Team

| Member | GitHub username | Module |
|--------|-----------------|--------|
| A      |                 | Core (`app.py`, `core/`, `templates/base.html`, `static/`), `modules/auth`, `modules/festbot` |
| B      |                 | `modules/events` (catalogue, detail, registration rules) |
| C      |                 | `modules/organiser`, `modules/checkin` |

Every file starts with an `OWNER: A|B|C` comment.

## Merge rules

1. Each member edits only their own folder under `modules/`.
2. Shared files (everything outside `modules/`: `app.py`, `schema.sql`, `core/`, `templates/base.html`,
   `static/`, `requirements.txt`, docs) change only through member A. Ask A if you need a change there.
3. Do not rename endpoints, tables or columns. The route contract and `schema.sql` are fixed.
4. Seat counts come only from the `event_seats` view.
5. Merge order: **core → events → organiser/checkin → auth/festbot**.
