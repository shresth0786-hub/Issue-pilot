"""Sandboxed test runner (subprocess + timeout, no shell injection)."""
from __future__ import annotations

import shlex
import subprocess


def run_tests(repo: str, command: str = "pytest -q", timeout: int = 120) -> dict:
    try:
        argv = shlex.split(command, posix=False)
    except ValueError as e:
        return {"ok": False, "returncode": -1, "output": f"bad command: {e}"}
    if not argv:
        return {"ok": False, "returncode": -1, "output": "empty command"}
    # Only allow python test runners to keep sandbox narrow.
    allowed = ("pytest", "python", "python3")
    if argv[0].lower().rstrip(".exe") not in allowed:
        return {"ok": False, "returncode": -1, "output": f"blocked command: {argv[0]}"}
    try:
        proc = subprocess.run(
            argv, cwd=repo, capture_output=True, text=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "returncode": -1, "output": f"timeout after {timeout}s"}
    except FileNotFoundError as e:
        return {"ok": False, "returncode": -1, "output": str(e)}
    output = (proc.stdout + "\n" + proc.stderr)[-12000:]
    return {"ok": proc.returncode == 0, "returncode": proc.returncode, "output": output}
