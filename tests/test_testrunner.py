from issuepilot import testrunner


def test_blocked_command(tmp_path):
    r = testrunner.run_tests(str(tmp_path), "rm -rf /", timeout=5)
    assert r["ok"] is False


def test_pytest_passthrough(tmp_path):
    (tmp_path / "test_ok.py").write_text("def test_ok():\n    assert 1 + 1 == 2\n")
    r = testrunner.run_tests(str(tmp_path), "pytest -q", timeout=60)
    assert r["ok"] is True, r["output"]
