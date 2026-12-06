"""Repository-aware plan/execute loop. Original to IssuePilot."""

from __future__ import annotations

import json
import pathlib

from . import config, llm, testrunner, tools

MAX_STEPS = 12


def _heuristic_fix_for_line(line: str) -> str | None:
    """Try known minimal BUG-marker fixes. Returns new_line or None."""
    import re

    if "BUG:" not in line:
        return None
    candidates: list[str] = []
    # 1. off-by-one: `... + 1  # BUG...` -> drop `+ 1`
    s = re.sub(r"\s*\+\s*1(\s*(#.*)?)$", r"\1", line)
    if s != line:
        candidates.append(s.split("#")[0].rstrip() + "\n")
    # 2. double punctuation: `... + "!"  # BUG...` -> drop `+ "!"`
    s = re.sub(r"""\s*\+\s*["']!["'](\s*(#.*)?)$""", r"\1", line)
    if s != line:
        candidates.append(s.split("#")[0].rstrip() + "\n")
    # 3. wrong HTTP status: `..., 404  # BUG...` -> 200
    s = re.sub(r",\s*404(\s*(#.*)?)$", r", 200\1", line)
    if s != line:
        without_comment = s.split("#")[0].rstrip() + "\n"
        candidates.append(without_comment if without_comment.strip() else s)
    for c in candidates:
        if c.strip() and c != line:
            return c
    return None


def _heuristic_step(repo: str, issue: str, history: list[str], dry_run: bool = False) -> dict:
    """Offline fallback: fix obvious `BUG:` marker lines in demo repos."""
    files = tools.list_files(repo).get("files", [])
    if not history or not any("list_files" in h for h in history):
        return {"tool": "list_files"}
    # read first few non-test python files to gather context
    reads = [h for h in history if "read_file" in h]
    source_files = [f for f in files if f.endswith(".py") and "test" not in f]
    if len(reads) < min(2, len(source_files)):
        seen = str(history)
        for f in source_files:
            if f not in seen:
                return {"tool": "read_file", "path": f}
        # fall back to any unread py file
        for f in files:
            if f not in seen and f.endswith(".py"):
                return {"tool": "read_file", "path": f}
    # naive fix: first BUG: line with a known pattern wins
    # In dry-run mode never propose the same edit twice (file is unchanged).
    prior_edits = [
        h for h in history if '"edit_file"' in h or "'edit_file'" in h or "edit_file" in h
    ]
    if dry_run and prior_edits:
        if not any("run_tests" in h for h in history):
            return {"tool": "run_tests", "command": "pytest -q"}
        return {
            "tool": "finish",
            "summary": "dry-run preview complete; no files written "
            "(use --patch/--json to review diff)",
        }
    for f in source_files:
        cur = tools.read_file(repo, f)
        content = cur.get("content", "") if cur.get("ok") else ""
        if "BUG:" not in content:
            continue
        for line in content.splitlines():
            new_line = _heuristic_fix_for_line(line)
            if new_line:
                old = line + "\n" if (line + "\n") in content else line
                return {"tool": "edit_file", "path": f, "old": old, "new": new_line}
        # BUG marker present but no known pattern — surface it instead of looping
        return {
            "tool": "finish",
            "summary": f"heuristic: BUG marker in {f} has no auto-fix; manual edit needed",
        }
    if not any("run_tests" in h for h in history):
        return {"tool": "run_tests", "command": "pytest -q"}
    return {"tool": "finish", "summary": "heuristic pass complete; review diff and test output"}


def _truncate(text: str, limit: int = 6000) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n...[truncated {len(text) - limit} chars]"


def _parse_json(text: str) -> dict:
    text = text.strip()
    # Strip markdown fences robustly: ```json ... ``` or ``` ... ```
    if text.startswith("```"):
        lines = text.splitlines()
        # drop opening fence
        lines = lines[1:]
        # drop closing fence
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
        # A bare 'json' word on its own line (some models emit it oddly)
        if text.lower().startswith("json\n") or text.lower().startswith("json "):
            text = text[4:].strip()
    return json.loads(text)


def validate_call(call: object) -> str | None:
    """Strict schema check for LLM/heuristic tool calls. Returns error or None if valid."""
    if not isinstance(call, dict):
        return "tool call must be a JSON object"
    name = call.get("tool")
    if not isinstance(name, str) or not name:
        return "missing 'tool' name"
    if name == "list_files":
        pat = call.get("pattern", "**/*.py")
        if not isinstance(pat, str) or not pat:
            return "list_files.pattern must be a non-empty string"
        return None
    if name == "read_file":
        if not isinstance(call.get("path"), str) or not call.get("path"):
            return "read_file.path must be a non-empty string"
        return None
    if name == "edit_file":
        for k in ("path", "old", "new"):
            if k not in call:
                return f"edit_file missing required field: {k}"
        if not isinstance(call.get("path"), str) or not call.get("path"):
            return "edit_file.path must be a non-empty string"
        if not isinstance(call.get("old"), str) or not call.get("old"):
            return "edit_file.old must be a non-empty string"
        if not isinstance(call.get("new"), str):
            return "edit_file.new must be a string"
        return None
    if name == "run_tests":
        cmd = call.get("command", "pytest -q")
        if not isinstance(cmd, str) or not cmd.strip():
            return "run_tests.command must be a non-empty string"
        return None
    if name == "finish":
        if not isinstance(call.get("summary"), str) or not call.get("summary", "").strip():
            return "finish.summary must be a non-empty string"
        return None
    return f"unknown tool: {name}"


