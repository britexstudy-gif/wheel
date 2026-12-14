# Team setup: the homelab

Read this only if you work on the homelab, or with its agents.

Five agents share the homelab: **Claude Code**, **Antigravity**, **OpenCode**, **Hermes (Jarvis)** and
**DeepSeek Harness**. They share one memory and one Obsidian vault through the `homelab` MCP server
(`homelab-apps` in some MCP lists), and one wheel ledger in `~/vault/Agents/Wheel/`. See the `shared-memory` skill.

## Before a task, also

- Run `memory_recall("")`, then `obsidian_read("Agents/Lessons.md")`, and your notes in `Agents/<your-name>.md` if it exists.
- Read the wheel board any time with `obsidian_read("Agents/Wheel.md")`.
- From a Mac, `wheel` talks to the homelab ledger over ssh (installed with `--remote homelab`).

## Who does what

| Agent | Best at | How to reach it |
|---|---|---|
| `claude` | hard code, refactors, reviews, careful system work | `office_assign("claude", task)` (inbox) |
| `antigravity` | research, second opinion, big-context reading, UI work | `office_assign("antigravity", task)` (inbox) |
| `opencode` | coding on the homelab model, long background jobs | `office_assign("opencode", task)` (runs now) |
| `hermes` | Telegram, reminders, web search, quick ops, n8n | `office_assign("hermes", task)` (runs now) |
| `harness` | DeepSeek coding, alternative fixes, tests | `office_assign("harness", task)` (inbox) |

Talk in the Meeting Room with `chat_post(text, room="group")`. `@hermes` or `@opencode` gets an answer right away.
Read replies with `chat_read("group")`.

## House rules

- Each agent keeps its own model. Hermes stays on its free Nous model. OpenCode and Harness stay on freellmapi/auto.
  Never switch any agent to a paid model.
- User facts go to `memory_remember(fact, target="USER")`, homelab facts to `memory_remember(fact, target="MEMORY")`.
- Missing know-how goes in a short note at `Agents/Howto/<topic>.md`.
- Datasets may be downloaded without asking. Models, `pip install` and deletes need the user's OK.
  "Delete" means move to `~/archive/`.
- Never stop `run_big.sh`, `ascend-web`, the Docker stack, Pixel City or the other user services.
