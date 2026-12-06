from issuepilot import planner


def test_offline_demo_fixes_bug(tmp_path):
    (tmp_path / "calc.py").write_text("def total(xs):\n    return sum(xs) + 1  # BUG: off by one\n")
    (tmp_path / "test_calc.py").write_text(
        "from calc import total\ndef test_total():\n    assert total([1, 2]) == 3\n"
    )
    res = planner.run(str(tmp_path), "total() is off by one", max_steps=6, use_llm=False)
    assert res["ok"] is True
    assert (tmp_path / "calc.py").read_text().strip() == "def total(xs):\n    return sum(xs)"