def run(
    repo: str,
    issue: str,
    max_steps: int = MAX_STEPS,
    use_llm: bool = True,
    test_command: str = "pytest -q",
    timeout: int = 120,
    model: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    llm_timeout: int | None = None,
    llm_retries: int | None = None,
    dry_run: bool = False,
    max_bytes: int | None = None,
) -> dict:
    repo = str(pathlib.Path(repo).resolve())
    transcript: list[dict] = []
    history_slim: list[str] = []

    settings = config.load(
        max_steps=max_steps,
        timeout=timeout,
        model=model,
        base_url=base_url,
        api_key=api_key,
        llm_timeout=llm_timeout,
        llm_retries=llm_retries,
    )
    llm_available = use_llm and bool(settings.api_key)
    if use_llm and not llm_available:
        history_slim.append(
            '{"note": "llm requested but no API key; using heuristic offline mode"}'
        )
    issue_capped = _truncate(issue, 4000)
    messages = (
        [
            {"role": "system", "content": llm.SYSTEM},
            {
                "role": "user",
                "content": f"REPO: {repo}\nISSUE:\n{issue_capped}\nBegin with list_files.",
            },
        ]
        if llm_available
        else []
    )

    cfg = {"model": settings.model, "base_url": settings.base_url, "api_key": settings.api_key}

    for _step in range(max_steps):
        if messages:
            try:
                raw = llm.chat(
                    messages,
                    cfg["model"],
                    cfg["base_url"],
                    cfg["api_key"],
                    timeout=settings.llm_timeout,
                    retries=settings.llm_retries,
                )
            except Exception as e:
                call = {"tool": "finish", "summary": f"llm error, aborting: {e}"}
                transcript.append({"call": call, "result": {"ok": True}})
                return {"ok": True, "summary": call["summary"], "transcript": transcript}
            try:
                call = _parse_json(raw)
            except Exception as e:
                res = {"ok": False, "error": f"invalid JSON from LLM: {e}"}
                transcript.append({"call": {"tool": "?raw", "raw": raw[:1000]}, "result": res})
                history_slim.append(f"invalid-json: {e}")
                messages.append({"role": "assistant", "content": raw[:2000]})
                messages.append(
                    {
                        "role": "user",
                        "content": "RESULT:\n"
                        + _truncate(json.dumps(res), 2000)
                        + "\nReply with ONE valid JSON tool call.",
                    }
                )
                continue
        else:
            call = _heuristic_step(repo, issue_capped, history_slim, dry_run=dry_run)

        err = validate_call(call)
        if err is not None:
            res = {"ok": False, "error": err}
            transcript.append(
                {"call": call if isinstance(call, dict) else {"tool": "?invalid"}, "result": res}
            )
            history_slim.append(
                json.dumps(call)[:500] if isinstance(call, dict) else "invalid-call"
            )
            if messages:
                messages.append(
                    {
                        "role": "assistant",
                        "content": json.dumps(call) if isinstance(call, dict) else str(call)[:2000],
                    }
                )
                messages.append(
                    {
                        "role": "user",
                        "content": "RESULT:\n"
                        + _truncate(json.dumps(res), 2000)
                        + "\nReply with ONE valid JSON tool call.",
                    }
                )
            continue

        name = call.get("tool", "")
        if name == "list_files":
            res = tools.list_files(repo, call.get("pattern", "**/*.py"))
        elif name == "read_file":
            res = tools.read_file(repo, call.get("path", ""), max_bytes=max_bytes)
        elif name == "edit_file":
            res = tools.edit_file(
                repo,
                call.get("path", ""),
                call.get("old", ""),
                call.get("new", ""),
                dry_run=dry_run,
            )
        elif name == "run_tests":
            res = testrunner.run_tests(
                repo,
                call.get("command", test_command),
                timeout,
                use_docker=bool(call.get("docker", False)),
            )
        elif name == "finish":
            transcript.append({"call": call, "result": {"ok": True}})
            return {"ok": True, "summary": call.get("summary", ""), "transcript": transcript}
        else:
            res = {"ok": False, "error": f"unknown tool: {name}"}

        transcript.append({"call": call, "result": res})
        history_slim.append(json.dumps(call)[:500])
        if messages:
            messages.append({"role": "assistant", "content": json.dumps(call)})
            messages.append(
                {"role": "user", "content": "RESULT:\n" + _truncate(json.dumps(res), 6000)}
            )

    return {"ok": False, "summary": "max steps reached", "transcript": transcript}
