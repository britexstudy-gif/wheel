#!/bin/sh
# One-line install for macOS and Linux:
#   curl -fsSL https://raw.githubusercontent.com/britexstudy-gif/wheel/main/install.sh | sh
# Options go after "sh -s --", for example:  ... | sh -s -- --remote myserver
# Uses uv or pipx when you have them, otherwise a private venv in ~/.wheel/venv. Needs Python 3.10+.
set -eu
SRC="${WHEEL_SOURCE:-git+https://github.com/britexstudy-gif/wheel}"
BIN="$HOME/.local/bin"
say() { printf '%s\n' "$*"; }

if command -v uv >/dev/null 2>&1; then
  how=uv;   uv tool install --quiet --force "$SRC"
elif command -v pipx >/dev/null 2>&1; then
  how=pipx; pipx install --quiet --force "$SRC"
else
  how=venv
  PY=""
  for p in python3 python $(seq -f "python3.%g" 20 -1 10); do
    if command -v "$p" >/dev/null 2>&1 && "$p" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then PY="$p"; break; fi
  done
  [ -n "$PY" ] || { say "wheel needs Python 3.10 or newer. Install it from https://www.python.org and run this again."; exit 1; }
  "$PY" -m venv "$HOME/.wheel/venv"
  "$HOME/.wheel/venv/bin/python" -m pip install --quiet --disable-pip-version-check --upgrade "$SRC"
  mkdir -p "$BIN"
  ln -sf "$HOME/.wheel/venv/bin/wheel" "$BIN/wheel"
fi

WHEEL="$(command -v wheel 2>/dev/null || echo "$BIN/wheel")"
"$WHEEL" setup --installer "$how" "$@"
case ":$PATH:" in *":$BIN:"*) ;; *) say "Add $BIN to your PATH (or open a new terminal) to run wheel." ;; esac
