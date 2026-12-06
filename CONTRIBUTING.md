# Contributing to IssuePilot

Keep patches minimal and test-verified.

1. Setup: `pip install -e ".[dev]"` (pytest, ruff, coverage).
2. Style: stdlib only in `issuepilot/`; run `ruff check issuepilot tests`.
3. Tests: `pytest -q`. New behavior needs a test in `tests/` (see `test_extra.py` for patterns).
4. Demos: if you touch the planner/tools, verify offline:
   `python -m issuepilot --repo ./examples/demo_bug --issue ./examples/example_issue.md --no-llm --tests "pytest -q"`
5. Evaluator: for bugfix examples add/update `examples/eval_specs/<name>.yaml` (`fail_to_pass`/`pass_to_pass`).
6. Docs: update `README.md` flags table + `CHANGELOG.md` for user-facing changes.
7. No network in tests; never commit `.env` or real API keys. Use `ISSUEPILOT_NO_DOTENV=1` in tests.
8. PRs: fill the template, keep diffs focused, one feature per PR.
