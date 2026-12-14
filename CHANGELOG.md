# Changelog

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
- First wheel: notice → lesson → guard → adapt, shared ledger, `import-lessons`, replaces adapt-recruit-improve.
