<p align="center"><img src=".github/assets/banner.svg" alt="wheel: adapt once, every agent remembers" width="100%"></p>

<p align="center">
  <a href="https://github.com/britexstudy-gif/wheel/actions/workflows/test.yml"><img src="https://github.com/britexstudy-gif/wheel/actions/workflows/test.yml/badge.svg" alt="tests"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-e8c36a" alt="python 3.10+">
  <img src="https://img.shields.io/badge/dependencies-none-e8c36a" alt="no dependencies">
  <img src="https://img.shields.io/badge/agents-Claude%20·%20Antigravity%20·%20OpenCode%20·%20Hermes%20·%20Harness-1a1a1a" alt="agents">
</p>

## Install in one line

```bash
gh repo clone britexstudy-gif/wheel ~/projects/wheel && ~/projects/wheel/install.sh
```

It links the skill into every agent it finds (Claude Code, OpenCode, Hermes, Antigravity, DeepSeek Harness),
puts `wheel` in `~/.local/bin`, and ends with `wheel doctor`. On a second machine (a Mac) it finds the
homelab over ssh and uses that ledger, so every agent shares one wheel. Options: `--remote <host>`,
`--local`, `--uninstall`. Later: `wheel update`.

An adaptation loop for a team of AI agents, inspired by Mahoraga's wheel: each time the same problem
hits, its wheel turns one step and the answer gets stronger, until every agent is adapted to it.

```
hit ──► turn 1  NOTICE   log it with evidence
hit ──► turn 2  LESSON   "when X, do Y (why)" → Agents/Lessons.md, read by every agent
hit ──► turn 3  GUARD    a check that `wheel guard` shows before matching tasks
hit ──► turn 4  ADAPT    propose a permanent fix → user approves → `wheel adapt`
hit after adapt ──► REGRESSED, back to turn 3: the fix did not hold
```

It is built for a homelab where five agents (Claude Code, Antigravity, OpenCode, Hermes, DeepSeek
Harness) share one Obsidian vault. One agent's hit turns the wheel for all of them.

## What's in it

| Path | What |
|---|---|
| `skills/wheel/SKILL.md` | The skill every agent loads: adapt before a task, recruit other agents, turn the wheel after |
| `skills/wheel/wheel.py` | The CLI. Python 3 standard library only, file-locked JSON ledger |
| `tests/test_wheel.py` | Unit tests: `python3 -m unittest` |
| `install.sh` | One-command install, update and uninstall for every agent found |
| `.github/workflows/test.yml` | Tests plus a real install on Linux and macOS |

## Use

```bash
wheel guard fix the npm build                     # before a task: what to check
wheel spin "npm deps half installed" --agent claude --evidence "next was missing, 377 type errors"
wheel spin "npm deps half installed" --agent opencode --evidence "same again" \
  --lesson "when node_modules exists, run npm ls --depth=0 first (why: half installs fake errors)"
wheel import-lessons                              # first run: seed wheels from Agents/Lessons.md
wheel status --open                               # wheels not yet adapted
wheel stats                                       # repeat rate should fall over time
wheel adapt npm-deps-half-installed --change "setup.sh runs npm ls"   # only after the user's OK
wheel doctor                                      # is everything linked and reachable?
```

Secrets are never stored: tokens, API keys and `password=...` in a spin are replaced with `[REDACTED]`.

The ledger lives at `~/vault/Agents/Wheel/ledger.json` and the board at `~/vault/Agents/Wheel.md`.
Without a vault it uses `~/.wheel/ledger.json`. Override with `WHEEL_VAULT` or `WHEEL_LEDGER`.

## How it improves itself

The repeat rate (hits on problems already seen ÷ all hits) is the loop's score. When the wheel itself
fails (a guard misses, a merge joins two different problems), agents spin a `wheel:` problem. Its
full-turn proposal is a change to this repo, and it lands only with the user's OK and passing tests.
No agent edits the skill, the CLI or the ledger on its own.

## Changes

See [CHANGELOG.md](CHANGELOG.md).
