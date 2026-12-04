"""LLM client: Gemini first, Groq as fallback. call_llm() NEVER raises.

    from shared.llm import call_llm, parse_json_reply

    result = call_llm("Question…", system="You are…")
    if result["ok"]:
        text = result["text"]          # result["provider"] is "gemini" or "groq"
    else:
        show(result["error"])          # already a user-friendly message

Run `python -m shared.llm "Say hello"` to test your keys.
"""
import json
import logging
import os
import time

import requests

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
CONNECT_TIMEOUT = 5

MSG_NOT_CONFIGURED = "AI is not configured: add GEMINI_API_KEY or GROQ_API_KEY to .env"
MSG_TIMEOUT = "The AI took too long to respond. Please try again."
MSG_RATE_LIMIT = "The AI service is busy (rate limit). Please wait a minute and retry."
MSG_BAD_KEY = "The AI key was rejected. Check .env."
MSG_UNAVAILABLE = "The AI service is unavailable right now."
MSG_MALFORMED = "The AI returned malformed output."

log = logging.getLogger("festflow.llm")
if not log.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("[llm] %(message)s"))
    log.addHandler(_handler)
    log.setLevel(logging.INFO)
    log.propagate = False


class _Failure(Exception):
    """One provider attempt failed. `message` is for users, `detail` is for the log."""

    def __init__(self, message, detail):
        super().__init__(detail)
        self.message = message
        self.detail = detail


def _read_timeout():
    try:
        return float(os.getenv("LLM_TIMEOUT_SECONDS") or 20)
    except ValueError:
        return 20.0


def _check_status(resp):
    if resp.status_code == 200:
        return
    snippet = (resp.text or "")[:200].replace("\n", " ")
    detail = f"HTTP {resp.status_code}: {snippet}"
    if resp.status_code == 429:
        raise _Failure(MSG_RATE_LIMIT, detail)
    if resp.status_code in (401, 403):
        raise _Failure(MSG_BAD_KEY, detail)
    # Gemini answers an invalid key with 400 + "API_KEY_INVALID" instead of 401/403.
    if resp.status_code == 400 and ("API_KEY_INVALID" in snippet or "API key not valid" in snippet):
        raise _Failure(MSG_BAD_KEY, detail)
    raise _Failure(MSG_UNAVAILABLE, detail)


def _gemini(prompt, system, json_mode, max_tokens, timeout):
    model = os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL
    generation = {"temperature": 0.3, "maxOutputTokens": max_tokens}
    if json_mode:
        generation["responseMimeType"] = "application/json"
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": generation,
    }
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}

    resp = requests.post(
        GEMINI_URL.format(model=model),
        headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"], "Content-Type": "application/json"},
        json=body,
        timeout=(CONNECT_TIMEOUT, timeout),
    )
    _check_status(resp)
    data = resp.json()
    candidates = data.get("candidates") or []
    if not candidates:
        reason = (data.get("promptFeedback") or {}).get("blockReason")
        if reason:
            raise _Failure(f"The AI declined to answer (blocked: {reason}).", f"blocked: {reason}")
        raise _Failure(MSG_UNAVAILABLE, "no candidates")
    parts = (candidates[0].get("content") or {}).get("parts") or []
    # skip "thought" parts some models return; keep only the answer text
    text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
    if not text:
        finish = candidates[0].get("finishReason")
        raise _Failure(MSG_UNAVAILABLE, f"empty text (finishReason={finish})")
    return text


def _groq(prompt, system, json_mode, max_tokens, timeout):
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    body = {
        "model": os.getenv("GROQ_MODEL") or DEFAULT_GROQ_MODEL,
        "messages": messages,
        "temperature": 0.3,
        "max_completion_tokens": max_tokens,
        "reasoning_effort": "low",
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}

    resp = requests.post(
        GROQ_URL,
        headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"},
        json=body,
        timeout=(CONNECT_TIMEOUT, timeout),
    )
    _check_status(resp)
    text = (resp.json()["choices"][0]["message"].get("content") or "").strip()
    if not text:
        raise _Failure(MSG_UNAVAILABLE, "empty content")
    return text


def _result(ok, started, text=None, provider=None, error=None):
    return {
        "ok": ok,
        "text": text,
        "provider": provider,
        "error": error,
        "latency_ms": int((time.monotonic() - started) * 1000),
    }


def call_llm(prompt, system="", json_mode=False, max_tokens=1024):
    """Ask Gemini, then Groq if Gemini fails for any reason.

    Returns {"ok", "text", "provider", "error", "latency_ms"}. Never raises.
    """
    started = time.monotonic()
    try:
        providers = []
        if os.getenv("GEMINI_API_KEY"):
            providers.append(("gemini", _gemini))
        if os.getenv("GROQ_API_KEY"):
            providers.append(("groq", _groq))
        if not providers:
            log.info("no provider configured")
            return _result(False, started, error=MSG_NOT_CONFIGURED)

        timeout = _read_timeout()
        error = MSG_UNAVAILABLE
        for name, ask in providers:
            attempt = time.monotonic()
            try:
                text = ask(prompt, system, json_mode, max_tokens, timeout)
            except _Failure as exc:
                error, detail = exc.message, exc.detail
            except requests.Timeout:
                error, detail = MSG_TIMEOUT, "timeout"
            except requests.RequestException as exc:
                error, detail = MSG_UNAVAILABLE, type(exc).__name__
            except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
                error, detail = MSG_UNAVAILABLE, f"bad response ({type(exc).__name__})"
            else:
                log.info("%s ok in %d ms", name, (time.monotonic() - attempt) * 1000)
                return _result(True, started, text=text, provider=name)
            log.info("%s failed: %s (%d ms)", name, detail, (time.monotonic() - attempt) * 1000)
        return _result(False, started, error=error)
    except Exception as exc:  # last-resort guard: this function must never raise
        log.info("unexpected error: %s", type(exc).__name__)
        return _result(False, started, error=MSG_UNAVAILABLE)


def parse_json_reply(text):
    """(True, dict) or (False, "The AI returned malformed output.")."""
    if not isinstance(text, str):
        return False, MSG_MALFORMED
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned[3:]
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
        if cleaned.rstrip().endswith("```"):
            cleaned = cleaned.rstrip()[:-3]
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end <= start:
        return False, MSG_MALFORMED
    try:
        data = json.loads(cleaned[start:end + 1])
    except json.JSONDecodeError:
        return False, MSG_MALFORMED
    if not isinstance(data, dict):
        return False, MSG_MALFORMED
    return True, data


if __name__ == "__main__":
    import sys
    from pathlib import Path

    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    print(call_llm(" ".join(sys.argv[1:]) or "Say hello"))
