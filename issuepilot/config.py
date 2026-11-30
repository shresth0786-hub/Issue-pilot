"""Central settings for IssuePilot (stdlib only, ~0ms overhead)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv_once() -> None:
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


def load(max_steps: int = 12, timeout: int = 120) -> Settings:
    _load_dotenv_once()
    return Settings(
        model=os.environ.get("ISSUEPILOT_MODEL", "gpt-4o-mini"),
        base_url=os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        api_key=os.environ.get("OPENAI_API_KEY", ""),
        max_steps=max_steps,
        timeout=timeout,
    )
