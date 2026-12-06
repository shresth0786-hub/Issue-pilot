<p align="center">
  <img src="assets/banner.svg" alt="IssuePilot — inspect, fix, verify" width="100%" />
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-green.svg?style=flat-square" alt="MIT License" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-blue?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+" /></a>
  <img src="https://img.shields.io/badge/Version-0.2.0-0f172a?style=flat-square" alt="Version 0.2.0" />
  <img src="https://img.shields.io/badge/Tests-37_passed-brightgreen?style=flat-square" alt="Tests passing" />
  <img src="https://img.shields.io/badge/PRs-welcome-cyan?style=flat-square" alt="PRs welcome" />
</p>

<p align="center"><b>IssuePilot</b> is an original, experimental coding agent that turns a natural-language issue into a minimal, test-verified patch.</p>
<p align="center">Narrow scope: small Python bug fixes (Flask apps, utils). No heavy infra — inspect, edit, run tests.</p>

<p align="center">
  <a href="#-quick-start">Quick start</a> ·
  <a href="#-live-demo-offline-no-api-key">Live demo</a> ·
  <a href="#-how-it-works">How it works</a> ·
  <a href="#-tool-protocol">Tools</a> ·
  <a href="#-configuration">Config</a> ·
  <a href="ATTRIBUTION.md">Attribution</a>
</p>

