from issuepilot import evaluator, planner, testrunner, tools


def test_heuristic_fixes_flask_double_bang(tmp_path):
    (tmp_path / "app.py").write_text('def hello(n):\n    return f"Hi {n}!" + "!"  # BUG: double\n')
    (tmp_path / "test_app.py").write_text(
        "from app import hello\ndef test_h():\n    assert hello('Bob') == 'Hi Bob!'\n"
    )
    res = planner.run(str(tmp_path), "double bang", max_steps=6, use_llm=False)
    assert res["ok"] is True
    assert "!!" not in (tmp_path / "app.py").read_text()


def test_heuristic_unknown_bug_marker_finishes(tmp_path):
    (tmp_path / "a.py").write_text("x = 1  # BUG: something weird\n")
    res = planner.run(str(tmp_path), "weird", max_steps=6, use_llm=False)
    assert res["ok"] is True
    assert "manual edit" in res["summary"] or "heuristic" in res["summary"]


def test_planner_max_steps_reached(tmp_path):
    # No BUG marker and failing tests -> loops until budget exhausted
    (tmp_path / "a.py").write_text("x = 1\n")
    (tmp_path / "test_a.py").write_text("def test_f():\n    assert False\n")
    res = planner.run(str(tmp_path), "fix", max_steps=2, use_llm=False)
    assert res["ok"] is False
    assert res["summary"] == "max steps reached"


def test_parse_json_fences():
    assert planner._parse_json('{"tool": "list_files"}') == {"tool": "list_files"}
    assert planner._parse_json('```json\n{"tool": "list_files"}\n```') == {"tool": "list_files"}
    assert planner._parse_json('```\n{"tool": "finish", "summary": "s"}\n```')["tool"] == "finish"


def test_tools_large_file_blocked(tmp_path):
    big = tmp_path / "big.py"
    big.write_bytes(b"x" * (tools.MAX_FILE_BYTES + 1))
    assert tools.read_file(str(tmp_path), "big.py")["ok"] is False


def test_tools_edit_empty_old(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n")
    assert tools.edit_file(str(tmp_path), "a.py", "", "y")["ok"] is False


def test_tools_list_pattern(tmp_path):
    (tmp_path / "a.py").write_text("x=1\n")
    (tmp_path / "b.txt").write_text("hi\n")
    assert "a.py" in tools.list_files(str(tmp_path), "**/*.py")["files"]
    assert "b.txt" in tools.list_files(str(tmp_path), "**/*.txt")["files"]


def test_runner_missing_repo():
    r = testrunner.run_tests("/nonexistent-repo-xyz", "pytest -q", timeout=5)
    assert r["ok"] is False


def test_runner_python_m_pytest_allowed(tmp_path):
    (tmp_path / "test_ok.py").write_text("def test_ok():\n    assert True\n")
    r = testrunner.run_tests(str(tmp_path), "python -m pytest -q", timeout=60)
    # python -m pytest is allowed (argv[0] == python); may pass or fail on missing pytest module,
    # but must NOT be blocked.
    assert "blocked command" not in r.get("output", "")


def test_runner_timeout(tmp_path):
    (tmp_path / "test_slow.py").write_text("import time\ndef test_s():\n    time.sleep(5)\n")
    r = testrunner.run_tests(str(tmp_path), "pytest -q", timeout=1)
    assert r["ok"] is False
    assert "timeout" in r["output"].lower()


def test_evaluator_summary_skipped(tmp_path):
    s = evaluator._parse_pytest_summary("2 passed, 3 skipped, 1 failed in 0.1s")
    assert (s["passed"], s["skipped"], s["failed"]) == (2, 3, 1)


def test_evaluator_regression_flag(tmp_path):
    (tmp_path / "test_ok.py").write_text("def test_ok():\n    assert True\n")
    base = {"passed": 1, "failed": 5, "errors": 0}
    rep = evaluator.evaluate(str(tmp_path), "pytest -q", 60, baseline=base)
    assert rep["regression"] is False
    base2 = {"passed": 1, "failed": 0, "errors": 0}
    # run failing suite against clean baseline -> regression True
    (tmp_path / "test_bad.py").write_text("def test_bad():\n    assert False\n")
    rep2 = evaluator.evaluate(str(tmp_path), "pytest -q", 60, baseline=base2)
    assert rep2["regression"] is True


def test_evaluator_pass_rate(tmp_path):
    (tmp_path / "test_ok.py").write_text("def test_ok():\n    assert True\n")
    rep = evaluator.evaluate(str(tmp_path), "pytest -q", 60, runs=2)
    assert rep["pass_rate"] == 1.0
    assert rep["runs"] == 2
