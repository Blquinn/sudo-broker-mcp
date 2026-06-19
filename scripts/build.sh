#!/usr/bin/env bash
# build.sh — bundle sudo-broker + its deps into a single executable zipapp.
#
# Output: dist/sudo-broker  (a shiv-powered .pyz with mcp bundled)
#
# Requirements:
#   - uv (https://docs.astral.sh/uv/)
#   - python3 on PATH (shiv uses it for the shebang; same interpreter used at runtime)
#
# On first run the bundled wheels (including compiled pydantic-core) are
# extracted to ~/.shiv/<hash>/.  Subsequent runs reuse the cache instantly.
#
# Usage:
#   ./scripts/build.sh
#   # => dist/sudo-broker

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
OUT="${ROOT}/dist/sudo-broker"

echo "==> Building sudo-broker..."
echo "    root:   ${ROOT}"
echo "    output: ${OUT}"

mkdir -p "${ROOT}/dist"

# Use uv to run shiv (installs shiv into a temporary tool env if needed).
# --reproducible  : deterministic zip ordering for byte-identical rebuilds
# -c sudo-broker  : the console_script entry point defined in pyproject.toml
# -o <path>       : output file
uv tool run shiv \
    --reproducible \
    -c sudo-broker \
    -o "${OUT}" \
    "${ROOT}"

chmod +x "${OUT}"

echo ""
echo "==> Done: ${OUT}"
echo ""
echo "To install:"
echo ""
echo "  claude mcp add sudo-broker ${OUT}"
echo ""
echo "Or manually add to ~/.claude.json / .claude/settings.json:"
echo ""
cat <<JSON
{
  "mcpServers": {
    "sudo-broker": {
      "command": "${OUT}",
      "args": []
    }
  }
}
JSON
