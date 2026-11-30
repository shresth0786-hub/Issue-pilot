# IssuePilot

**IssuePilot** is an original, experimental coding agent that accepts a natural-language software issue and uses repository-aware LLM planning, editing, and test feedback to propose fixes.

Focused scope: small Python bug fixes (e.g. Flask apps, utility modules). It inspects a repo, makes minimal edits, and runs tests to verify.

> Inspired by [SWE-agent](https://github.com/SWE-agent/SWE-agent) (MIT, © 2024 John Yang et al.). IssuePilot shares no code, prompts, or assets with SWE-agent — see `ATTRIBUTION.md`. It uses its own tool protocol, planner, and test runner.

## Quick start

```bash
pip install -e .
python -m issuepilot --repo ./examples/demo_bug --issue ./examples/example_issue.md --tests "pytest -q"
```

Offline demo (no API key, uses heuristic planner):

```bash
python -m issuepilot --repo ./examples/demo_bug --issue ./examples/example_issue.md --no-llm --tests "pytest -q"
```

## How it works

1. **Inspect** — `list_files` + `read_file` to build repo context (respects `.gitignore`-style skips, size caps).
2. **Plan** — LLM (or `--no-llm` heuristic) proposes a JSON tool call per step:
   `read_file | list_files | edit_file | run_tests | finish`
3. **Edit** — `edit_file` applies unified search/replace with backup and diff preview.
4. **Verify** — `run_tests` executes pytest in a subprocess sandbox with timeout, captures pass/fail.

All implementation is original in `issuepilot/` (~400 lines). Tests in `tests/`.

## Configuration

* `--model` : OpenAI-compatible model name (default: `gpt-4o-mini`)
* `--base-url` / `OPENAI_BASE_URL`, `OPENAI_API_KEY` : for custom providers
* `--no-llm` : run without network, for demos and CI
* `--max-steps` (default 12), `--timeout` per test run (default 120s)

## Tests

```bash
pip install -e ".[dev]"
pytest -q
```

## License

MIT © 2026 Shresth786. See `LICENSE`. Attribution details in `ATTRIBUTION.md`.
