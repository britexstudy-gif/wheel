# Changelog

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
