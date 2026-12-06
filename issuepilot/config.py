"""Central settings for IssuePilot (stdlib only, ~0ms overhead)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv_once() -> None:
    if os.environ.get("ISSUEPILOT_NO_DOTENV"):
        return
    for env_path in (Path.cwd() / ".env", Path(__file__).resolve().parents[1] / ".env"):
        try:
            text = env_path.read_text(encoding="utf-8")
        except OSError:
            continue
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            k, v = k.strip(), v.strip().strip('"').strip("'")
            if k and k not in os.environ:
                os.environ[k] = v
        break


@dataclass(frozen=True)
class Settings:
    model: str = "gpt-4o-mini"
    base_url: str = "https://api.openai.com/v1"
    api_key: str = ""
    max_steps: int = 12
    timeout: int = 120
    llm_timeout: int = 60
    llm_retries: int = 2


def load(
    max_steps: int = 12,
    timeout: int = 120,
    model: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    llm_timeout: int | None = None,
    llm_retries: int | None = None,
) -> Settings:
    _load_dotenv_once()
    return Settings(
        model=model or os.environ.get("ISSUEPILOT_MODEL", "gpt-4o-mini"),
        base_url=base_url or os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        api_key=api_key if api_key is not None else os.environ.get("OPENAI_API_KEY", ""),
        max_steps=max_steps,
        timeout=timeout,
        llm_timeout=llm_timeout
        if llm_timeout is not None
        else int(os.environ.get("ISSUEPILOT_LLM_TIMEOUT", "60")),
        llm_retries=llm_retries
        if llm_retries is not None
        else int(os.environ.get("ISSUEPILOT_LLM_RETRIES", "2")),
    )
