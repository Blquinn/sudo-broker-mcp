"""
executor.py — run a shell command with elevated privileges.

Public API:
    run_elevated(command, password) -> (stdout: str, stderr: str, returncode: int)

Unix:  sudo -S (password via stdin) or sudo -n (cache valid, no password).
       Commands are run through `bash -c` so pipes, redirects, etc. all work.

Windows: gsudo if available, else native `sudo` (Windows 11+). (untested)
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from typing import Optional, Tuple


def run_elevated(command: str, password: Optional[str]) -> Tuple[str, str, int]:
    """
    Execute *command* with root / administrator privileges.

    Args:
        command:  Shell command string (passed to bash -c on Unix).
        password: The sudo password, or None if the sudo cache is valid.

    Returns:
        (stdout, stderr, returncode) — all as strings (stdout/stderr decoded as UTF-8,
        errors replaced).
    """
    if sys.platform == "win32":
        return _run_windows(command)

    return _run_unix(command, password)


# ---------------------------------------------------------------------------
# Unix
# ---------------------------------------------------------------------------


def _run_unix(command: str, password: Optional[str]) -> Tuple[str, str, int]:
    if password is not None:
        # Pipe the password into sudo -S.
        # -p "" suppresses the "Password:" prompt that sudo would normally
        # write to /dev/tty (we don't want it in stderr output).
        argv = ["sudo", "-S", "-p", "", "bash", "-c", command]
        stdin_data = password + "\n"
    else:
        # Cache is valid — non-interactive mode.
        argv = ["sudo", "-n", "bash", "-c", command]
        stdin_data = None

    try:
        result = subprocess.run(
            argv,
            input=stdin_data,
            capture_output=True,
            text=True,
            errors="replace",
        )
    except FileNotFoundError:
        return "", "sudo not found on this system", 127

    return result.stdout, result.stderr, result.returncode


# ---------------------------------------------------------------------------
# Windows (untested — best-effort)
# ---------------------------------------------------------------------------


def _run_windows(command: str) -> Tuple[str, str, int]:
    """
    Run *command* with admin privileges on Windows.
    Tries gsudo first (cross-platform sudo shim), then native Windows 11 sudo.
    UNTESTED — best-effort, not verified on Windows.
    """
    if shutil.which("gsudo"):
        argv = ["gsudo", "cmd", "/c", command]
    elif shutil.which("sudo"):
        # Windows 11 native sudo
        argv = ["sudo", "cmd", "/c", command]
    else:
        return (
            "",
            "No elevation tool found. Install gsudo or enable Windows 11 native sudo.",
            1,
        )

    try:
        result = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            errors="replace",
        )
    except FileNotFoundError as exc:
        return "", str(exc), 127

    return result.stdout, result.stderr, result.returncode
