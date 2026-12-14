#!/usr/bin/env bash
# ☸ wheel installer. One command, safe to run again.
#
#   ./install.sh                  link the skill into every agent found on this machine
#   ./install.sh --remote homelab use the ledger on another machine over ssh (e.g. from a Mac)
#   ./install.sh --local          keep the ledger on this machine, even with no vault
#   ./install.sh --uninstall      remove the links (the ledger and lessons stay)
#
# Run it from a checkout, or pipe it from GitHub and it clones the repo first.
# It never deletes: an old adapt-recruit-improve folder is moved to ~/archive/.
set -euo pipefail

REPO_SLUG="britexstudy-gif/wheel"
DEST="${WHEEL_HOME:-$HOME/projects/wheel}"
MODE=install REMOTE="" LOCAL=0 QUIET=0

while [ $# -gt 0 ]; do
  case "$1" in
    --remote) REMOTE="${2:?--remote needs a host}"; shift ;;
    --local) LOCAL=1 ;;
    --uninstall) MODE=uninstall ;;
    --quiet) QUIET=1 ;;
    -h|--help) sed -n '2,11p' "$0" 2>/dev/null || true; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

say() { [ "$QUIET" = 1 ] || echo "$@"; }

# 1. Find or fetch the repo
SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || true)"
if [ -n "$SELF_DIR" ] && [ -f "$SELF_DIR/skills/wheel/wheel.py" ]; then
  REPO="$SELF_DIR"
elif [ -f "$DEST/skills/wheel/wheel.py" ]; then
  REPO="$DEST"
else
  say "☸ cloning $REPO_SLUG into $DEST"
  mkdir -p "$(dirname "$DEST")"
  if command -v gh >/dev/null && gh auth status >/dev/null 2>&1; then
    gh repo clone "$REPO_SLUG" "$DEST" -- -q
  else
    git clone -q "https://github.com/$REPO_SLUG.git" "$DEST"
  fi
  REPO="$DEST"
fi
SKILL="$REPO/skills/wheel"
command -v python3 >/dev/null || { echo "wheel needs python3" >&2; exit 1; }

# 2. Agents: "home folder that proves it is installed:skills folder"
AGENTS=(
  ".agents:.agents/skills"
  ".claude:.claude/skills"
  ".config/opencode:.config/opencode/skills"
  ".hermes:.hermes/skills/productivity"
  ".gemini:.gemini/config/skills"
  ".deepseek:.deepseek/skills"
)

is_ours() { [ -L "$1" ] && [ "$(cd "$1" 2>/dev/null && pwd -P)" = "$(cd "$SKILL" && pwd -P)" ]; }

if [ "$MODE" = uninstall ]; then
  for pair in "${AGENTS[@]}"; do
    l="$HOME/${pair#*:}/wheel"
    if is_ours "$l"; then rm "$l"; say "unlinked $l"; fi
  done
  [ -L "$HOME/.local/bin/wheel" ] && rm "$HOME/.local/bin/wheel" && say "unlinked ~/.local/bin/wheel"
  say "☸ uninstalled. The ledger and Agents/Lessons.md were kept."
  exit 0
fi

chmod +x "$SKILL/wheel.py"

# Old skill: move the real folder away once, drop old links
OLD="$HOME/.agents/skills/adapt-recruit-improve"
if [ -d "$OLD" ] && [ ! -L "$OLD" ]; then
  mkdir -p "$HOME/archive"
  mv "$OLD" "$HOME/archive/adapt-recruit-improve-$(date +%Y%m%d-%H%M%S)"
  say "archived the old adapt-recruit-improve skill to ~/archive/"
fi

linked=0
for i in "${!AGENTS[@]}"; do
  pair="${AGENTS[$i]}"; home="$HOME/${pair%%:*}"; dir="$HOME/${pair#*:}"
  # the shared ~/.agents folder is always made; other agents only if installed
  if [ "$i" -ne 0 ] && [ ! -d "$home" ]; then continue; fi
  mkdir -p "$dir"
  if [ -L "$dir/adapt-recruit-improve" ]; then rm "$dir/adapt-recruit-improve"; fi
  if [ -e "$dir/wheel" ] && [ ! -L "$dir/wheel" ]; then
    mkdir -p "$HOME/archive"
    mv "$dir/wheel" "$HOME/archive/wheel-copy-$(date +%Y%m%d-%H%M%S)"
    say "moved an old wheel copy in $dir to ~/archive/"
  fi
  ln -sfn "$SKILL" "$dir/wheel"
  say "linked   $dir/wheel"
  linked=$((linked + 1))
done

mkdir -p "$HOME/.local/bin"
ln -sfn "$SKILL/wheel.py" "$HOME/.local/bin/wheel"
say "linked   ~/.local/bin/wheel"

# 3. Where the ledger lives
mkdir -p "$HOME/.wheel"
CONF="$HOME/.wheel/config"
if [ -n "$REMOTE" ]; then
  echo "remote=$REMOTE" > "$CONF"; say "ledger   on $REMOTE (over ssh)"
elif [ "$LOCAL" = 1 ]; then
  rm -f "$CONF"; say "ledger   on this machine"
elif [ ! -d "$HOME/vault" ] && [ ! -f "$CONF" ] \
     && ssh -o BatchMode=yes -o ConnectTimeout=5 homelab 'test -x ~/.local/bin/wheel' 2>/dev/null; then
  echo "remote=homelab" > "$CONF"; say "ledger   on homelab (found it over ssh; use --local to keep it here)"
elif [ -f "$CONF" ]; then
  say "ledger   $(cat "$CONF") (unchanged)"
else
  say "ledger   on this machine"
fi

case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) say "note: add ~/.local/bin to your PATH to type plain 'wheel'";; esac

if [ -d "$HOME/vault" ] && [ ! -f "$CONF" ]; then "$HOME/.local/bin/wheel" render >/dev/null || true; fi
say ""
if [ "$QUIET" = 1 ]; then
  "$HOME/.local/bin/wheel" doctor >/dev/null || "$HOME/.local/bin/wheel" doctor
else
  "$HOME/.local/bin/wheel" doctor || true
  echo "☸ wheel is ready for $linked agent folder(s). Try: wheel guard <words about your task>"
fi