> Inspired by [SWE-agent](https://github.com/SWE-agent/SWE-agent) (MIT). IssuePilot shares **no code, prompts, or assets** with it — own planner, protocol, and runner. See [ATTRIBUTION.md](ATTRIBUTION.md).

---

## Why IssuePilot

| Problem with generic agents | IssuePilot approach |
|---|---|
| Broad, unpredictable edits | Minimal search/replace + diff preview |
| Opaque shell commands | Closed tool set: 4 tools + `finish`, path-escape checks |
| Slow / flaky verification | Sandboxed `pytest` runner with timeout and output caps |
| Requires API key for demo | `--no-llm` heuristic mode for CI and classrooms |
| Hard to extend | ~400 lines, typed, tested, OpenAI-compatible backend |

## Live demo (offline, no API key)

```bash
pip install -e .
python -m issuepilot --repo ./examples/demo_bug --issue ./examples/example_issue.md --no-llm --tests "pytest -q"
```

Actual output:

```
OK: True
SUMMARY: heuristic pass complete; review diff and test output

--- step 1 {'tool': 'list_files'} -> ok=?
--- step 2 {'tool': 'read_file', 'path': 'calc.py'} -> ok=True
--- step 3 {'tool': 'edit_file', ...} -> ok=True
--- a/calc.py
+++ b/calc.py
@@ -1,2 +1,2 @@
 def total(xs):
-    return sum(xs) + 1  # BUG: off by one
+    return sum(xs)

--- step 4 {'tool': 'run_tests', 'command': 'pytest -q'} -> ok=True
2 passed in 0.01s
```

Input (`examples/demo_bug/calc.py`):

```python
def total(xs):
    return sum(xs) + 1  # BUG: off by one
```

## How it works

```mermaid
flowchart LR
    A[Issue .md] --> B[Planner]
    B --> C{JSON tool call}
    C -->|list_files / read_file| D[Inspect repo]
    D --> B
    C -->|edit_file| E[Minimal patch + diff]
    E --> B
    C -->|run_tests| F[Sandbox pytest]
    F --> B
    C -->|finish| G[Summary + transcript]
    style B fill:#0f172a,stroke:#06b6d4,color:#fff
    style F fill:#052e16,stroke:#22c55e,color:#fff
    style E fill:#1e3a8a,stroke:#93c5fd,color:#fff
```

1. **Inspect** — `list_files` (`**/*.py`, skips `.git`, `__pycache__`, `venv`) + `read_file` (100 KB cap, UTF-8).
2. **Plan** — LLM returns one JSON call per turn, or heuristic planner in `--no-llm` mode.
3. **Edit** — atomic single `old -> new` replace with unified diff. Fails closed if `old` not found.
4. **Verify** — `run_tests` allows only `pytest` / `python`, `shlex`-parsed, subprocess timeout (default 120s).

## Tool protocol

| Tool | Input | Guarantees |
|---|---|---|
| `list_files` | `{"tool":"list_files"}` | Sorted, capped at 200, skips vendored dirs |
| `read_file` | `{"tool":"read_file","path":"calc.py"}` | Blocks `../` escape, size-checked |
| `edit_file` | `{"tool":"edit_file","path":"...","old":"...","new":"..."}` | One-shot replace, returns diff |
| `run_tests` | `{"tool":"run_tests","command":"pytest -q"}` | Allow-listed binaries, timeout |
| `finish` | `{"tool":"finish","summary":"..."}` | Ends loop with transcript |

## Quick start

**1. Install**

```bash
git clone https://github.com/shresth0786-hub/Issue-pilot.git
cd Issue-pilot
pip install -e ".[dev]"
```

**2. With an LLM (OpenAI-compatible)**

```bash
export OPENAI_API_KEY="sk-..."
# optional: custom provider
export OPENAI_BASE_URL="https://api.openai.com/v1"
export ISSUEPILOT_MODEL="gpt-4o-mini"

python -m issuepilot --repo /path/to/flask-app --issue bug.md --tests "pytest -q" --max-steps 12
```

**3. Offline / CI**

```bash
python -m issuepilot --repo ./examples/demo_bug --issue ./examples/example_issue.md --no-llm
pytest -q
```

## Configuration

| Flag / Env | Default | Description |
|---|---|---|
| `--repo` | — (required) | Target repository path |
| `--issue` | — (required) | Issue text or path to `.md` file |
| `--tests` | `pytest -q` | Test command (only `pytest`/`python` allowed) |
| `--max-steps` | `12` | Planner loop budget |
| `--timeout` | `120` | Seconds per test run |
| `--no-llm` | off | Heuristic mode, no network |
| `--model` / `--base-url` | env | LLM overrides (else `ISSUEPILOT_MODEL`/`OPENAI_BASE_URL`) |
| `--llm-timeout` / `--llm-retries` | `60` / `2` | Per-call timeout and retry count (env: `ISSUEPILOT_LLM_TIMEOUT`/`_RETRIES`) |
| `--json` | — | Write full transcript JSON to this path |
| `--report` | — | Write eval JSON report to this path (`--runs N` for pass-rate) |
| `--before-after` | off | Eval via `git stash` before/after comparison |
| `--spec` | — | Check `fail_to_pass`/`pass_to_pass` ids from YAML/JSON spec |
| `--patch` | — | Write `git diff` (or transcript-diff fallback) to this path |
| `--docker` | off | Run tests in `python:3.13-slim` sandbox (`--network none`, else local fallback) |
| `--dry-run` | off | Compute diffs without writing files |
| `--max-bytes` | `100000` | `read_file` size cap override |
| `--verbose` / `--quiet` / `--no-color` | off | Full test output / minimal output / plain diffs |
| `OPENAI_API_KEY` | — | Enables LLM mode |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | Custom gateway / local model |
| `ISSUEPILOT_MODEL` | `gpt-4o-mini` | Model name |

## Docker sandbox

```bash
docker build -f docker/sandbox.Dockerfile -t issuepilot-sandbox .
python -m issuepilot --repo ./examples/demo_bug --issue ./examples/example_issue.md --no-llm --docker --tests "pytest -q"
```

Container: `python:3.13-slim`, `--network none`, `<repo>:/work`. Without the docker binary the runner falls back to local with a `local-fallback` note.

## Eval specs

```bash
python -m issuepilot --repo ./examples/demo_bug --issue ./examples/example_issue.md --no-llm --spec ./examples/eval_specs/demo_bug.yaml
```

Spec files (`examples/eval_specs/*.yaml`): `fail_to_pass:` / `pass_to_pass:` test ids + `test_command: pytest -v`. Exit code is `1` when any required id is missing/failing. `evaluator.pass_at_k(n, c, k)` gives the unbiased `pass@k` estimate.

## Project structure

```
Issue-pilot/
├── assets/banner.svg          # original banner (no upstream assets)
├── issuepilot/
│   ├── __init__.py            # version
│   ├── __main__.py            # CLI (flags: model/docker/dry-run/spec/verbose/quiet/...)
│   ├── config.py              # central Settings + dotenv (single source of truth)
│   ├── planner.py             # plan/execute loop
│   ├── tools.py               # list/read/edit + safety
│   ├── testrunner.py          # sandboxed pytest
│   ├── evaluator.py           # before/after test comparison + JSON report
│   ├── diff.py                # git diff exporter + transcript patch fallback
│   └── llm.py                 # OpenAI-compatible client (delegates config to config.py)
├── tests/                     # unit + integration tests (run: pytest -q)
├── examples/
│   ├── example_issue.md / example_issue_flask.md
│   ├── demo_bug/              # buggy calc.py + passing tests after fix
│   ├── flask_bug/             # minimal Flask route bug + tests
│   └── eval_specs/            # fail_to_pass / pass_to_pass YAML specs
├── docker/sandbox.Dockerfile  # pytest sandbox image
├── CHANGELOG.md / CONTRIBUTING.md
├── ATTRIBUTION.md
├── LICENSE
└── pyproject.toml
```

## Quality gates

```bash
pytest -q              # 37 passed (testpaths=tests; examples excluded via testpaths)
python -m issuepilot --repo ./examples/demo_bug --issue ./examples/example_issue.md --no-llm
python -m issuepilot --repo ./examples/demo_bug --issue ./examples/example_issue.md --no-llm --spec ./examples/eval_specs/demo_bug.yaml
```

* No network in tests.
* No `shell=True`, no arbitrary commands.
* All file access confined to `--repo`.

## Roadmap

- [x] Flask-focused recipes (`examples/flask_bug/`)
- [x] `--json` transcript export for evaluators
- [x] Docker sandbox option (`--docker` + `docker/sandbox.Dockerfile`, local fallback)
- [x] Multi-file patch + `git diff` output (`--patch` with transcript fallback, `--dry-run`)
- [x] Pluggable evaluators (`--spec` fail/pass-to-pass, `pass_at_k`, `--before-after`, `--runs` pass-rate)

Contributions welcome — keep patches minimal and add a test. See [ATTRIBUTION.md](ATTRIBUTION.md) before copying external code.

## Citation

If you use IssuePilot in research, please cite as:

```
IssuePilot (2026). An original experimental coding agent for repository-aware
LLM planning, editing, and test feedback. https://github.com/shresth0786-hub/Issue-pilot
Inspired by SWE-agent (Yang et al., NeurIPS 2024, https://arxiv.org/abs/2405.15793).
```

## License

MIT © 2026 Shresth786. See [LICENSE](LICENSE).
