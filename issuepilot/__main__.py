"""CLI: python -m issuepilot --repo ... --issue ..."""

from __future__ import annotations

import argparse
import pathlib
import sys

from . import diff as diffmod, evaluator, planner


def _color_diff(diff: str, use_color: bool) -> str:
    if not use_color or not diff:
        return diff
    out: list[str] = []
    for line in diff.splitlines(keepends=True):
        if line.startswith("+++") or line.startswith("---"):
            out.append(f"\x1b[1m{line}\x1b[0m")
        elif line.startswith("+"):
            out.append(f"\x1b[32m{line}\x1b[0m")
        elif line.startswith("-"):
            out.append(f"\x1b[31m{line}\x1b[0m")
        elif line.startswith("@@"):
            out.append(f"\x1b[36m{line}\x1b[0m")
        else:
            out.append(line)
    return "".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="issuepilot", description="IssuePilot: propose fixes for a natural-language issue."
    )
    ap.add_argument("--repo", required=True, help="path to target repo")
    ap.add_argument("--issue", required=True, help="issue text or path to markdown file")
    ap.add_argument("--tests", default="pytest -q", help="test command")
    ap.add_argument("--max-steps", type=int, default=12)
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--no-llm", action="store_true", help="offline heuristic mode")
    ap.add_argument("--model", default=None, help="LLM model override (else ISSUEPILOT_MODEL)")
    ap.add_argument("--base-url", default=None, help="LLM base URL override (else OPENAI_BASE_URL)")
    ap.add_argument("--llm-timeout", type=int, default=None, help="per-LLM-call timeout in seconds")
    ap.add_argument(
        "--llm-retries", type=int, default=None, help="LLM retry count on transient errors"
    )
    ap.add_argument("--report", default=None, help="write JSON eval report to this path")
    ap.add_argument(
        "--patch", default=None, help="write git diff (or transcript-diff fallback) to this path"
    )
    ap.add_argument("--json", default=None, help="write full transcript JSON to this path")
    ap.add_argument(
        "--runs", type=int, default=1, help="eval repeat count for pass-rate (default 1)"
    )
    ap.add_argument(
        "--before-after", action="store_true", help="eval via git stash before/after comparison"
    )
    ap.add_argument(
        "--spec", default=None, help="eval spec YAML/JSON with fail_to_pass/pass_to_pass test ids"
    )
    ap.add_argument(
        "--docker",
        action="store_true",
        help="run tests inside docker sandbox when available (else local fallback)",
    )
    ap.add_argument("--dry-run", action="store_true", help="compute edits without writing files")
    ap.add_argument(
        "--max-bytes", type=int, default=None, help="override read_file size cap in bytes"
    )
    ap.add_argument("--verbose", action="store_true", help="print full test output per step")
    ap.add_argument(
        "--quiet", action="store_true", help="only print OK/SUMMARY (+ explicit artifacts)"
    )
    ap.add_argument("--no-color", action="store_true", help="disable ANSI diff colors")
    args = ap.parse_args(argv)

    issue = args.issue
    p = pathlib.Path(args.issue)
    if p.is_file():
        issue = p.read_text(encoding="utf-8")

    result = planner.run(
        repo=args.repo,
        issue=issue,
        max_steps=args.max_steps,
        use_llm=not args.no_llm,
        test_command=args.tests,
        timeout=args.timeout,
        model=args.model,
        base_url=args.base_url,
        llm_timeout=args.llm_timeout,
        llm_retries=args.llm_retries,
        dry_run=args.dry_run,
        max_bytes=args.max_bytes,
    )
    use_color = not args.no_color and sys.stdout.isatty()
    if args.quiet:
        print(f"OK: {result['ok']}\nSUMMARY: {result['summary']}")
    else:
        print(f"OK: {result['ok']}\nSUMMARY: {result['summary']}")
        if args.dry_run:
            print("DRY-RUN: no files were written (diffs only)")
    if args.docker:
        import shutil

        if shutil.which("docker") is None:
            print("DOCKER: docker binary not found; using local runner (fallback)")
        else:
            print("DOCKER: sandbox enabled (python:3.13-slim, --network none, /work mount)")
    if args.json:
        import json

        jp = pathlib.Path(args.json)
        if not jp.is_absolute():
            jp = pathlib.Path(args.repo).resolve() / jp
        jp.parent.mkdir(parents=True, exist_ok=True)
        jp.write_text(json.dumps(result, indent=2), encoding="utf-8")
        if not args.quiet:
            print(f"JSON transcript written to {jp}")
    if args.report or args.spec:
        from . import testrunner as _tr

        eval_kwargs = {"runs": args.runs}
        if args.docker:
            # Re-run the final state inside docker for the report when requested.
            rep_d = _tr.run_tests(args.repo, args.tests, args.timeout, use_docker=True)
            if not args.quiet:
                print(f"EVAL docker sandbox={rep_d.get('sandbox', 'docker')} ok={rep_d.get('ok')}")
        if args.before_after:
            rep = evaluator.evaluate_before_after(
                args.repo,
                args.tests,
                args.timeout,
                args.report,
            )
            if not args.quiet:
                rep_path = rep.get("report_path", args.report)
                print(f"EVAL mode=before/after ok={rep.get('ok')} report={rep_path}")
        else:
            rep = evaluator.evaluate(
                args.repo, args.tests, args.timeout, args.report, **eval_kwargs
            )
            if not args.quiet:
                rpath = rep.get("report_path", args.report)
                print(
                    f"EVAL ok={rep['ok']} summary={rep['summary']} "
                    f"pass_rate={rep.get('pass_rate')} report={rpath}"
                )
        if args.spec:
            spec_rep = evaluator.check_spec(args.repo, args.spec, args.tests, args.timeout)
            print(
                f"SPEC ok={spec_rep['ok']} fail_to_pass={spec_rep['fail_to_pass']} "
                f"pass_to_pass={spec_rep['pass_to_pass']} missing={spec_rep.get('missing', [])}"
            )
            if not spec_rep["ok"]:
                return 1
    if args.patch:
        d = diffmod.git_diff(args.repo, args.patch, transcript=result.get("transcript"))
        if not args.quiet:
            print(
                f"PATCH ok={d['ok']} path={d.get('path', args.patch)} len={len(d.get('diff', ''))}"
            )
    if args.quiet:
        return 0 if result["ok"] else 1
    detected: list[str] = []
    for step in result["transcript"]:
        call, res = step["call"], step["result"]
        if call.get("tool") == "read_file" and res.get("ok"):
            for line in str(res.get("content", "")).splitlines():
                if "BUG:" in line:
                    detected.append(f"BUG DETECTED in {call.get('path')}: {line.strip()}")
    if detected and not args.quiet:
        print(f"\nBUGS DETECTED: {len(detected)}")
        for line in detected:
            print(line)
    for i, step in enumerate(result["transcript"], 1):
        call, res = step["call"], step["result"]
        status = res.get("ok", "?")
        extra = ""
        if call.get("tool") == "edit_file" and res.get("ok"):
            extra = "\n" + _color_diff(res.get("diff", "")[:2000], use_color)
        if call.get("tool") == "run_tests":
            out = str(res.get("output", ""))
            extra = "\n" + (out if args.verbose else out[-2000:])
        print(f"\n--- step {i} {call} -> ok={status}{extra}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
