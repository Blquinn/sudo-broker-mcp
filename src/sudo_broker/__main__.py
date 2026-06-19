"""
__main__.py — sudo-broker MCP stdio server.

Exposes a single MCP tool: run_privileged(command: str) -> str

Flow per call:
  1. Check sudo timestamp cache (sudo -n true)
  2. Show native GUI dialog with the command text; request password only
     when the cache has expired
  3. If the user cancels → return a CANCELLED error string; command never runs
  4. Run the command via sudo, return structured stdout/stderr/rc output

The server runs in stdio mode (FastMCP default), tied to the Claude Code
session's stdio pipe.  It has no daemon, no socket, no PID file — it lives
exactly as long as the MCP session does.  Multiple tool calls within one
session share the same sudo timestamp cache naturally.
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from sudo_broker.cache import sudo_cached
from sudo_broker.dialog import request_approval
from sudo_broker.executor import run_elevated

mcp = FastMCP("sudo-broker")


@mcp.tool()
def run_privileged(command: str) -> str:
    """
    Run a shell command with root/admin privileges after interactive user approval.

    Every call pops a native GUI dialog showing the exact command.  The user
    must explicitly click Approve or Cancel.  The sudo password is requested
    only when the OS credential cache has expired.

    Returns a structured string with exit code, stdout, and stderr so you
    can report outcomes accurately.  If the user cancels, returns a CANCELLED
    message and the command is never executed.
    """
    # 1. Check cache
    cached = sudo_cached()

    # 2. Show approval dialog, retrying up to 3 times on a bad password
    # (mirrors sudo's own default of 3 attempts).
    MAX_ATTEMPTS = 3
    stdout = stderr = ""
    returncode = 1
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            approved, password = request_approval(command, need_password=not cached)
        except RuntimeError as exc:
            return f"ERROR: {exc}"

        # 3. Hard-stop on cancel — never execute
        if not approved:
            return (
                f"CANCELLED: the user declined to approve this command.\n"
                f"The command was NOT executed:\n\n"
                f"    {command}"
            )

        # 4. Execute with elevation
        stdout, stderr, returncode = run_elevated(command, password)

        # Wrong password: sudo exits 1 and says so in stderr. Re-prompt.
        if returncode != 0 and "incorrect password attempt" in stderr:
            cached = False  # force password field on next attempt
            continue
        break
    else:
        return f"CANCELLED: too many incorrect password attempts ({MAX_ATTEMPTS}). The command was NOT executed."

    # 5. Return a clean, structured response
    parts = [f"Exit code: {returncode}"]

    if stdout:
        parts.append(f"\n--- stdout ---\n{stdout.rstrip()}")
    else:
        parts.append("\n--- stdout ---\n(empty)")

    if stderr:
        parts.append(f"\n--- stderr ---\n{stderr.rstrip()}")

    return "\n".join(parts)


def main() -> None:
    mcp.run()  # stdio transport


if __name__ == "__main__":
    main()
