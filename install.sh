#!/usr/bin/env bash
# Link the wheel skill into every agent's skill folder and put `wheel` on PATH.
# Safe to run again. Never deletes: the old adapt-recruit-improve skill folder is moved to ~/archive/.
set -euo pipefail

REPO="$(cd "$(dirname "$0")" && pwd)"
SKILL="$REPO/skills/wheel"
chmod +x "$SKILL/wheel.py"

link() { # link <dir>
  local dir="$1"
  mkdir -p "$dir"
  local old="$dir/adapt-recruit-improve"
  if [ -L "$old" ]; then
    rm "$old"   # only a symlink, the real folder is archived below
    echo "unlinked $old"
  fi
  ln -sfn "$SKILL" "$dir/wheel"
  echo "linked   $dir/wheel"
}

# Shared folder (Antigravity workspaces, OpenCode, Codex-style agents)
SHARED="$HOME/.agents/skills"
if [ -d "$SHARED/adapt-recruit-improve" ] && [ ! -L "$SHARED/adapt-recruit-improve" ]; then
  mkdir -p "$HOME/archive"
  dest="$HOME/archive/adapt-recruit-improve-$(date +%Y%m%d-%H%M%S)"
  mv "$SHARED/adapt-recruit-improve" "$dest"
  echo "archived old skill to $dest"
fi
link "$SHARED"

link "$HOME/.claude/skills"                    # Claude Code
link "$HOME/.config/opencode/skills"           # OpenCode
link "$HOME/.hermes/skills/productivity"       # Hermes
link "$HOME/.gemini/config/skills"             # Antigravity (global)
[ -d "$HOME/.deepseek" ] && link "$HOME/.deepseek/skills"   # DeepSeek Harness, if present

mkdir -p "$HOME/.local/bin"
ln -sfn "$SKILL/wheel.py" "$HOME/.local/bin/wheel"
echo "linked   ~/.local/bin/wheel"

"$HOME/.local/bin/wheel" render >/dev/null && echo "board    Agents/Wheel.md rendered"
