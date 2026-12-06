from issuepilot import evaluator, llm, planner, testrunner, tools


def test_llm_chat_posts_without_urllib_error(monkeypatch):
    import json
    import urllib.request

    class FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps(
                {"choices": [{"message": {"content": '{"tool": "finish", "summary": "ok"}'}}]}
            ).encode()

    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: FakeResp())
    out = llm.chat([{"role": "user", "content": "hi"}], "m", "http://x", "k", timeout=5, retries=0)
    assert '"finish"' in out


def test_validate_call_ok():
    assert planner.validate_call({"tool": "list_files"}) is None
    assert planner.validate_call({"tool": "list_files", "pattern": "**/*.txt"}) is None
    assert planner.validate_call({"tool": "read_file", "path": "a.py"}) is None
    assert (
        planner.validate_call({"tool": "edit_file", "path": "a.py", "old": "x", "new": "y"}) is None
    )
    assert planner.validate_call({"tool": "run_tests", "command": "pytest -q"}) is None
    assert planner.validate_call({"tool": "finish", "summary": "done"}) is None


def test_validate_call_bad():
    assert planner.validate_call({}) is not None
    assert planner.validate_call({"tool": "nope"}) is not None
    assert planner.validate_call({"tool": "read_file"}) is not None
    assert planner.validate_call({"tool": "edit_file", "path": "a"}) is not None
    assert planner.validate_call({"tool": "finish", "summary": "  "}) is not None


def test_truncate():
    assert planner._truncate("abc", 10) == "abc"
    assert "truncated" in planner._truncate("x" * 100, 10)


def test_dry_run_writes_nothing(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n")
    r = tools.edit_file(str(tmp_path), "a.py", "x = 1\n", "x = 2\n", dry_run=True)
    assert r["ok"] and r.get("dry_run") is True
    assert (tmp_path / "a.py").read_text() == "x = 1\n"
    assert "x = 2" in r["diff"]


def test_read_file_max_bytes(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n")
    assert tools.read_file(str(tmp_path), "a.py", max_bytes=3)["ok"] is False
    assert tools.read_file(str(tmp_path), "a.py", max_bytes=100)["ok"] is True


def test_planner_dry_run(tmp_path):
    (tmp_path / "calc.py").write_text("def t(xs):\n    return sum(xs) + 1  # BUG: x\n")
    (tmp_path / "test_c.py").write_text(
        "from calc import t\ndef test_t():\n    assert t([1]) == 1\n"
    )
    res = planner.run(str(tmp_path), "fix", max_steps=6, use_llm=False, dry_run=True)
    assert res["ok"] is True
    assert "+ 1" in (tmp_path / "calc.py").read_text()  # unchanged


def test_planner_invalid_llm_json_recovers(tmp_path, monkeypatch):
    from issuepilot import llm

    (tmp_path / "a.py").write_text("x = 1\n")
    calls = iter(["not json at all", '{"tool": "finish", "summary": "recovered"}'])
    monkeypatch.setattr(llm, "chat", lambda *a, **k: next(calls))
    monkeypatch.setattr(llm, "enabled", lambda: True)
    res = planner.run(str(tmp_path), "hi", max_steps=4, use_llm=True)
    assert res["ok"] is True and res["summary"] == "recovered"


def test_spec_and_pass_at_k(tmp_path):
    (tmp_path / "test_ok.py").write_text("def test_a():\n    assert True\n")
    spec = tmp_path / "spec.json"
    import json as _json

    spec.write_text(_json.dumps({"fail_to_pass": ["test_ok.py::test_a"], "pass_to_pass": []}))
    rep = evaluator.check_spec(str(tmp_path), str(spec), "pytest -v")
    assert rep["ok"] is True
    assert rep["fail_to_pass"] == {"test_ok.py::test_a": True}
    assert evaluator.pass_at_k(10, 0, 1) == 0.0
    assert evaluator.pass_at_k(5, 5, 2) == 1.0
    assert 0.0 < evaluator.pass_at_k(10, 5, 2) < 1.0


def test_docker_fallback_without_binary(tmp_path, monkeypatch):
    import shutil

    (tmp_path / "test_ok.py").write_text("def test_ok():\n    assert True\n")
    monkeypatch.setattr(shutil, "which", lambda *a, **k: None)
    r = testrunner.run_tests(str(tmp_path), "pytest -q", timeout=60, use_docker=True)
    assert r["ok"] is True
    assert r.get("sandbox", "").startswith("local-fallback")


def test_cli_quiet_and_dry_run(tmp_path):
    from issuepilot.__main__ import main

    (tmp_path / "calc.py").write_text("def t(xs):\n    return sum(xs) + 1  # BUG: x\n")
    (tmp_path / "test_c.py").write_text(
        "from calc import t\ndef test_t():\n    assert t([1]) == 1\n"
    )
    rc = main(
        [
            "--repo",
            str(tmp_path),
            "--issue",
            "fix",
            "--no-llm",
            "--quiet",
            "--dry-run",
            "--tests",
            "pytest -q",
        ]
    )
    assert rc == 0
    assert "+ 1" in (tmp_path / "calc.py").read_text()
