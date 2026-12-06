from issuepilot import diff as diffmod


def test_transcript_patch_concatenates(tmp_path):
    transcript = [
        {"call": {"tool": "edit_file", "path": "a.py"}, "result": {"ok": True, "diff": "diff-a"}},
        {"call": {"tool": "read_file"}, "result": {"ok": True}},
        {"call": {"tool": "edit_file", "path": "b.py"}, "result": {"ok": False, "diff": "nope"}},
        {"call": {"tool": "edit_file", "path": "b.py"}, "result": {"ok": True, "diff": "diff-b"}},
    ]
    out = diffmod.transcript_patch(transcript)
    assert "diff-a" in out and "diff-b" in out
    assert "nope" not in out


def test_transcript_patch_empty():
    assert diffmod.transcript_patch([]) == ""
    assert diffmod.transcript_patch([{"call": {}, "result": {}}]) == ""


def test_git_diff_fallback_to_transcript(tmp_path):
    # tmp_path is not a git repo with commits; transcript fallback should kick in
    transcript = [
        {
            "call": {"tool": "edit_file", "path": "a.py"},
            "result": {"ok": True, "diff": "fallback-diff"},
        },
    ]
    d = diffmod.git_diff(str(tmp_path), str(tmp_path / "p.diff"), transcript=transcript)
    assert d["ok"] is True
    assert "fallback-diff" in d["diff"]
    assert (tmp_path / "p.diff").is_file()
