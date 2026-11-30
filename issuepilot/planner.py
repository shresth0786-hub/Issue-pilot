"""Repository-aware plan/execute loop. Original to IssuePilot."""
from __future__ import annotations

import json
import pathlib

from . import llm, testrunner, tools

MAX_STEPS = 12


def _heuristic_step(repo: str, issue: str, history: list[str]) -> dict:
    """Offline fallback: look for obvious off-by-one / typo markers in demo repos."""
    files = tools.list_files(repo).get("files", [])
    if not history:
        return {"tool": "list_files"}
    # read first few python files to gather context
    reads = [h for h in history if "read_file" in h]
    if len(reads) < min(2, len(files)):
        for f in files:
            if f not in str(history) and f.endswith(".py") and "test" not in f:
                return {"tool": "read_file", "path": f}
    # naive fix attempt only for demo marker: 'BUG:' comment line
    for f in files:
        if "test" in f or not f.endswith(".py"):
            continue
        cur = tools.read_file(repo, f)
        content = cur.get("content", "") if cur.get("ok") else ""
        if "BUG:" in content:
            for line in content.splitlines():
                if "BUG:" in line:
                    fixed = line.split("BUG:")[0].rstrip() + "\n"
                    # e.g. demo has `return total + 1  # BUG: ...` -> strip `+ 1`
                    old = line + "\n" if (line + "\n") in content else line
                    # generic: drop trailing '+ 1' before comment
                    import re
                    new_line = re.sub(r"\s*\+\s*1(\s*(#.*)?)$", r"\1", line)
                    new_line = new_line.split("#")[0].rstrip() + "\n"
                    if new_line.strip():
                        return {"tool": "edit_file", "path": f, "old": old, "new": new_line}
            break
    if not any("run_tests" in h for h in history):
        return {"tool": "run_tests", "command": "pytest -q"}
    return {"tool": "finish", "summary": "heuristic pass complete; review diff and test output"}


def _parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        # drop optional 'json' fence header
        if text.lstrip().startswith("json"):
            text = text.lstrip()[4:]
    return json.loads(text)


def run(repo: str, issue: str, max_steps: int = MAX_STEPS, use_llm: bool = True,
        test_command: str = "pytest -q", timeout: int = 120) -> dict:
    repo = str(pathlib.Path(repo).resolve())
    transcript: list[dict] = []
    history_slim: list[str] = []

    cfg = llm.defaults()
    messages = [
        {"role": "system", "content": llm.SYSTEM},
        {"role": "user", "content": f"REPO: {repo}\nISSUE:\n{issue}\nBegin with list_files."},
    ] if (use_llm and llm.enabled()) else []

    for _step in range(max_steps):
        if messages:
            try:
                raw = llm.chat(messages, cfg["model"], cfg["base_url"], cfg["api_key"])
                call = _parse_json(raw)
            except Exception as e:
                call = {"tool": "finish", "summary": f"llm error, aborting: {e}"}
        else:
            call = _heuristic_step(repo, issue, history_slim)

        name = call.get("tool", "")
        if name == "list_files":
            res = tools.list_files(repo)
        elif name == "read_file":
            res = tools.read_file(repo, call.get("path", ""))
        elif name == "edit_file":
            res = tools.edit_file(repo, call.get("path", ""), call.get("old", ""), call.get("new", ""))
        elif name == "run_tests":
            res = testrunner.run_tests(repo, call.get("command", test_command), timeout)
        elif name == "finish":
            transcript.append({"call": call, "result": {"ok": True}})
            return {"ok": True, "summary": call.get("summary", ""), "transcript": transcript}
        else:
            res = {"ok": False, "error": f"unknown tool: {name}"}

        transcript.append({"call": call, "result": res})
        history_slim.append(json.dumps(call)[:500])
        if messages:
            messages.append({"role": "assistant", "content": json.dumps(call)})
            messages.append({"role": "user", "content": "RESULT:\n" + json.dumps(res)[:6000]})

    return {"ok": False, "summary": "max steps reached", "transcript": transcript}
