"""Distinct JSON tool interface for IssuePilot.

Tools (all return dicts, no exceptions leak):
  list_files, read_file, edit_file, run_tests
"""

from __future__ import annotations

import difflib
import pathlib

SKIP_DIRS = {
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    ".tox",
    ".pytest_cache",
    "node_modules",
    ".ruff_cache",
}
MAX_FILE_BYTES = 100_000
MAX_LIST = 200


def _safe_path(repo: str, rel: str) -> pathlib.Path:
    base = pathlib.Path(repo).resolve()
    target = (base / rel).resolve()
    if base != target and base not in target.parents:
        raise ValueError(f"path escapes repo: {rel}")
    return target


def list_files(repo: str, pattern: str = "**/*.py") -> dict:
    base = pathlib.Path(repo).resolve()
    out: list[str] = []
    for p in base.glob(pattern):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        try:
            rel = p.relative_to(base).as_posix()
        except ValueError:
            continue
        out.append(rel)
        if len(out) >= MAX_LIST:
            break
    return {"files": sorted(out)}


def read_file(repo: str, path: str, max_bytes: int | None = None) -> dict:
    try:
        target = _safe_path(repo, path)
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    if not target.is_file():
        return {"ok": False, "error": f"not found: {path}"}
    limit = max_bytes if max_bytes is not None else MAX_FILE_BYTES
    try:
        size = target.stat().st_size
    except OSError as e:
        return {"ok": False, "error": f"unreadable: {e}"}
    if size > limit:
        return {"ok": False, "error": f"file too large ({size} > {limit} bytes)"}
    try:
        text = target.read_text(encoding="utf-8")
    except Exception as e:  # binary etc.
        return {"ok": False, "error": f"unreadable: {e}"}
    return {"ok": True, "path": path, "content": text}


def edit_file(repo: str, path: str, old: str, new: str, dry_run: bool = False) -> dict:
    """Single search/replace. Returns unified diff preview.

    With dry_run=True the file is not written; the diff is still computed.
    Sequential edit_file calls compose into a multi-file patch (see diff.transcript_patch).
    """
    if not old:
        return {"ok": False, "error": "old string is empty"}
    cur = read_file(repo, path)
    if not cur.get("ok"):
        return {"ok": False, "error": cur.get("error")}
    original = cur.get("content", "")
    if old not in original:
        return {"ok": False, "error": "old string not found"}
    try:
        target = _safe_path(repo, path)
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    updated = original.replace(old, new, 1)
    diff = "".join(
        difflib.unified_diff(
            original.splitlines(True),
            updated.splitlines(True),
            fromfile=f"a/{path}",
            tofile=f"b/{path}",
        )
    )[:8000]
    if dry_run:
        return {"ok": True, "path": path, "diff": diff, "dry_run": True}
    target.write_text(updated, encoding="utf-8")
    return {"ok": True, "path": path, "diff": diff}
