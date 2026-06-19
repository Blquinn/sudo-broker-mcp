"""
cache.py — check whether the sudo timestamp is still valid.

Uses `sudo -n true` (non-interactive dry-run). If it succeeds, the
current user's sudo credentials are cached and no password is needed
for the next command.  On non-Unix platforms (no `sudo`) we always
return False so that the dialog always prompts for a password.
"""

from __future__ import annotations

import subprocess
import sys


def sudo_cached() -> bool:
    """Return True if the sudo timestamp cache is still valid."""
    if sys.platform == "win32":
        return False  # Windows uses gsudo/native sudo — no shared cache concept

    try:
        result = subprocess.run(
            ["sudo", "-n", "true"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return result.returncode == 0
    except FileNotFoundError:
        # sudo not available on this system
        return False
