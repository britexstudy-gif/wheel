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

Pick the one line for your system. Each one installs the `wheel` command and adds the skill
to every agent it finds (Claude Code, Codex, OpenCode, Hermes, Antigravity, DeepSeek Harness
and the shared `~/.agents/skills` folder). You only need Python 3.10 or newer.

**macOS or Linux**

```bash
curl -fsSL https://raw.githubusercontent.com/britexstudy-gif/wheel/main/install.sh | sh
```

**Windows (PowerShell)**

```powershell
irm https://raw.githubusercontent.com/britexstudy-gif/wheel/main/install.ps1 | iex
```

**Homebrew**

```bash
brew tap britexstudy-gif/wheel https://github.com/britexstudy-gif/wheel && brew install agent-wheel && wheel setup
```

**pip, pipx or uv**

```bash
uv tool install git+https://github.com/britexstudy-gif/wheel && wheel setup
pipx install git+https://github.com/britexstudy-gif/wheel && wheel setup
pip install git+https://github.com/britexstudy-gif/wheel && wheel setup
```

| Want to... | Run |
|---|---|
| add it to another agent too | `wheel setup --skills-dir ~/.cursor/skills` |
| share one wheel between machines | `wheel setup --remote my-server` |
| also write lessons into an Obsidian vault | `wheel setup --vault ~/my-vault` |
| check everything is set up | `wheel doctor` |
| get the newest version | `wheel update` |
| remove it from your agents (your lessons stay) | `wheel setup --uninstall` |

With the curl line, options go after `sh -s --`, for example `... | sh -s -- --remote my-server`.
On Windows, set them first: `$env:WHEEL_ARGS="--remote my-server"`.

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
| `src/agent_wheel/skill/SKILL.md` | the instructions every agent reads |
| `src/agent_wheel/cli.py` | the `wheel` command, Python standard library only |
| `src/agent_wheel/agents.py` | finds your agents and adds, checks and updates the skill |
| `install.sh`, `install.ps1` | the one-line installers |
| `Formula/agent-wheel.rb` | the Homebrew formula |
| `tests/` | run `python3 -m unittest` |

Notes that only fit your own setup (who does what, house rules) go in `~/.wheel/team.md`.
`wheel setup` copies that file next to the skill for every agent.

See [CHANGELOG.md](CHANGELOG.md) for what changed.
