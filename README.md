# sudo-broker

A privilege broker MCP server for Claude Code. Exposes a single tool,
`run_privileged(command)`, that pops a **native GUI dialog** for every
privileged command — you see the exact command and must explicitly Approve
or Cancel before anything runs.

## Security model

- **Per-call approval.** Every invocation of `run_privileged` shows a dialog.
  There are no silent escalations.
- **Password on demand.** The sudo password is requested only when the OS
  timestamp cache has expired (`sudo -n true` fails). When the cache is valid
  a simpler approve/cancel dialog is shown.
- **Cancel = nothing runs.** If you dismiss or cancel the dialog the command
  is never executed and an error string is returned to Claude Code.
- **Runs as your user.** The MCP server itself runs as you (not root). Only
  the subprocess spawned after your approval runs as root via `sudo`.
- **No daemon.** The server process is tied to the Claude Code stdio session
  and exits when the session closes. No background process, no socket, no PID
  file.

## Platform support

| Platform | Dialog tool | Execution | Tested |
|----------|-------------|-----------|--------|
| **Linux** | `zenity` or `kdialog` | `sudo -S bash -c <cmd>` | ✅ Fedora / zenity |
| macOS | `osascript` (built-in) | `sudo -S bash -c <cmd>` | ⚠️ best-effort |
| Windows | PowerShell `Get-Credential` (built-in) | `gsudo` or Windows 11 `sudo` | ⚠️ best-effort |

### System dependencies

**Linux (GNOME):**
```bash
# Fedora / RHEL
sudo dnf install zenity

# Debian / Ubuntu
sudo apt install zenity
```

**Linux (KDE):**
```bash
# Fedora / RHEL
sudo dnf install kdialog

# Debian / Ubuntu
sudo apt install kdialog
```

One of `zenity` or `kdialog` is required. On most GNOME desktops `zenity` is
already installed; on KDE desktops `kdialog` is. If neither is found,
`run_privileged` returns a `CANCELLED` error explaining the missing dependency.

**macOS:** `osascript` is bundled with macOS — no extra install needed.

**Windows:** PowerShell is bundled with Windows. For execution you also need
either [gsudo](https://github.com/gerardog/gsudo) (recommended) or Windows 11's
built-in `sudo` (Settings → For Developers → Enable sudo).

## Development

Requires [uv](https://docs.astral.sh/uv/).

```bash
# Install deps and run in dev mode
uv sync
uv run sudo-broker
```

To call the tool manually during development you can use the `mcp` CLI:

```bash
uv run mcp dev src/sudo_broker/__main__.py
```

## Building the single-file executable

```bash
./scripts/build.sh
# => dist/sudo-broker
```

This uses [shiv](https://github.com/linkedin/shiv) to bundle `mcp` and all
its dependencies into a single executable zipapp. Python itself is **not**
bundled — the target machine needs a `python3` interpreter on PATH.

On first run, shiv extracts the bundled wheels (including compiled
`pydantic-core`) to `~/.shiv/<hash>/`. Subsequent runs reuse the cache and
start instantly.

## Claude Code MCP configuration

After building, add `sudo-broker` to your Claude Code MCP config.

**Global** (`~/.claude.json`):

```json
{
  "mcpServers": {
    "sudo-broker": {
      "command": "/absolute/path/to/sudo-broker-mcp/dist/sudo-broker",
      "args": []
    }
  }
}
```

**Project-local** (`.claude/settings.json` in your project root):

```json
{
  "mcpServers": {
    "sudo-broker": {
      "command": "/absolute/path/to/sudo-broker-mcp/dist/sudo-broker",
      "args": []
    }
  }
}
```

Restart Claude Code after editing the config.

## Usage

Once configured, Claude Code can call:

```
run_privileged("apt install -y htop")
run_privileged("systemctl restart nginx")
run_privileged("cat /etc/shadow")
```

Each call triggers a dialog on your screen. Approve to run, cancel to abort.

## Verifying the install

```bash
# 1. Check the dialog (no MCP, direct Python)
uv run python -c "
from sudo_broker.dialog import request_approval
ok, pw = request_approval('id', need_password=True)
print('approved:', ok, '| got password:', pw is not None)
"

# 2. Check execution (enter your password in the dialog above first to cache it)
uv run python -c "
from sudo_broker.executor import run_elevated
out, err, rc = run_elevated('id', None)
print('rc:', rc)
print(out)
"

# 3. End-to-end MCP
uv run mcp dev src/sudo_broker/__main__.py
```
