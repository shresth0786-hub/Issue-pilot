"""Pluggable LLM backend. Original minimal OpenAI-compatible client.

Offline by default. Set OPENAI_API_KEY (and optionally OPENAI_BASE_URL)
to enable real calls. Uses only stdlib (urllib).
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request


def _load_dotenv() -> None:
    """Back-compat shim: single source of truth lives in config.py."""
    from . import config as _config

    _config._load_dotenv_once()


SYSTEM = (
    "You are IssuePilot, a coding agent. Reply with ONE JSON tool call per turn. "
    'Schemas: {"tool":"list_files"} | {"tool":"list_files","pattern":"**/*.py"} | '
    '{"tool":"read_file","path":"..."} | '
    '{"tool":"edit_file","path":"...","old":"...","new":"..."} | '
    '{"tool":"run_tests","command":"pytest -q"} | '
    '{"tool":"run_tests","command":"pytest -q","docker":true} | '
    '{"tool":"finish","summary":"..."} '
    "Make minimal edits. Verify with run_tests before finish."
)


def chat(
    messages: list[dict],
    model: str,
    base_url: str,
    api_key: str,
    timeout: int = 60,
    retries: int = 2,
) -> str:
    """POST to OpenAI-compatible chat/completions with retry + backoff (stdlib only)."""
    url = base_url.rstrip("/") + "/chat/completions"
    payload = json.dumps({"model": model, "messages": messages, "temperature": 0.1}).encode()
    last_err: Exception | None = None
    for attempt in range(max(1, retries + 1)):
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = json.loads(r.read().decode())
            content = data["choices"][0]["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("empty LLM response content")
            return content
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as e:
            last_err = e
            if attempt < retries:
                time.sleep(min(2**attempt, 8))
                continue
            raise
        except Exception as e:  # HTTPError subclasses URLError; anything else aborts fast
            last_err = e
            raise
    raise RuntimeError(f"llm chat failed after retries: {last_err}")


def enabled() -> bool:
    from . import config as _config

    return bool(_config.load().api_key)


def defaults() -> dict:
    from . import config as _config

    s = _config.load()
    return {"model": s.model, "base_url": s.base_url, "api_key": s.api_key}
