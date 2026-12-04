# OWNER: A
"""Tiny Gemini REST client. call_llm() never raises: it returns (ok, text_or_error)."""
import json
import os
import re

import requests

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_MODEL = "gemini-2.5-flash"


def call_llm(prompt, timeout=20):
    """Send `prompt` to Gemini. Returns (True, reply_text) or (False, user-facing error message)."""
    try:
        api_key = os.environ.get("LLM_API_KEY", "").strip()
        if not api_key:
            return False, "The AI assistant is not set up yet: LLM_API_KEY is missing from .env."
        model = os.environ.get("LLM_MODEL", "").strip() or DEFAULT_MODEL

        try:
            resp = requests.post(
                GEMINI_URL.format(model=model),
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                json={"contents": [{"parts": [{"text": prompt}]}]},
                timeout=timeout,
            )
        except requests.Timeout:
            return False, f"The AI service did not answer within {timeout} seconds. Please try again."
        except requests.RequestException:
            return False, "Could not reach the AI service. Check your internet connection and try again."

        if resp.status_code == 429:
            return False, "The AI service is rate-limited right now. Please wait a minute and try again."
        if resp.status_code in (401, 403):
            return False, f"The AI service rejected the API key (HTTP {resp.status_code}). Check LLM_API_KEY."
        if resp.status_code >= 400:
            detail = ""
            try:
                detail = resp.json().get("error", {}).get("message", "")
            except ValueError:
                pass
            suffix = f": {detail}" if detail else "."
            return False, f"The AI service returned an error (HTTP {resp.status_code}){suffix}"

        try:
            parts = resp.json()["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts).strip()
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            return False, "The AI service sent a reply we could not read. Please try again."
        if not text:
            return False, "The AI service returned an empty reply. Please rephrase and try again."
        return True, text
    except Exception:  # last-resort guard: this function must never raise
        return False, "Something went wrong while contacting the AI service."


_FENCE = re.compile(r"^```[a-zA-Z]*\s*(.*?)\s*```$", re.DOTALL)


def parse_json_reply(text):
    """Strip ``` / ```json fences and parse. Returns (True, dict) or (False, error message)."""
    if not isinstance(text, str):
        return False, "The AI reply was empty."
    cleaned = text.strip()
    match = _FENCE.match(cleaned)
    if match:
        cleaned = match.group(1)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        return False, "The AI reply was not valid JSON. Please try again."
    if not isinstance(data, dict):
        return False, "The AI reply was not a JSON object. Please try again."
    return True, data
