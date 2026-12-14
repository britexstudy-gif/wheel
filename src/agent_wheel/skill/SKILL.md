---
name: wheel
description: A learning loop for any AI agent. Before a task, check the lessons and guards that match it. After a mistake, a user correction or a wasted step, turn the wheel for that problem, so the same mistake gets a stronger fix each time it comes back, and every agent that shares the wheel learns it too. Use at the start of every task, when something fails, is slow or gets stuck, when the user corrects you or says "again / always / never / next time", and when a task ends.
---

# The wheel

A wheel is one problem that keeps coming back. Each time it hits, you turn it one step,
and each step asks for a stronger fix:

| Turn | Stage | You add | What it does |
|---|---|---|---|
| 1 ●○○○ | Notice | what happened | logs it; a one-off can stop here |
| 2 ●●○○ | Lesson | `--lesson "when X, do Y (why: Z)"` | a rule every agent sees |
| 3 ●●●○ | Guard | `--guard "check this first"` | shown before any task that matches |
| 4 ●●●● | Fix | `--proposal "the lasting fix"` | you ask the user for a real fix (script, test, config) |

If a fixed problem hits again, the wheel says **REGRESSED** and goes back to turn 3: the fix did not hold.

All agents that share the wheel share the turns. One agent's mistake teaches all of them.

Run it with `wheel <command>`. If the command is missing, install it with the one-line command in the wheel README, then run `wheel doctor`.

## 1. Before a task

1. **Run the guards:** `wheel guard <3-6 words about the task>`. Treat every line it prints as a check you must do.
   A `REGRESSED` line means an old fix failed there: be extra careful.
2. **Read the room.** Read the project's `README`, `AGENTS.md`, `CLAUDE.md` or `GEMINI.md`. Match its language,
   style and tools. Do not bring in a new tool when the project already has one.
3. **Match the user.** Short, plain answers unless they ask for depth. Use their words and their language.
4. **Size the task.** Small: just do it. Medium: short plan, do it, check it. Large or in several parts:
   split it up or hand parts to other agents if you can (section 3).
5. **If [team.md](team.md) is present,** read it too. It holds this setup's agents, shared memory and house rules.

## 2. After a hit: turn the wheel

A **hit** is: the user corrected you, a step failed and had to be redone, you wasted time on something
avoidable, or a guard did not stop a problem. Turn the wheel once per distinct problem:

```
wheel spin "<short problem name>" --agent <your name> --evidence "<what happened, one line>"
```

- **Name the problem the way it will show up next time** ("npm deps half installed", "render crashes on optix"),
  not after today's task. `wheel` joins it to an existing wheel when the words match and prints which one.
  If it picked the wrong one, spin again with `--new`.
- **When the output says `TODO`,** spin again with what it asks for (`--lesson`, `--guard` or `--proposal`).
  You may add them early when the fix is obvious, but never spin twice for one hit to rush a wheel.
- **At turn 4,** ask the user in chat to approve the fix. Only after their yes, and once the fix is in
  and checked, run `wheel adapt <id> --change "<what you changed>"`.
- **No secrets in a spin.** `wheel` hides tokens and keys it recognises, but do not rely on that.

When the task ends, take 10 seconds: what went wrong, what was slow, what did the user correct? Spin for each.

## 3. Working with other agents

Hand work to another agent when parts can run in parallel, need a strength it has, would outlast your
session, or you are stuck after two real tries.

- **One brief per agent:** what, where (paths), what "done" looks like, and the limits below. The other agent
  has none of your context, so never write "see above".
- **Pass the guards on:** paste the `wheel guard` lines that apply into the brief.
- **Check the result** before you report it. Another agent's "done" is a claim, not proof.
- **One hand-off per piece.** No endless loops of agents handing work around.

## 4. Is the loop working?

`wheel stats` shows the **repeat rate**: hits on problems already seen, out of all hits. It should fall over time.
When the wheel itself fails (a guard missed a task it should have caught, a lesson was too vague, two different
problems got joined), spin it like any problem, with a name that starts with `wheel:`. Its turn-4 fix is a change
to this skill or to `wheel.py`, made only after the user's OK and only if the repo's tests pass, with a new test
for the case that failed.

## Never

- Change this skill, `wheel.py`, the ledger or the board by hand, or without the user's OK. Use the `wheel` command.
- Store or print passwords, API keys or tokens.
- Install packages, download models or delete files without the user's OK. Move things to an archive folder instead of deleting.
- Stop or break services the user runs.
- Run sudo. Give the user the command instead.
