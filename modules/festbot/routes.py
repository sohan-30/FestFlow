# OWNER: A
from flask import jsonify, render_template, request

from core.auth import role_required

from . import festbot_bp


@festbot_bp.route("/festbot")
@role_required("participant")
def page():
    """STUB (owner A): chat screen for FestBot."""
    return render_template("festbot/chat.html")


@festbot_bp.route("/festbot/ask", methods=["POST"])
@role_required("participant")
def ask():
    """STUB (owner A): answer one participant question.

    JSON in:  {"question": "..."}
    JSON out: {"ok": true, "answer": "..."}  or  {"ok": false, "error": "..."}
    """
    # TODO – owner A:
    #   1. Validate the question (non-empty, sensible length).
    #   2. Build the prompt from PROMPTS.md "FestBot prompt" + event facts read from the DB
    #      (seats from the event_seats view only).
    #   3. ok, text = core.llm.call_llm(prompt); return the answer or the error message.
    question = (request.get_json(silent=True) or {}).get("question", "")
    return jsonify(ok=False, error=f"TODO – owner A: FestBot is not implemented yet (got: {question!r}).")
