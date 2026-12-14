<p align="center"><img src=".github/assets/banner.svg" alt="wheel: a learning loop for any AI agent" width="100%"></p>

<p align="center">
  <a href="https://github.com/britexstudy-gif/wheel/actions/workflows/test.yml"><img src="https://github.com/britexstudy-gif/wheel/actions/workflows/test.yml/badge.svg" alt="tests"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-e8c36a" alt="python 3.10+">
  <img src="https://img.shields.io/badge/dependencies-none-e8c36a" alt="no dependencies">
</p>

# wheel

**AI agents repeat the same mistakes. wheel makes them stop.**

Every time an agent hits a problem it has seen before, it "turns the wheel" for that problem.
Each turn asks for a stronger fix. After four turns the problem has a lasting fix, and every agent
that shares the wheel knows about it.

It works with **any agent that can run a shell command**: Claude Code, Codex, Cursor, Gemini,
Antigravity, OpenCode, Hermes, your own scripts. Several agents can share one wheel, even on different machines.

## How it works

```
1st time   NOTICE   write down what happened
2nd time   LESSON   a short rule: "when X, do Y"
3rd time   GUARD    a check every agent sees before a similar task
4th time   FIX      the agent asks you for a lasting fix (a script, a test, a setting)
again?     REGRESSED: the fix did not hold, back to GUARD
```

For example:

```bash
$ wheel guard fix the npm build
☸ guards for this task (check each before you start):
- [npm-deps-half-installed] run npm ls --depth=0 before trusting node_modules
```

## Install

```bash
gh repo clone britexstudy-gif/wheel ~/projects/wheel && ~/projects/wheel/install.sh
```

That's it. The installer adds the skill to every agent it finds on your machine (Claude Code, Codex,
OpenCode, Hermes, Antigravity, DeepSeek Harness and the shared `~/.agents/skills` folder), puts the
`wheel` command in `~/.local/bin`, and checks the result. Nothing else to install: just Python 3.

| Want to... | Run |
|---|---|
| add it to another agent too | `install.sh --skills-dir ~/.cursor/skills` |
| share one wheel between machines | `install.sh --remote my-server` |
| also write lessons into an Obsidian vault | `install.sh --vault ~/my-vault` |
| check everything is set up | `wheel doctor` |
| get the newest version | `wheel update` |
| remove it (your lessons stay) | `install.sh --uninstall` |

## Commands

| Command | What it does |
|---|---|
| `wheel guard <task words>` | before a task: the checks that match it |
| `wheel spin "<problem>" --agent <name> --evidence "<what happened>"` | after a mistake: turn its wheel |
| `wheel adapt <id> --change "<what changed>"` | mark a problem fixed (after you approved the fix) |
| `wheel status` | every wheel and how far it has turned |
| `wheel stats` | is it working? the repeat rate should go down |
| `wheel import-lessons` | turn an existing `Lessons.md` into wheels |

## Safe by design

- **You stay in charge.** Agents can write lessons and checks, but a lasting fix needs your OK.
  No agent can change the skill or its own rules on its own.
- **No secrets stored.** Tokens, API keys and `password=...` are replaced with `[REDACTED]`.
- **Many agents at once.** The ledger is one JSON file with a lock, so agents never overwrite each other.

## Files

| Path | What |
|---|---|
| `skills/wheel/SKILL.md` | the instructions every agent reads |
| `skills/wheel/team.md` | optional notes for one team setup (who does what, house rules) |
| `skills/wheel/wheel.py` | the `wheel` command, Python standard library only |
| `install.sh` | install, update and uninstall |
| `tests/` | run `python3 -m unittest` |

See [CHANGELOG.md](CHANGELOG.md) for what changed.
