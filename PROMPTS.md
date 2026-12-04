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

_To be filled in by the Module C owner: system prompt, user message format, and the JSON shape
expected back (e.g. `{"description": "...", "social_post": "..."}`)._
