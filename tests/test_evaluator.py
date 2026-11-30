from issuepilot import evaluator


def test_evaluate_writes_report(tmp_path):
    (tmp_path / "test_ok.py").write_text("def test_ok():\n    assert 1 + 1 == 2\n")
    rep = evaluator.evaluate(str(tmp_path), "pytest -q", 60, str(tmp_path / "r.json"))
    assert rep["ok"] is True
    assert rep["summary"]["passed"] >= 1
    assert (tmp_path / "r.json").is_file()
