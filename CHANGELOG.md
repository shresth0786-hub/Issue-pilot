# Changelog

## 0.2.0 — Polish release
- LLM: retry/backoff (`ISSUEPILOT_LLM_TIMEOUT`, `ISSUEPILOT_LLM_RETRIES`), `--model/--base-url/--llm-timeout/--llm-retries`, strict tool-call validation, invalid-JSON feedback loop, 4k issue / 6k result truncation.
- Planner/tools: `list_files` pattern passthrough, `read_file --max-bytes`, `edit_file --dry-run`, multi-file patch via transcript, per-call `run_tests.docker`.
- Runner: POSIX/Windows `shlex` fix, `python -m pytest` allowed, `use_docker` sandbox (`python:3.13-slim`, `--network none`, `/work` mount) with local fallback.
- Evaluator: extended summary (`skipped/xfailed/xpassed/total`), `baseline` regression flag, `runs`/`pass_rate`/`ok_any`, `evaluate_before_after` via git stash, `load_spec`/`check_spec` (`fail_to_pass`/`pass_to_pass`), `pass_at_k`.
- CLI: `--json/--report/--patch/--spec/--before-after/--runs/--docker/--dry-run/--max-bytes/--verbose/--quiet/--no-color`.
- Examples: `flask_bug/` + `example_issue_flask.md`, `eval_specs/demo_bug.yaml` + `flask_bug.yaml`, `docker/sandbox.Dockerfile`.
- Tests: 27+ covering config, LLM delegate, diff fallback, heuristic flask fix, max-steps, fences, large file, empty old, patterns, missing repo, timeout, skipped parsing, regression, pass-rate.
- Docs/infra: `README` flags + docker/spec sections, `CONTRIBUTING.md`, issue/PR templates, `pyproject` ruff + coverage, CI matrix `3.10–3.13` + smoke run, `.pre-commit-config.yaml`.

## 0.1.0 — Initial experimental agent
- Plan/execute loop, JSON tools (`list/read/edit/run/finish`), sandboxed pytest runner, heuristic `--no-llm` demo fix, dotenv config, evaluator + diff exporter, CI.
