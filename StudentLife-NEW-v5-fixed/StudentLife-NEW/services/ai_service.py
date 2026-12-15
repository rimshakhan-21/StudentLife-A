import json
import os
import re
import time

import requests
from flask import g, has_request_context

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
TIMEOUT = 90


class AIError(Exception):
    pass


def _env(name, default=""):
    value = (os.getenv(name) or default).strip()
    return "" if value.lower().startswith("your_") else value


def available_providers():
    providers = []
    if _env("GEMINI_API_KEY"):
        providers.append("gemini")
    if _env("GROQ_API_KEY"):
        providers.append("groq")
    return providers


def ai_status():
    providers = available_providers()
    return {"configured": bool(providers), "providers": providers, "active": _pick_provider(silent=True)}


def _pick_provider(silent=False):
    providers = available_providers()
    if not providers:
        if silent:
            return None
        raise AIError(
            "No AI API key is configured. Add GEMINI_API_KEY (or GROQ_API_KEY) to your .env file "
            "and restart the app."
        )
    preferred = ""
    if has_request_context():
        preferred = getattr(g, "ai_provider", "") or ""
    preferred = preferred or _env("AI_PROVIDER", "gemini")
    return preferred if preferred in providers else providers[0]


def _error_message(response):
    try:
        detail = response.json()
        if isinstance(detail, list):
            detail = detail[0]
        detail = detail.get("error", {})
        detail = detail.get("message", "") if isinstance(detail, dict) else str(detail)
    except ValueError:
        detail = response.text[:200]
    code = response.status_code
    if code in (401, 403):
        return "The AI provider rejected the API key. Check the key in your .env file."
    if code == 404:
        return "The configured AI model was not found. Check GEMINI_MODEL / GROQ_MODEL in .env."
    if code == 429:
        return "The AI provider's rate limit or quota was reached. Wait a minute and try again."
    return f"The AI provider returned an error ({code}). {detail[:200]}".strip()


def _post(url, headers, payload):
    last = "The AI service did not respond."
    for attempt in range(3):
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=TIMEOUT)
        except requests.RequestException:
            last = "Could not reach the AI service. Check your internet connection and try again."
            time.sleep(1.5 * (attempt + 1))
            continue
        if response.status_code == 200:
            try:
                return response.json()
            except ValueError:
                raise AIError("The AI service returned an unreadable response.")
        if response.status_code in (429, 500, 502, 503, 504) and attempt < 2:
            last = _error_message(response)
            time.sleep(2 * (attempt + 1))
            continue
        raise AIError(_error_message(response))
    raise AIError(last)


def _gemini(messages, system, json_mode, temperature):
    model = _env("GEMINI_MODEL", "gemini-3.5-flash-lite")
    payload = {
        "contents": [
            {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
            for m in messages
        ],
        "generationConfig": {"temperature": temperature, "maxOutputTokens": 8192},
    }
    if system:
        payload["systemInstruction"] = {"parts": [{"text": system}]}
    if json_mode:
        payload["generationConfig"]["responseMimeType"] = "application/json"
    data = _post(
        GEMINI_URL.format(model=model),
        {"x-goog-api-key": _env("GEMINI_API_KEY"), "Content-Type": "application/json"},
        payload,
    )
    candidates = data.get("candidates") or []
    if not candidates:
        raise AIError("The AI declined to answer that request. Try rephrasing it.")
    parts = (candidates[0].get("content") or {}).get("parts") or []
    text = "".join(p.get("text", "") for p in parts).strip()
    if not text:
        raise AIError("The AI returned an empty response. Please try again.")
    return text


def _groq(messages, system, json_mode, temperature):
    model = _env("GROQ_MODEL", "llama-3.3-70b-versatile")
    chat = ([{"role": "system", "content": system}] if system else []) + list(messages)
    payload = {"model": model, "messages": chat, "temperature": temperature, "max_tokens": 8000}
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    data = _post(
        GROQ_URL,
        {"Authorization": f"Bearer {_env('GROQ_API_KEY')}", "Content-Type": "application/json"},
        payload,
    )
    try:
        text = data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, AttributeError):
        raise AIError("The AI service returned an unexpected response.")
    if not text:
        raise AIError("The AI returned an empty response. Please try again.")
    return text


def complete(messages, system="", json_mode=False, temperature=0.5):
    provider = _pick_provider()
    if provider == "gemini":
        return _gemini(messages, system, json_mode, temperature)
    return _groq(messages, system, json_mode, temperature)


def generate_text(prompt, system="", temperature=0.5):
    return complete([{"role": "user", "content": prompt}], system, False, temperature)


def extract_json(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE)
    try:
        return json.loads(text)
    except ValueError:
        pass
    start_positions = [i for i in (text.find("{"), text.find("[")) if i != -1]
    if not start_positions:
        raise ValueError("no JSON found")
    start = min(start_positions)
    end = max(text.rfind("}"), text.rfind("]"))
    return json.loads(text[start : end + 1])


def generate_json(prompt, system="", temperature=0.4):
    last_error = None
    for _ in range(2):
        text = complete([{"role": "user", "content": prompt}], system, True, temperature)
        try:
            return extract_json(text)
        except ValueError as exc:
            last_error = exc
    raise AIError("The AI returned data in an unexpected format. Please try again.") from last_error


def source_limit_note(text, limit):
    if len(text) > limit:
        return text[:limit], True
    return text, False
