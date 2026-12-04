from flask import render_template_string

from shared.db import get_db
from shared.queries import events_with_seats, table_counts

from . import module_a_bp

# Temporary Step 1 page: proves the DB is seeded and event_seats works.
# Replaced by the role-based redirect in Step 2.
_HOME = """
{% extends "base.html" %}
{% block title %}Setup check{% endblock %}
{% block content %}
<h1 class="h3 page-title">FestFlow – database check</h1>
<div class="row g-3 mb-4">
  {% for label, value in counts.items() %}
    <div class="col-6 col-md-3">
      <div class="card"><div class="card-body">
        <div class="text-muted small text-capitalize">{{ label }}</div>
        <div class="fs-3 fw-semibold">{{ value }}</div>
      </div></div>
    </div>
  {% endfor %}
</div>
<div class="card"><div class="card-body">
  <h2 class="h6">Seats per event (from the event_seats view)</h2>
  <table class="table table-sm mb-0">
    <thead><tr><th>ID</th><th>Event</th><th>Date</th><th>Time</th><th class="text-end">Capacity</th>
      <th class="text-end">Taken</th><th class="text-end">Left</th></tr></thead>
    <tbody>
      {% for e in events %}
        <tr>
          <td>{{ e.event_id }}</td><td>{{ e.event_name }}</td><td>{{ e.date }}</td>
          <td>{{ e.start_time }}–{{ e.end_time }}</td><td class="text-end">{{ e.capacity }}</td>
          <td class="text-end">{{ e.seats_taken }}</td>
          <td class="text-end {{ 'text-danger fw-semibold' if e.seats_left <= 0 }}">{{ e.seats_left }}</td>
        </tr>
      {% endfor %}
    </tbody>
  </table>
</div></div>
{% endblock %}
"""


@module_a_bp.route("/")
def home():
    conn = get_db()
    return render_template_string(_HOME, counts=table_counts(conn), events=events_with_seats(conn))
