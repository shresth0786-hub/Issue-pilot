"""CLI: python -m issuepilot --repo ... --issue ..."""
from __future__ import annotations

import argparse
import pathlib
import sys

from . import diff as diffmod, evaluator, planner


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="issuepilot", description="IssuePilot: propose fixes for a natural-language issue.")
    ap.add_argument("--repo", required=True, help="path to target repo")
    ap.add_argument("--issue", required=True, help="issue text or path to markdown file")
    ap.add_argument("--tests", default="pytest -q", help="test command")
    ap.add_argument("--max-steps", type=int, default=12)
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--no-llm", action="store_true", help="offline heuristic mode")
    ap.add_argument("--report", default=None, help="write JSON eval report to this path (e.g. E:\\tmp_issuepilot\\report.json)")
    ap.add_argument("--patch", default=None, help="write git diff to this path (runs git diff only if set)")
    args = ap.parse_args(argv)

    issue = args.issue
    p = pathlib.Path(args.issue)
    if p.is_file():
        issue = p.read_text(encoding="utf-8")

    result = planner.run(
        repo=args.repo, issue=issue, max_steps=args.max_steps,
        use_llm=not args.no_llm, test_command=args.tests, timeout=args.timeout,
    )
    print(f"OK: {result['ok']}\nSUMMARY: {result['summary']}")
    if args.report:
        rep = evaluator.evaluate(args.repo, args.tests, args.timeout, args.report)
        print(f"EVAL ok={rep['ok']} summary={rep['summary']} report={rep.get('report_path', args.report)}")
    if args.patch:
        d = diffmod.git_diff(args.repo, args.patch)
        print(f"PATCH ok={d['ok']} path={d.get('path', args.patch)} len={len(d.get('diff',''))}")
    for i, step in enumerate(result["transcript"], 1):
        call, res = step["call"], step["result"]
        status = res.get("ok", "?")
        extra = ""
        if call.get("tool") == "edit_file" and res.get("ok"):
            extra = "\n" + res.get("diff", "")[:2000]
        if call.get("tool") == "run_tests":
            extra = "\n" + str(res.get("output", ""))[-2000:]
        print(f"\n--- step {i} {call} -> ok={status}{extra}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
