"""Distinct JSON tool interface for IssuePilot.

Tools (all return dicts, no exceptions leak):
  list_files, read_file, edit_file, run_tests
"""
from __future__ import annotations

import difflib
import os
import pathlib

SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", ".tox", ".pytest_cache", "node_modules", ".ruff_cache"}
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


def read_file(repo: str, path: str) -> dict:
    try:
        target = _safe_path(repo, path)
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    if not target.is_file():
        return {"ok": False, "error": f"not found: {path}"}
    if target.stat().st_size > MAX_FILE_BYTES:
        return {"ok": False, "error": "file too large"}
    try:
        text = target.read_text(encoding="utf-8")
    except Exception as e:  # binary etc.
        return {"ok": False, "error": f"unreadable: {e}"}
    return {"ok": True, "path": path, "content": text}


def edit_file(repo: str, path: str, old: str, new: str) -> dict:
    """Single search/replace. Returns unified diff preview."""
    if not old or old not in (read_file(repo, path).get("content") or ""):
        # re-read once for accurate error
        cur = read_file(repo, path)
        if not cur.get("ok"):
            return {"ok": False, "error": cur.get("error")}
        return {"ok": False, "error": "old string not found"}
    try:
        target = _safe_path(repo, path)
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    original = target.read_text(encoding="utf-8")
    updated = original.replace(old, new, 1)
    target.write_text(updated, encoding="utf-8")
    diff = "".join(
        difflib.unified_diff(
            original.splitlines(True), updated.splitlines(True),
            fromfile=f"a/{path}", tofile=f"b/{path}",
        )
    )
    return {"ok": True, "path": path, "diff": diff[:8000]}
