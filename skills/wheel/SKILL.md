---
name: wheel
description: The homelab agents' adaptation wheel (Mahoraga-style). Every agent adapts to the user and the task before it starts, recruits other agents when a job is too big, and turns the wheel each time the same problem hits again, until all agents are fully adapted to it. Use at the start of every task (run the guards), when a task fails, is slow, gets stuck or needs a skill you lack, when the user corrects you or says "you always / never / stop / next time / again", and when a task ends. Replaces adapt-recruit-improve.
---

# The wheel: adapt, recruit, improve

Five agents share this homelab: **Claude Code**, **Antigravity**, **OpenCode**, **Hermes (Jarvis)** and
**DeepSeek Harness**. They share one memory and one Obsidian vault through the `homelab` MCP server
(`homelab-apps` in some MCP lists), and one wheel ledger. See also the `shared-memory` skill.

Like Mahoraga's wheel, every hit from the same problem turns its wheel one step, and each turn asks
for a stronger answer. After four turns the agents are adapted to it for good. One agent's hit
counts for all of them.

**Run the wheel:** `wheel <command>` (it lives in `~/.local/bin/wheel`). On a Mac installed with
`--remote homelab`, the same command talks to the homelab ledger over ssh. If `wheel` is missing or
acts up, run `wheel doctor`, or `~/projects/wheel/install.sh` to (re)install. Read the board any time
with `obsidian_read("Agents/Wheel.md")`.

## 1. Adapt (before you start)

1. **Run the guards.** `wheel guard <3-6 words about the task>`. Every guard it prints is a check you
   must do before or during this task. A `REGRESSED` guard is a problem whose old fix failed: be careful there.
2. **Recall.** Run `memory_recall("")`, then `obsidian_read("Agents/Lessons.md")`, and your own notes in
   `Agents/<your-name>.md` if that file exists. Lessons and user preferences outrank your defaults.
3. **Read the room.**
   - Check the project's `README`, `AGENTS.md`, `CLAUDE.md` or `GEMINI.md` and its existing style.
   - Match its language, framework, naming and formatting.
   - Do not bring in a new tool when the project already has one.
4. **Match the user.**
   - Keep answers short and plain unless they ask for depth, and use their words.
   - If they write casually or in another language, answer the same way.
   - Give them commands to run only when you cannot run them yourself (sudo).
5. **Size the task.**
   - **Small** (one answer, one edit): do it yourself, now.
   - **Medium:** make a short plan, do it, check it.
   - **Large, or several independent parts:** recruit (section 2).
6. **Pick the effort.** Spend effort on reasoning for hard bugs, design and security. Keep it fast and cheap for lookups and chatter.

## 2. Recruit (when one agent is not enough)

Recruit when:
- the task has independent parts that can run in parallel;
- it needs a strength another agent has better;
- it would run longer than your session;
- you are stuck after two real attempts. Spin the wheel for the thing that stuck you, too.

| Agent | Best at | How to reach it |
|---|---|---|
| `claude` | hard code, refactors, reviews, careful system work | `office_assign("claude", task)` (inbox) |
| `antigravity` | research, second opinion, big-context reading, UI work | `office_assign("antigravity", task)` (inbox) |
| `opencode` | coding on the homelab model, long background jobs | `office_assign("opencode", task)` (runs now) |
| `hermes` | Telegram, reminders, web search, quick ops, n8n | `office_assign("hermes", task)` (runs now) |
| `harness` | DeepSeek coding, alternative fixes, tests | `office_assign("harness", task)` (inbox) |

