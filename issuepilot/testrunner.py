"""Sandboxed test runner (subprocess + timeout, no shell injection)."""

from __future__ import annotations

import os
import shlex
import subprocess
from pathlib import Path


def _docker_available() -> bool:
    import shutil

    return shutil.which("docker") is not None


def _run_docker(repo: str, argv: list[str], timeout: int) -> dict | None:
    """Run the test command inside a python:3.13-slim container. None if unavailable."""
    import subprocess as _sp

    if not _docker_available():
        return None
    abs_repo = str(Path(repo).resolve())
    # Keep the sandbox narrow: no network, read-write only on /work.
    cmd = [
        "docker",
        "run",
        "--rm",
        "--network",
        "none",
        "-v",
        f"{abs_repo}:/work",
        "-w",
        "/work",
        "python:3.13-slim",
        *argv,
    ]
    try:
        proc = _sp.run(cmd, capture_output=True, text=True, timeout=timeout + 60)
    except _sp.TimeoutExpired:
        return {"ok": False, "returncode": -1, "output": f"docker timeout after {timeout}s"}
    except (FileNotFoundError, OSError) as e:
        return (
            None
            if "docker" in str(e).lower()
            else {"ok": False, "returncode": -1, "output": str(e)}
        )
    output = (proc.stdout + "\n" + proc.stderr)[-12000:]
    return {
        "ok": proc.returncode == 0,
        "returncode": proc.returncode,
        "output": output,
        "sandbox": "docker",
    }


def run_tests(
    repo: str, command: str = "pytest -q", timeout: int = 120, use_docker: bool = False
) -> dict:
    if not Path(repo).is_dir():
        return {"ok": False, "returncode": -1, "output": f"repo not found: {repo}"}
    # posix=True on POSIX for correct quoting; posix=False on Windows.
    try:
        argv = shlex.split(command, posix=(os.name != "nt"))
    except ValueError as e:
        return {"ok": False, "returncode": -1, "output": f"bad command: {e}"}
    if not argv:
        return {"ok": False, "returncode": -1, "output": "empty command"}
    # Only allow python test runners to keep sandbox narrow.
    # Accept bare names and `python -m pytest` style invocations.
    allowed = ("pytest", "python", "python3")
    bin_name = Path(argv[0]).name.lower()
    if bin_name.endswith(".exe"):
        bin_name = bin_name[: -len(".exe")]
    if bin_name not in allowed:
        return {"ok": False, "returncode": -1, "output": f"blocked command: {argv[0]}"}
    if use_docker:
        docked = _run_docker(repo, argv, timeout)
        if docked is not None:
            return docked
        # graceful fallback when docker is missing/broken
    try:
        proc = subprocess.run(
            argv,
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "returncode": -1, "output": f"timeout after {timeout}s"}
    except FileNotFoundError as e:
        return {"ok": False, "returncode": -1, "output": str(e)}
    except OSError as e:
        return {"ok": False, "returncode": -1, "output": f"runner error: {e}"}
    output = (proc.stdout + "\n" + proc.stderr)[-12000:]
    out = {"ok": proc.returncode == 0, "returncode": proc.returncode, "output": output}
    if use_docker:
        out["sandbox"] = "local-fallback (docker unavailable)"
    return out
