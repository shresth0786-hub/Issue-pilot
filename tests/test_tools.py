from issuepilot import tools


def test_list_and_read(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n")
    assert "a.py" in tools.list_files(str(tmp_path))["files"]
    assert tools.read_file(str(tmp_path), "a.py")["content"] == "x = 1\n"


def test_path_escape_blocked(tmp_path):
    assert tools.read_file(str(tmp_path), "../x.py")["ok"] is False


def test_edit_file(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n")
    r = tools.edit_file(str(tmp_path), "a.py", "x = 1\n", "x = 2\n")
    assert r["ok"] and (tmp_path / "a.py").read_text() == "x = 2\n"
    assert tools.edit_file(str(tmp_path), "a.py", "missing", "y")["ok"] is False
