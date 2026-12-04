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
