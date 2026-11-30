"""Git diff exporter (runs only when --patch is passed, no default slowdown)."""
from __future__ import annotations

import subprocess
from pathlib import Path


def git_diff(repo: str, out_path: str | None = None) -> dict:
    try:
        proc = subprocess.run(
            ["git", "diff", "--"], cwd=repo,
            capture_output=True, text=True, timeout=30,
        )
    except FileNotFoundError:
        return {"ok": False, "diff": "", "error": "git not found"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "diff": "", "error": "git diff timeout"}
    diff = proc.stdout[-20000:]
    if out_path and diff:
        p = Path(out_path)
        if not p.is_absolute():
            p = Path(repo).resolve() / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(diff, encoding="utf-8")
        return {"ok": True, "diff": diff, "path": str(p)}
    return {"ok": True, "diff": diff}
