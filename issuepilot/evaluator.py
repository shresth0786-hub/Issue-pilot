"""Original evaluator: before/after test comparison + JSON report (stdlib only)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import testrunner


def _parse_pytest_summary(output: str) -> dict:
    m = re.search(r"(\d+)\s+passed", output)
    passed = int(m.group(1)) if m else 0
    m = re.search(r"(\d+)\s+failed", output)
    failed = int(m.group(1)) if m else 0
    m = re.search(r"(\d+)\s+error", output)
    errors = int(m.group(1)) if m else 0
    return {"passed": passed, "failed": failed, "errors": errors}


def evaluate(repo: str, test_command: str = "pytest -q", timeout: int = 120,
             report_path: str | None = None) -> dict:
    """Run tests once and write a small JSON report. Returns the report dict."""
    res = testrunner.run_tests(repo, test_command, timeout)
    summary = _parse_pytest_summary(res.get("output", ""))
    report = {
        "repo": str(Path(repo).resolve()),
        "command": test_command,
        "ok": bool(res.get("ok")),
        "returncode": res.get("returncode"),
        "summary": summary,
        "output_tail": str(res.get("output", ""))[-4000:],
    }
    if report_path:
        out = Path(report_path)
        if not out.is_absolute():
            out = Path(repo).resolve() / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2), encoding="utf-8")
        report["report_path"] = str(out)
    return report
