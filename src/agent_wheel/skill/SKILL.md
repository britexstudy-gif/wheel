---
name: wheel
description: Context-lean learning loop for AI agents. Check matching guards before non-trivial tasks; after a mistake, wasted step, or user correction ("again/always/never"), spin the wheel so repeated issues get real lasting fixes.
---

# wheel

Shared learning loop. Each repeat escalates a problem toward a real fix:
`1 Notice ●○○○` → `2 Lesson ●●○○` → `3 Guard ●●●○` → `4 Adapt ●●●●` (regressions drop to 3 `REGRESSED`).

If [team.md](team.md) exists next to this file, read it.

## 1. Before non-trivial tasks (skip for trivial Q&A)

```bash
wheel guard <2-5 domain words>          # add --run to execute attached checks
```

Follow every returned line. If a line says `ADAPT:` or `REGRESSED:`, address it before repeating old mistakes.

## 2. After a mistake, wasted step, or user correction

Spin **once** per distinct problem, naming it by how it recurs (not today's task). Include `--lesson` / `--guard` / `--proposal` / `--check` right away when already clear to avoid extra calls:

```bash
wheel spin "<short problem name>" --agent <name> --evidence "<one line>"
```

- **User corrected you?** Add `-u` (and `--lesson` or `--guard`) so it activates on turn 1 instead of waiting for a repeat.
- **Output shows `TODO`?** Fill it with `wheel refine <id> --lesson|--guard|--proposal|--check "..."` — **never spin twice for one hit.**
- **Output shows `similar: <other>`?** Consolidate duplicates with `wheel merge <new> <other>`.

## 3. Actually adapt (Turn 4, or sooner if user approves)

Propose a **concrete, lasting fix** — a test, script check, linter/hook, config change, or a 1-line rule promoted into project instructions (`AGENTS.md` / `CLAUDE.md`). Never just log vague advice.

After user approval, apply the change, verify it, and close the loop:

```bash
wheel adapt <id> --change "<what changed>" --verify "<test/check cmd>" [--promote AGENTS.md]
```

## Hygiene & safety

- Check health with `wheel status --pending`, `wheel status --stale`, and `wheel stats`. Retire obsolete wheels with `wheel refine <id> --retire`.
- Scope is auto-detected from git (use `--global` for cross-repo rules); error codes in `--evidence` auto-link matching issues.
- Never store secrets, hand-edit the ledger/skill, or make lasting rule/code changes without user OK.