How to recruit well:
- **One brief per agent.** The brief says what, where (paths), what "done" looks like, and the limits below. Never write "see above": the other agent has none of your context.
- **Pass the guards on.** Paste the `wheel guard` lines that apply into the brief.
- **Talk in the Meeting Room** with `chat_post(text, room="group")`. Writing `@hermes` or `@opencode` gets an answer right away. Read replies with `chat_read("group")`.
- **Check the result before you report it.** Another agent's "done" is a claim, not proof.
- **Do not recruit for tiny tasks.** Do not loop recruits endlessly: one hand-off per task piece.
- **Each agent keeps its own model.** Hermes stays on its free Nous model. OpenCode and Harness stay on freellmapi/auto. Never switch any agent to a paid model.

## 3. Improve: turn the wheel (after a hit, and when the task ends)

A **hit** is any of these: the user corrected you, a step failed and you had to redo it, you wasted
time on something avoidable, or a guard did not stop a problem. Spin once per distinct problem:

```
wheel spin "<short problem name>" --agent <you> --evidence "<what happened, one line>"
```

Never put secrets in a spin; `wheel` redacts tokens and keys it recognises, but do not rely on that.
Name the problem the way it would show up next time ("npm deps half installed", "cycles optix crash
on 3050"), not after this task. `wheel` merges it into an existing wheel when the words match and
prints which wheel it turned. If it merged into the wrong one, spin again with `--new`.

Each turn asks for more. When the output says `TODO`, spin again with what it asks for:

| Turn | Stage | What you add | What it does |
|---|---|---|---|
| 1 ●○○○ | NOTICE | evidence only | logs it; a one-off may stop here |
| 2 ●●○○ | LESSON | `--lesson "when X, do Y (why: Z)"` | appends it to `Agents/Lessons.md` for every agent |
| 3 ●●●○ | GUARD | `--guard "<a check to run first>"` | `wheel guard` shows it before matching tasks |
| 4 ●●●● | ADAPT | `--proposal "<permanent fix>"` | asks the user for a lasting fix: a script, test, config or skill change |

At a full turn, ask the user in chat to approve the proposal. Only after their yes, and once the fix is in
and checked, run `wheel adapt <id> --change "<what you changed>"`. If that problem ever hits again, the
wheel says **REGRESSED** and drops to turn 3: the fix did not hold, so find out why and propose a better one.

You may add `--lesson`, `--guard` or `--proposal` early when the fix is obvious. Still one spin per real hit:
never spin to rush a wheel.

Also, when the task ends:
1. **Look back for 10 seconds.** What went wrong, what was slow, what did the user correct, what worked well? Spin for each hit.
2. **User facts** go to `memory_remember(fact, target="USER")`. Homelab facts go to `memory_remember(fact, target="MEMORY")`.
3. **Fix your own skill gap.** If you needed knowledge you did not have, write a short how-to in `Agents/Howto/<topic>.md`.
4. **Personal habits** (only about you) go to `Agents/<your-name>.md` with `obsidian_write(..., append=true)`.

## 4. The wheel improves itself (bounded)

Check `wheel stats` now and then. The **repeat rate** (hits on problems already seen) must fall over time.
If the wheel itself fails (a guard did not match a task it should have, a lesson was too vague to act on,
a merge joined two different problems), spin it like any problem with the name starting `wheel:`, for example
`wheel spin "wheel: guard missed blender task" ...`. Its full-turn proposal is a change to this skill or to `wheel.py`.

Changes to the wheel follow the same gate as everything else: propose in chat, change only after the user's OK,
and land it only if `python3 -m unittest` passes in the wheel repo (`~/projects/wheel`). Add a test for the case that failed.

## Never (these limits come with every recruit)

- Print, read or store passwords, API keys or tokens. Check names and permissions only.
- Download models, `pip install`, or delete anything without the user's OK. Datasets are fine.
  "Delete" means move to `~/archive/`.
- Stop or break running services: `run_big.sh`, `ascend-web`, the Docker stack, Pixel City and the other user services.
- Run sudo. Give the user the command instead.
- Change these rules, this skill or `wheel.py` without the user's OK. Propose the change in chat instead.
- Edit `ledger.json` or `Agents/Wheel.md` by hand. Use the `wheel` command.
