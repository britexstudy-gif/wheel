# Changelog


## 0.6.0 (2026-12-16)

- **Optional automatic hooks:** `wheel setup --hooks` adds lightweight Claude Code `UserPromptSubmit` / `PostToolUse` hooks (`wheel hook prompt` / `wheel hook post-tool`, silent when nothing matches); `wheel setup --git-hook` installs a managed `pre-commit` check hook; `--unhook` and `--uninstall` remove only wheel's entries.
- **Auto-detected git repo scope:** `spin` and `guard` detect the enclosing git repo automatically (`--global` overrides); wheels hit across multiple repos automatically promote to global scope.
- **Smarter zero-dep matching:** Built-in dev synonym groups (`oom`/`memory`/`vram`, `pg`/`postgres`, `npm`/`node_modules`, `py`/`venv`, etc.) and automatic error-signature extraction (`ENOENT`, `UnicodeEncodeError`, `429`, etc.) from `--evidence`.
- **Rolling 30-day metrics & stale pruning:** `wheel stats` now tracks `repeat_rate_30d` and `stale` count; `wheel status --stale` lists idle guards ready to retire.
- **Fast offline-safe `--remote` mode:** SSH `ControlMaster` connection reuse on macOS/Linux plus a 60s local read cache (`~/.wheel/cache.json`) with offline fallback for `guard`, `status`, `stats`, and `hook`.

## 0.5.0 (2026-12-16)

- **Context-lean by default:** `SKILL.md` trimmed by ~55% (generic boilerplate removed), `wheel guard` hides already-adapted wheels by default (`--all` shows them), caps output with `--budget` (default 900 chars) and `--limit 5`, filters generic filler words, and weights title/tag matches higher than body matches.
- **Actually adapts:**
  - `wheel adapt --verify "<cmd>"` runs a real verification command before marking a wheel adapted.
  - `wheel adapt --promote <file>` writes/updates a concise 1-line rule into a managed `<!-- wheel:start -->` block in `AGENTS.md` / `CLAUDE.md` / rules files.
  - `wheel spin --check "<cmd>"` + `wheel guard --run` support executable pre-task checks.
  - `wheel spin -u / --user` fast-tracks direct user corrections past Notice so agents adapt immediately on hit 1.
  - `wheel refine <id>` updates lessons/guards/proposals/checks or retires obsolete wheels without recording fake duplicate hits.
  - `wheel merge <src> <dst>` combines duplicate wheels (and `spin` hints when a near-match exists).
  - `wheel status --pending` and `wheel stats` (`adapt_rate`, `pending`, `active`) track whether wheels are actually getting fixed.
- **Banner:** removed the two extra translucent circles around the wheel in `.github/assets/banner.svg`.

## 0.4.0 (2026-12-14)

- One-line install: `curl ... | sh` on macOS and Linux, `irm ... | iex` on Windows, Homebrew, and pip, pipx or uv.
- wheel is now a Python package (`agent-wheel`) with the `wheel` and `agent-wheel` commands.
- New `wheel setup` adds the skill to every agent found, `--uninstall` removes only its own copies.
- Skill copies refresh themselves after an upgrade. `wheel update` upgrades with the tool that installed it.
- Works on Windows (file locking without fcntl).
- Your own setup notes live in `~/.wheel/team.md` instead of the repo.
## 0.3.0 (2026-12-14)
- For every agent: any agent name works with `--agent`, Codex is detected, and `install.sh --skills-dir DIR` adds the skill to any other agent.
- `SKILL.md` is now general; setup-specific notes moved to the optional `team.md`.
- Notes folder is a setting (`install.sh --vault DIR`) instead of always `~/vault`.
- Plain-language README.

## 0.2.1 (2026-12-14)
- `wheel doctor` no longer fails when ~/.local/bin is only missing from a non-interactive ssh PATH.

## 0.2.0 (2026-12-14)
- One-command install: `install.sh` clones the repo if needed, links only the agents it finds, and runs `wheel doctor`.
- Works from a Mac: `--remote homelab` (or auto-detect) sends every command to the homelab ledger over ssh.
- `wheel doctor` checks links, ledger, PATH and remote. `wheel update` pulls and relinks. `--uninstall` removes links only.
- Secrets (tokens, API keys, `password=...`) are redacted before anything is stored.
- Matching understands word forms: "crashes" and "crashed" turn the same wheel.
- `wheel guard` shortens long lessons (`--full` shows them whole).
- CI runs the tests and a real install on Linux and macOS.

## 0.1.0 (2026-12-14)
- First wheel: notice → lesson → guard → fix, shared ledger, `import-lessons`.
