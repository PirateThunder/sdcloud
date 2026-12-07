#!/usr/bin/env bash
# Install the sdCloud MCP server and agent skill into the current user's HOME.
set -euo pipefail
set +x

BASE_URL="${SDCLOUD_INSTALL_BASE:-https://sdcloudai.fun/sdcloud}"
SDCLOUD_DIR="$HOME/.sdcloud"
MCP_DIR="$SDCLOUD_DIR/mcp"
SKILL_NAME="sdcloud-system-dynamics"

say() { printf '%s\n' "$*"; }
ok() { printf '  OK %s\n' "$*"; }
warn() { printf '  WARNING %s\n' "$*" >&2; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

[[ -n "${HOME:-}" && "$HOME" != "/" ]] || die "a safe HOME directory is required"
for command in curl node npm; do
  command -v "$command" >/dev/null 2>&1 || die "$command is required"
done
node -e 'if (Number(process.versions.node.split(".")[0]) < 20) process.exit(1)' \
  || die "Node.js 20 or newer is required"

say "sdCloud MCP and skill installer"
mkdir -p "$SDCLOUD_DIR"
TEMP_DIR="$(mktemp -d "$SDCLOUD_DIR/.install.XXXXXX")"
trap 'rm -rf -- "$TEMP_DIR"' EXIT HUP INT TERM

for file in index.js package.json package-lock.json README.md; do
  curl -fsSL "$BASE_URL/mcp/$file" -o "$TEMP_DIR/$file"
done
curl -fsSL "$BASE_URL/skill/SKILL.md" -o "$TEMP_DIR/SKILL.md"
node -e '
  const fs = require("node:fs");
  const pkg = JSON.parse(fs.readFileSync(process.argv[1], "utf8"));
  const lock = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  if (pkg.name !== "@sdcloudai/mcp" || pkg.version !== lock.packages[""].version) process.exit(1);
' "$TEMP_DIR/package.json" "$TEMP_DIR/package-lock.json" \
  || die "downloaded MCP metadata is inconsistent"

mkdir -p "$MCP_DIR"
for file in index.js package.json package-lock.json README.md; do
  cp "$TEMP_DIR/$file" "$MCP_DIR/$file"
done
chmod 755 "$MCP_DIR/index.js"
(
  cd "$MCP_DIR"
  npm ci --omit=dev --ignore-scripts --no-audit --no-fund --loglevel=error
)
ok "MCP installed at $MCP_DIR using package-lock.json"

install_skill() {
  local root="$1"
  mkdir -p "$root/$SKILL_NAME"
  cp "$TEMP_DIR/SKILL.md" "$root/$SKILL_NAME/SKILL.md"
  ok "Skill installed at $root/$SKILL_NAME"
}

SKILL_INSTALLED=0
if command -v skills >/dev/null 2>&1; then
  if skills add PirateThunder/sdcloud --skill "$SKILL_NAME" -g -y; then
    ok "Skill installed by the existing skills CLI"
    SKILL_INSTALLED=1
  else
    warn "skills CLI failed; using deterministic manual installation"
  fi
fi
if [[ "$SKILL_INSTALLED" == "0" ]]; then
  install_skill "$HOME/.agents/skills"
  [[ ! -d "$HOME/.claude" ]] || install_skill "$HOME/.claude/skills"
  [[ ! -d "$HOME/.kimi-code" ]] || install_skill "$HOME/.kimi-code/skills"
fi

REGISTERED=0
if [[ -n "${SDCLOUD_API_KEY:-}" ]] && command -v claude >/dev/null 2>&1; then
  if claude mcp add sdcloud --scope user \
    --env "SDCLOUD_API_KEY=$SDCLOUD_API_KEY" \
    -- node "$MCP_DIR/index.js" >/dev/null 2>&1; then
    ok "MCP registered with Claude Code at user scope"
    REGISTERED=1
  else
    warn "Claude registration failed; use the manual configuration below"
  fi
fi

say ""
say "Files were changed only under $HOME/.sdcloud and the listed skill directories."
if [[ -z "${SDCLOUD_API_KEY:-}" ]]; then
  say "Create a key: https://app.sdcloudai.fun/api-keys"
  say "Set SDCLOUD_API_KEY through your environment or agent secret store."
else
  say "An API key was read from the environment; it was not printed or saved by this installer."
fi
if [[ "$REGISTERED" == "0" ]]; then
  say "Manual MCP configuration:"
  say "  command: node"
  say "  args: [\"$MCP_DIR/index.js\"]"
  say "  env: SDCLOUD_API_KEY=<your-key>"
fi
say "Healthcheck: SDCLOUD_API_KEY=<your-key> node $MCP_DIR/index.js --healthcheck"
say "Docs: https://api.sdcloudai.fun/public/v1/docs"
warn "Secrets in command-line arguments may remain in shell history; prefer an environment or secret store."
