"""Pluggable LLM backend. Original minimal OpenAI-compatible client.

Offline by default. Set OPENAI_API_KEY (and optionally OPENAI_BASE_URL)
to enable real calls. Uses only stdlib (urllib).
"""
from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path


def _load_dotenv() -> None:
    """Minimal stdlib .env loader (no extra dependency)."""
    for env_path in (Path.cwd() / ".env", Path(__file__).resolve().parents[1] / ".env"):
        try:
            text = env_path.read_text(encoding="utf-8")
        except OSError:
            continue
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
        break

SYSTEM = (
    "You are IssuePilot, a coding agent. Reply with ONE JSON tool call per turn. "
    'Schemas: {"tool":"list_files"} | {"tool":"read_file","path":"..."} | '
    '{"tool":"edit_file","path":"...","old":"...","new":"..."} | '
    '{"tool":"run_tests","command":"pytest -q"} | {"tool":"finish","summary":"..."} '
    "Make minimal edits. Verify with run_tests before finish."
)


def chat(messages: list[dict], model: str, base_url: str, api_key: str, timeout: int = 60) -> str:
    url = base_url.rstrip("/") + "/chat/completions"
    payload = json.dumps({"model": model, "messages": messages, "temperature": 0.1}).encode()
    req = urllib.request.Request(
        url, data=payload,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode())
    return data["choices"][0]["message"]["content"]


def enabled() -> bool:
    _load_dotenv()
    return bool(os.environ.get("OPENAI_API_KEY"))


def defaults() -> dict:
    _load_dotenv()
    return {
        "model": os.environ.get("ISSUEPILOT_MODEL", "gpt-4o-mini"),
        "base_url": os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        "api_key": os.environ.get("OPENAI_API_KEY", ""),
    }
