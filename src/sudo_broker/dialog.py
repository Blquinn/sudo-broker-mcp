"""
dialog.py — platform-specific native approval dialogs.

Public API:
    request_approval(command, need_password) -> (approved: bool, password: str | None)

Always shows the full command text and requires explicit Approve/Cancel.
The password field is shown only when need_password=True.

Platform dispatch:
  Linux  — zenity (GNOME) or kdialog (KDE)  [TESTED on Fedora]
  macOS  — osascript                         [untested, best-effort]
  Windows— PowerShell Get-Credential         [untested, best-effort]

See README for required system dependencies per platform.
On any unrecoverable error or missing backend the function returns (False, None).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from typing import Optional, Tuple

# ---------------------------------------------------------------------------
# Linux backends
# ---------------------------------------------------------------------------


def _zenity_available() -> bool:
    return shutil.which("zenity") is not None


def _kdialog_available() -> bool:
    return shutil.which("kdialog") is not None


def _dialog_zenity(command: str, need_password: bool) -> Tuple[bool, Optional[str]]:
    title = "sudo-broker: Approve privileged command"
    try:
        if need_password:
            # Step 1: show the command and ask approve/cancel.
            # --question supports Enter-to-confirm natively.
            confirm = subprocess.run(
                [
                    "zenity",
                    "--question",
                    f"--title={title}",
                    f"--text=Claude Code wants to run as root:\n\n    {command}\n\nApprove and enter your sudo password?",
                    "--ok-label=Approve",
                    "--cancel-label=Cancel",
                    "--width=500",
                ],
                capture_output=True,
            )
            if confirm.returncode != 0:
                return False, None

            # Step 2: collect the password. --password submits on Enter.
            pw_result = subprocess.run(
                ["zenity", "--password", f"--title={title}"],
                capture_output=True,
                text=True,
            )
            if pw_result.returncode != 0:
                return False, None

            return True, pw_result.stdout.rstrip("\n")

        else:
            # Cache is valid — single approve/cancel dialog, no password needed.
            result = subprocess.run(
                [
                    "zenity",
                    "--question",
                    f"--title={title}",
                    f"--text=Claude Code wants to run as root:\n\n    {command}\n\nYour sudo credentials are cached. Approve?",
                    "--ok-label=Approve",
                    "--cancel-label=Cancel",
                    "--width=500",
                ],
                capture_output=True,
            )
            return result.returncode == 0, None

    except FileNotFoundError:
        return False, None


def _dialog_kdialog(command: str, need_password: bool) -> Tuple[bool, Optional[str]]:
    if need_password:
        prompt = f"Claude Code wants to run as root:\n\n    {command}\n\nEnter your sudo password to approve:"
        try:
            result = subprocess.run(
                ["kdialog", "--password", prompt, "--title=sudo-broker"],
                capture_output=True,
                text=True,
            )
        except FileNotFoundError:
            return False, None

        if result.returncode != 0:
            return False, None

        password = result.stdout.rstrip("\n")
        return True, password

    else:
        prompt = (
            f"Claude Code wants to run as root:\n\n    {command}\n\n"
            "Your sudo credentials are cached. Approve?"
        )
        try:
            result = subprocess.run(
                ["kdialog", "--yesno", prompt, "--title=sudo-broker"],
                capture_output=True,
            )
        except FileNotFoundError:
            return False, None

        return result.returncode == 0, None


def _dialog_linux(command: str, need_password: bool) -> Tuple[bool, Optional[str]]:
    if _kdialog_available():
        return _dialog_kdialog(command, need_password)
    if _zenity_available():
        return _dialog_zenity(command, need_password)
    raise RuntimeError(
        "No dialog tool found. Install zenity (GNOME) or kdialog (KDE) — see README."
    )


# ---------------------------------------------------------------------------
# macOS backend (untested — best-effort)
# ---------------------------------------------------------------------------


def _dialog_macos(command: str, need_password: bool) -> Tuple[bool, Optional[str]]:
    """
    Use osascript (AppleScript) for native macOS dialogs.
    UNTESTED — the logic is correct per AppleScript docs but not verified on hardware.
    """
    if need_password:
        script = f"""
tell application "System Events"
    set dlg to display dialog "Claude Code wants to run as root:\\n\\n    {command}\\n\\nEnter your sudo password to approve." ¬
        with title "sudo-broker: Approve privileged command" ¬
        default answer "" ¬
        with hidden answer ¬
        buttons {{"Cancel", "Approve"}} ¬
        default button "Approve" ¬
        cancel button "Cancel"
    return text returned of dlg
end tell
"""
    else:
        script = f"""
tell application "System Events"
    display dialog "Claude Code wants to run as root:\\n\\n    {command}\\n\\nYour sudo credentials are cached. Approve?" ¬
        with title "sudo-broker: Approve privileged command" ¬
        buttons {{"Cancel", "Approve"}} ¬
        default button "Approve" ¬
        cancel button "Cancel"
end tell
"""

    try:
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        return False, None

    if result.returncode != 0:
        # User cancelled or AppleScript error
        return False, None

    if need_password:
        password = result.stdout.strip()
        return True, password

    return True, None


# ---------------------------------------------------------------------------
# Windows backend (untested — best-effort)
# ---------------------------------------------------------------------------

_PS_CREDENTIAL_SCRIPT = """\
$cred = Get-Credential -Message "{message}" -UserName "$env:USERNAME"
if ($null -eq $cred) {{ exit 1 }}
$cred.GetNetworkCredential().Password
"""

_PS_CONFIRM_SCRIPT = """\
Add-Type -AssemblyName PresentationFramework
$result = [System.Windows.MessageBox]::Show(
    "{message}",
    "sudo-broker: Approve privileged command",
    "YesNo",
    "Warning"
)
if ($result -eq "Yes") {{ exit 0 }} else {{ exit 1 }}
"""


def _dialog_windows(command: str, need_password: bool) -> Tuple[bool, Optional[str]]:
    """
    Windows approval dialog via PowerShell.
    UNTESTED — best-effort, not verified on Windows.
    """
    try:
        if need_password:
            message = f"Claude Code wants to run as Administrator:\\n\\n    {command}\\n\\nEnter your password to approve."
            script = _PS_CREDENTIAL_SCRIPT.format(message=message)
            result = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                capture_output=True,
                text=True,
            )
            if result.returncode != 0:
                return False, None
            password = result.stdout.strip()
            return True, password
        else:
            message = (
                f"Claude Code wants to run as Administrator:\\n\\n"
                f"    {command}\\n\\nCredentials are cached. Approve?"
            )
            script = _PS_CONFIRM_SCRIPT.format(message=message)
            result = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                capture_output=True,
            )
            return result.returncode == 0, None

    except FileNotFoundError:
        return False, None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def request_approval(command: str, need_password: bool) -> Tuple[bool, Optional[str]]:
    """
    Show a native GUI dialog requesting approval to run *command* as root.

    Args:
        command:       The shell command string to display verbatim.
        need_password: True when the sudo cache has expired and we need
                       the user's password; False when the cache is still valid.

    Returns:
        (approved, password)
        - approved=True, password=str  — user approved with a password
        - approved=True, password=None — user approved, cache valid (no pw needed)
        - approved=False, password=None — user cancelled; command must NOT run
    """
    platform = sys.platform

    if platform == "linux":
        return _dialog_linux(command, need_password)
    elif platform == "darwin":
        return _dialog_macos(command, need_password)
    elif platform == "win32":
        return _dialog_windows(command, need_password)
    else:
        raise RuntimeError(
            f"Unsupported platform: {platform!r}. See README for supported platforms."
        )
