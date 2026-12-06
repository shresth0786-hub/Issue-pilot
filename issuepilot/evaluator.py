"""Original evaluator: test comparison + JSON report (stdlib only)."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from . import testrunner


def _parse_pytest_summary(output: str) -> dict:
    def _n(word: str) -> int:
        m = re.search(rf"(\d+)\s+{word}\b", output)
        return int(m.group(1)) if m else 0

    passed = _n("passed")
    failed = _n("failed")
    errors = _n("error") or _n("errors")
    skipped = _n("skipped") or _n("skip") or _n("skips")
    xfailed = _n("xfailed")
    xpassed = _n("xpassed")
    total = passed + failed + errors + skipped
    return {
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "skipped": skipped,
        "xfailed": xfailed,
        "xpassed": xpassed,
        "total": total,
    }


def _git_stash_roundtrip(repo: str, test_command: str, timeout: int) -> dict | None:
    """Best-effort before/after: stash, run baseline, pop, run after.

    Returns None if repo is not git or stash fails. Never leaves a stash behind.
    """
    rp = Path(repo).resolve()
    try:
        stash = subprocess.run(
            ["git", "stash", "push", "-m", "issuepilot-eval-baseline", "--include-untracked"],
            cwd=str(rp),
            capture_output=True,
            text=True,
            timeout=30,
        )
        if stash.returncode != 0:
            return None
        stashed = "No local changes" not in (stash.stdout + stash.stderr)
        try:
            before = testrunner.run_tests(str(rp), test_command, timeout)
        finally:
            if stashed:
                subprocess.run(
                    ["git", "stash", "pop"], cwd=str(rp), capture_output=True, text=True, timeout=30
                )
        after = testrunner.run_tests(str(rp), test_command, timeout)
        return {"before": before, "after": after}
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None


def evaluate(
    repo: str,
    test_command: str = "pytest -q",
    timeout: int = 120,
    report_path: str | None = None,
    baseline: dict | None = None,
    runs: int = 1,
) -> dict:
    """Run tests (optionally N times for pass-rate) and write a small JSON report.

    - `baseline`: optional prior summary dict (e.g. from a pre-fix run) for
      regression comparison; adds `regression: bool`.
    - `runs`: repeat the command up to N times; `pass_rate` = ok_runs / runs.
      Stops early on first failure unless runs == 1 behaviour is needed verbatim.
    Returns the report dict.
    """
    runs = max(1, int(runs))
    results = [testrunner.run_tests(repo, test_command, timeout) for _ in range(runs)]
    # For pass@k style use: ok if any run passed; pass_rate tracks flakiness.
    ok_runs = sum(1 for r in results if r.get("ok"))
    res = results[-1]
    summary = _parse_pytest_summary(res.get("output", ""))
    report = {
        "repo": str(Path(repo).resolve()),
        "command": test_command,
        "ok": bool(res.get("ok")),
        "ok_any": ok_runs > 0,
        "pass_rate": ok_runs / runs,
        "runs": runs,
        "returncode": res.get("returncode"),
        "summary": summary,
        "output_tail": str(res.get("output", ""))[-4000:],
    }
    if baseline is not None:
        reg = bool(
            summary.get("failed", 0) > int(baseline.get("failed", 0))
            or summary.get("errors", 0) > int(baseline.get("errors", 0))
        )
        report["baseline"] = baseline
        report["regression"] = reg
    if report_path:
        out = Path(report_path)
        if not out.is_absolute():
            out = Path(repo).resolve() / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2), encoding="utf-8")
        report["report_path"] = str(out)
    return report


def evaluate_before_after(
    repo: str, test_command: str = "pytest -q", timeout: int = 120, report_path: str | None = None
) -> dict:
    """Before/after comparison via git stash when possible, else single after-run."""
    pair = _git_stash_roundtrip(repo, test_command, timeout)
    if pair is None:
        single = evaluate(repo, test_command, timeout, report_path=None)
        report = {
            "repo": str(Path(repo).resolve()),
            "command": test_command,
            "mode": "after-only (no git stash baseline)",
            "after": {"ok": single["ok"], "summary": single["summary"]},
            "ok": single["ok"],
            "summary": single["summary"],
        }
    else:
        before_sum = _parse_pytest_summary(pair["before"].get("output", ""))
        after_sum = _parse_pytest_summary(pair["after"].get("output", ""))
        regression = bool(
            after_sum["failed"] > before_sum["failed"] or after_sum["errors"] > before_sum["errors"]
        )
        fixed = bool(pair["after"].get("ok") and not pair["before"].get("ok"))
        report = {
            "repo": str(Path(repo).resolve()),
            "command": test_command,
            "mode": "before/after via git stash",
            "before": {"ok": pair["before"].get("ok"), "summary": before_sum},
            "after": {"ok": pair["after"].get("ok"), "summary": after_sum},
            "fixed": fixed,
            "regression": regression,
            "ok": pair["after"].get("ok"),
            "summary": after_sum,
        }
    if report_path:
        out = Path(report_path)
        if not out.is_absolute():
            out = Path(repo).resolve() / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2), encoding="utf-8")
        report["report_path"] = str(out)
    return report


def pass_at_k(n: int, c: int, k: int) -> float:
    """Unbiased pass@k estimate (Chen et al.): 1 - C(n-c, k) / C(n, k)."""
    import math

    if c <= 0:
        return 0.0
    n, c, k = int(n), int(c), int(k)
    if k <= 0 or n <= 0 or c > n or k > n:
        if k <= c and c > 0 and k <= n:
            return 1.0 if k <= c else 0.0
        return 1.0 if c >= n else 0.0
    if n - c < k:
        return 1.0
    return 1.0 - math.comb(n - c, k) / math.comb(n, k)


def load_spec(spec_path: str) -> dict:
    """Load an eval spec (JSON, or minimal YAML subset without extra deps).

    Spec keys: fail_to_pass: [test ids], pass_to_pass: [test ids], test_command: str.
    """
    text = Path(spec_path).read_text(encoding="utf-8")
    s = text.strip()
    if s.startswith("{"):
        data = json.loads(text)
    else:  # tiny YAML subset: `key:` + `- item` lines or `key: value`
        data = {}
        cur: str | None = None
        for raw in text.splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("- "):
                if cur:
                    data.setdefault(cur, []).append(line[2:].strip().strip('"').strip("'"))
                continue
            if ":" in line:
                k, _, v = line.partition(":")
                k, v = k.strip(), v.strip().strip('"').strip("'")
                if v in ("", "[]"):
                    data[k] = []
                    cur = k
                elif v.startswith("["):
                    data[k] = [
                        i.strip().strip('"').strip("'")
                        for i in v.strip("[]").split(",")
                        if i.strip()
                    ]
                    cur = None
                else:
                    data[k] = v
                    cur = None
    return {
        "fail_to_pass": list(data.get("fail_to_pass", []) or []),
        "pass_to_pass": list(data.get("pass_to_pass", []) or []),
        "test_command": data.get("test_command", "pytest -v"),
    }


def _collect_test_results(output: str) -> dict:
    """Parse `pytest -v` lines like `test_a.py::test_x PASSED` into {id: bool}."""
    results: dict[str, bool] = {}
    for line in output.splitlines():
        m = re.search(r"(\S+::\S+)\s+(PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS)\b", line)
        if m:
            tid, status = m.group(1), m.group(2)
            results[tid] = status in ("PASSED", "XFAIL")
    return results


def check_spec(
    repo: str, spec_path: str, test_command: str | None = None, timeout: int = 120
) -> dict:
    """Run tests verbosely and check FAIL_TO_PASS / PASS_TO_PASS ids from a spec file."""
    spec = load_spec(spec_path)
    cmd = test_command or spec.get("test_command", "pytest -v")
    # Ensure verbose output so individual test ids are visible.
    if "pytest" in cmd and "-v" not in cmd and "-q" not in cmd:
        cmd = cmd + " -v"
    elif "pytest -q" in cmd:
        cmd = cmd.replace("pytest -q", "pytest -v")
    res = testrunner.run_tests(repo, cmd, timeout)
    got = _collect_test_results(res.get("output", ""))
    ftp = {t: bool(got.get(t, False)) for t in spec["fail_to_pass"]}
    ptp = {t: bool(got.get(t, False)) for t in spec["pass_to_pass"]}
    missing = [t for t in list(spec["fail_to_pass"]) + list(spec["pass_to_pass"]) if t not in got]
    ok = bool(ftp and all(ftp.values()) and all(ptp.values()))
    return {
        "ok": ok,
        "fail_to_pass": ftp,
        "pass_to_pass": ptp,
        "missing": missing,
        "returncode": res.get("returncode"),
        "output_tail": str(res.get("output", ""))[-4000:],
    }
