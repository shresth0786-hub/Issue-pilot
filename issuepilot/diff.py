"""Git diff exporter + transcript-diff fallback (runs only when --patch is passed)."""

from __future__ import annotations

import subprocess
from pathlib import Path


def transcript_patch(transcript: list[dict]) -> str:
    """Concatenate per-edit unified diffs from a planner transcript (multi-file)."""
    parts: list[str] = []
    for step in transcript or []:
        call = step.get("call", {})
        res = step.get("result", {})
        if call.get("tool") == "edit_file" and res.get("ok") and res.get("diff"):
            parts.append(res["diff"])
    return "\n".join(parts)[-20000:]


def git_diff(repo: str, out_path: str | None = None, transcript: list[dict] | None = None) -> dict:
    try:
        proc = subprocess.run(
            ["git", "diff", "--"],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except FileNotFoundError:
        proc = None
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "diff": transcript_patch(transcript or []),
            "error": "git diff timeout",
        }
    diff = (proc.stdout if proc is not None else "")[-20000:]
    if not diff and transcript:
        # Non-git repo or no git changes tracked: fall back to transcript diffs.
        diff = transcript_patch(transcript)
        if diff:
            diff = "# transcript-derived patch (git diff empty/unavailable)\n" + diff
    if out_path and diff:
        p = Path(out_path)
        if not p.is_absolute():
            p = Path(repo).resolve() / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(diff, encoding="utf-8")
        return {"ok": True, "diff": diff, "path": str(p)}
    if not diff and proc is None:
        return {"ok": False, "diff": "", "error": "git not found"}
    return {"ok": True, "diff": diff}
