#!/usr/bin/env python3
"""wheel: a shared learning loop for AI agents.

Works with any agent that can run a shell command. Every time an agent is hit by the same problem (a failure, a user correction,
a slow or wasted step), it spins that problem's wheel. Each turn asks for a
stronger response, until the agents are fully adapted to it:

  turn 1  NOTICE   log what happened, with evidence
  turn 2  LESSON   write a one-line "when X, do Y" lesson all agents read
  turn 3  GUARD    add a concrete check that runs before matching tasks
  turn 4  ADAPT    propose a permanent fix (script, skill or rule change)
                   to the user; it is marked adapted only after their OK

If an adapted problem hits again, its wheel is marked REGRESSED and drops back
to turn 3: the old fix did not hold and needs a new one.

Standard library only. One JSON ledger, file-locked, so several agents can
spin at once. It also renders a readable Agents/Wheel.md in the shared vault.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

__version__ = "0.3.0"
FULL = 4
STAGES = {1: "NOTICE", 2: "LESSON", 3: "GUARD", 4: "ADAPT"}
STOP = set("a an the and or of to in on for with is was be it its at by as from this that when then do does did not no".split())
AGENT_NAME = re.compile(r"^[a-z0-9][a-z0-9._-]{0,31}$")


def agent_name(v: str) -> str:
    v = v.strip().lower()
    if not AGENT_NAME.match(v):
        raise argparse.ArgumentTypeError("agent name: letters, digits, . _ - (max 32)")
    return v


# ---------- paths and config ----------

CONFIG = Path.home() / ".wheel" / "config"
AGENT_DIRS = {  # agent: (home folder that proves the agent is installed, skills folder)
    "shared": (".agents", ".agents/skills"),
    "claude": (".claude", ".claude/skills"),
    "opencode": (".config/opencode", ".config/opencode/skills"),
    "hermes": (".hermes", ".hermes/skills/productivity"),
    "antigravity": (".gemini", ".gemini/config/skills"),
    "harness": (".deepseek", ".deepseek/skills"),
    "codex": (".codex", ".codex/skills"),
}


def config() -> dict:
    """~/.wheel/config holds key=value lines, e.g. remote=myserver."""
    out = {}
    if CONFIG.exists():
        for line in CONFIG.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    return out


def remote_host() -> str | None:
    """Where the shared ledger lives when this machine has none (e.g. a laptop using a server's ledger)."""
    if os.environ.get("WHEEL_LOCAL") or os.environ.get("WHEEL_LEDGER") or os.environ.get("WHEEL_VAULT"):
        return None
    return os.environ.get("WHEEL_REMOTE") or config().get("remote") or None


def vault() -> Path | None:
    """A notes folder (e.g. an Obsidian vault) shared by the agents. Optional."""
    v = os.environ.get("WHEEL_VAULT") or config().get("vault")
    if v:
        return Path(v).expanduser()
    d = Path.home() / "vault"  # older installs: a vault at ~/vault with an Agents folder
    return d if (d / "Agents").is_dir() else None


def ledger_path() -> Path:
    env = os.environ.get("WHEEL_LEDGER")
    if env:
        return Path(env).expanduser()
    v = vault()
    if v:
        return v / "Agents" / "Wheel" / "ledger.json"
    return Path.home() / ".wheel" / "ledger.json"


# ---------- storage ----------

def empty() -> dict:
    return {"version": 1, "wheels": {}}


@contextmanager
def locked_ledger(write: bool = True):
    path = ledger_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = open(str(path) + ".lock", "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX if write else fcntl.LOCK_SH)
        data = json.loads(path.read_text()) if path.exists() and path.stat().st_size else empty()
        yield data
        if write:
            fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".ledger.")
            with os.fdopen(fd, "w") as f:
                json.dump(data, f, indent=1, ensure_ascii=False)
            os.replace(tmp, path)
            render(data)
    finally:
        fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()


# ---------- matching ----------

def stem(w: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def tokens(text: str) -> set[str]:
    return {stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 1}


SECRET_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9]{20,}|hf_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}"
    r"|xox[abp]-[A-Za-z0-9-]{10,}|eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"
    r"|(?i:(?:api[_-]?key|token|secret|password|passwd)\s*[=:]\s*)\S+)")


def scrub(text: str | None) -> str | None:
    """Never store secrets in the shared ledger."""
    return SECRET_RE.sub("[REDACTED]", text) if text else text


def slug(text: str) -> str:
    words = [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP][:6]
    return "-".join(words) or "unnamed"


def similarity(a: str, b: str) -> float:
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def find(data: dict, phenomenon: str, threshold: float = 0.5):
    w = data["wheels"]
    if phenomenon in w:
        return phenomenon, 1.0
    s = slug(phenomenon)
    if s in w:
        return s, 1.0
    best, score = None, 0.0
    for wid, wh in w.items():
        sc = max(similarity(phenomenon, wh["phenomenon"]),
                 *(similarity(phenomenon, a) for a in wh.get("aliases", [])), 0.0)
        if sc > score:
            best, score = wid, sc
    return (best, score) if score >= threshold else (None, score)


# ---------- helpers ----------

def today() -> str:
    return dt.date.today().isoformat()


def dots(turn: int) -> str:
    t = min(turn, FULL)
    return "●" * t + "○" * (FULL - t)


def append_lesson(agent: str, lesson: str) -> str:
    v = vault()
    if not v:
        return "no vault found: write this lesson with obsidian_write instead"
    f = v / "Agents" / "Lessons.md"
    f.parent.mkdir(parents=True, exist_ok=True)
    old = f.read_text() if f.exists() else "# Lessons all agents learned\n\n"
    if lesson.lower() in old.lower():
        return "lesson already in Lessons.md"
    line = f"- {today()} [{agent}] {lesson} (wheel)\n"
    if not old.endswith("\n"):
        old += "\n"
    f.write_text(old + line)
    return "lesson appended to Agents/Lessons.md"


# ---------- commands ----------

def cmd_spin(a) -> int:
    agent = a.agent.lower()
    for f in ("phenomenon", "evidence", "lesson", "guard", "proposal"):
        setattr(a, f, scrub(getattr(a, f)))
    with locked_ledger() as data:
        wid, score = (None, 0.0) if a.new else find(data, a.phenomenon)
        if wid is None:
            wid = slug(a.phenomenon)
            n = 2
            while wid in data["wheels"]:
                wid = f"{slug(a.phenomenon)}-{n}"
                n += 1
            data["wheels"][wid] = {
                "phenomenon": a.phenomenon, "aliases": [], "turn": 0,
                "status": "spinning", "created": today(), "hits": [],
                "lesson": None, "guard": None, "proposal": None, "adaptation": None,
                "tags": sorted(tokens(a.phenomenon)),
            }
        wh = data["wheels"][wid]
        if a.phenomenon != wh["phenomenon"] and a.phenomenon not in wh["aliases"]:
            wh["aliases"].append(a.phenomenon)
        wh["hits"].append({"date": today(), "agent": agent, "evidence": a.evidence})

        notes = []
        if wh["status"] == "adapted":
            wh["status"] = "regressed"
            wh["turn"] = 3
            wh.setdefault("failed_fixes", []).append(wh["adaptation"])
            wh["proposal"] = None
            notes.append("REGRESSED: this was adapted, but it hit again. The fix "
                         f"'{wh['adaptation']}' did not hold. Find out why, then improve "
                         "the guard or propose a new fix.")
        else:
            wh["turn"] = min(wh["turn"] + 1, FULL)

        t = wh["turn"]
        if a.lesson:
            wh["lesson"] = a.lesson
        if a.guard:
            wh["guard"] = a.guard
        if a.proposal:
            wh["proposal"] = a.proposal

        need = None
        if t >= 2 and wh["lesson"] is None:
            need = 'turn 2 needs --lesson "when X, do Y (why: Z)"'
        elif t >= 3 and wh["guard"] is None:
            need = 'turn 3 needs --guard "a check to run before matching tasks"'
        elif t >= FULL and wh["proposal"] is None:
            need = 'turn 4 needs --proposal "the permanent fix to ask the user about"'
        if need:
            notes.append("TODO: spin again with the same phenomenon and " + need)

        if t >= 2 and wh["lesson"] and not wh.get("lesson_written"):
            notes.append(append_lesson(agent, wh["lesson"]))
            wh["lesson_written"] = True
        if t >= FULL and wh["proposal"]:
            wh["status"] = "proposed"
            notes.append("FULL TURN: ask the user to approve this fix: "
                         f"{wh['proposal']!r}. After a yes and once it is done, run "
                         f"`wheel adapt {wid} --change \"what you did\"`.")

    matched = f" (matched {score:.0%})" if 0 < score < 1 else ""
    print(f"☸ {wid}{matched}  turn {t}/{FULL} {dots(t)}  {STAGES[min(t, FULL)]}  [{wh['status']}]")
    for n in notes:
        print("  " + n)
    return 0


def cmd_adapt(a) -> int:
    with locked_ledger() as data:
        wid, _ = find(data, a.id)
        if not wid:
            print(f"no wheel matches {a.id!r}", file=sys.stderr)
            return 1
        wh = data["wheels"][wid]
        wh.update(turn=FULL, status="adapted", adaptation=a.change, adapted=today())
    print(f"☸ {wid}  {dots(FULL)}  ADAPTED: {a.change}")
    return 0


def cmd_guard(a) -> int:
    query = " ".join(a.keywords)
    with locked_ledger(write=False) as data:
        rows = []
        for wid, wh in data["wheels"].items():
            if wh["turn"] < 2:
                continue
            text = " ".join([wh["phenomenon"], *wh.get("aliases", []),
                             wh.get("lesson") or "", wh.get("guard") or ""])
            score = 1.0 if not query else len(tokens(query) & tokens(text)) / max(len(tokens(query)), 1)
            if score > 0:
                rows.append((score, wh["turn"], wid, wh))
    if not rows:
        print("☸ no guards match. Go ahead.")
        return 0
    rows.sort(key=lambda r: (-r[0], -r[1]))
    print("☸ guards for this task (check each before you start):")
    for _, _, wid, wh in rows[: a.limit]:
        flag = " REGRESSED" if wh["status"] == "regressed" else ""
        text = wh.get('guard') or wh.get('lesson') or ""
        if not a.full and len(text) > 220:
            text = text[:217].rstrip() + "..."
        print(f"- [{wid}]{flag} {text}")
        if wh.get("adaptation"):
            print(f"    fixed by: {wh['adaptation']}")
    return 0


def cmd_status(a) -> int:
    with locked_ledger(write=False) as data:
        w = data["wheels"]
    if not w:
        print("☸ the wheel has not turned yet.")
        return 0
    order = {"regressed": 0, "proposed": 1, "spinning": 2, "adapted": 3}
    for wid, wh in sorted(w.items(), key=lambda kv: (order.get(kv[1]["status"], 9), -kv[1]["turn"])):
        if a.open and wh["status"] == "adapted":
            continue
        print(f"{dots(wh['turn'])} {wh['status']:<9} {len(wh['hits']):>3} hits  {wid}")
    return 0


def stats(data: dict) -> dict:
    w = data["wheels"].values()
    hits = sum(len(x["hits"]) for x in w)
    adapted = sum(1 for x in w if x["status"] == "adapted")
    regressed = sum(1 for x in w if x["status"] == "regressed")
    repeat = sum(max(len(x["hits"]) - 1, 0) for x in w)
    return {"wheels": len(data["wheels"]), "hits": hits, "adapted": adapted,
            "regressed": regressed, "repeat_hits": repeat,
            "repeat_rate": round(repeat / hits, 3) if hits else 0.0}


def cmd_stats(a) -> int:
    with locked_ledger(write=False) as data:
        s = stats(data)
    print(json.dumps(s, indent=1) if a.json else
          f"☸ {s['wheels']} wheels, {s['hits']} hits, {s['adapted']} adapted, "
          f"{s['regressed']} regressed, repeat rate {s['repeat_rate']:.0%} (lower is better)")
    return 0


LESSON_RE = re.compile(r"^- (\d{4}-\d{2}-\d{2}) \[([a-z-]+)\] (.+?)\s*$")


def cmd_import(a) -> int:
    """Seed wheels from existing Agents/Lessons.md lines (turn 2, lesson already written)."""
    v = vault()
    f = v / "Agents" / "Lessons.md" if v else None
    if not f or not f.exists():
        print("no Agents/Lessons.md found", file=sys.stderr)
        return 1
    added = 0
    with locked_ledger() as data:
        known = {(wh.get("lesson") or "").lower() for wh in data["wheels"].values()}
        for line in f.read_text().splitlines():
            m = LESSON_RE.match(line.strip())
            if not m or line.rstrip().endswith("(wheel)"):
                continue
            date, agent, lesson = m.groups()
            if lesson.lower() in known:
                continue
            head = re.split(r"[,;(]| do | always | use ", lesson, maxsplit=1)[0]
            name = re.sub(r"^(when|for|if)\s+", "", head, flags=re.I).strip() or lesson[:60]
            wid, n = slug(name), 2
            while wid in data["wheels"]:
                wid, n = f"{slug(name)}-{n}", n + 1
            data["wheels"][wid] = {
                "phenomenon": name, "aliases": [], "turn": 2, "status": "spinning",
                "created": date, "hits": [{"date": date, "agent": agent, "evidence": "imported from Lessons.md"}],
                "lesson": lesson, "lesson_written": True, "guard": None, "proposal": None,
                "adaptation": None, "tags": sorted(tokens(name)),
            }
            known.add(lesson.lower())
            added += 1
    print(f"☸ imported {added} lessons as turn-2 wheels")
    return 0


def cmd_render(a) -> int:
    with locked_ledger(write=False) as data:
        out = render(data)
    print(out or "no vault: nothing rendered")
    return 0


def render(data: dict) -> str | None:
    v = vault()
    if not v:
        return None
    s = stats(data)
    lines = ["# The Wheel", "",
             "Written by `wheel` (do not edit by hand). Each problem that hits the agents again turns its "
             "wheel: notice, lesson, guard, adapt. Run `wheel guard <task words>` before a task.", "",
             f"**{s['wheels']}** wheels · **{s['hits']}** hits · **{s['adapted']}** adapted · "
             f"**{s['regressed']}** regressed · repeat rate **{s['repeat_rate']:.0%}**", "",
             "| Turn | Status | Problem | Guard / lesson | Hits |", "|---|---|---|---|---|"]
    order = {"regressed": 0, "proposed": 1, "spinning": 2, "adapted": 3}
    for wid, wh in sorted(data["wheels"].items(), key=lambda kv: (order.get(kv[1]["status"], 9), -kv[1]["turn"])):
        g = (wh.get("adaptation") and f"fixed: {wh['adaptation']}") or wh.get("guard") or wh.get("lesson") or ""
        cell = lambda x: str(x).replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {dots(wh['turn'])} | {wh['status']} | {cell(wh['phenomenon'])} | {cell(g)} | {len(wh['hits'])} |")
    out = v / "Agents" / "Wheel.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    return str(out)


def repo_dir() -> Path | None:
    d = Path(__file__).resolve().parents[2]
    return d if (d / ".git").exists() else None


def cmd_doctor(a) -> int:
    ok = True

    def line(good, msg):
        nonlocal ok
        ok = ok and good is not False
        mark = {True: "ok ", False: "BAD", None: " - "}[good]
        print(f"[{mark}] {msg}")

    print(f"☸ wheel {__version__}, python {sys.version.split()[0]}")
    host = remote_host()
    if host:
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", host,
                            "~/.local/bin/wheel", "--version"], capture_output=True, text=True)
        line(r.returncode == 0, f"remote ledger on {host}: " + (r.stdout.strip() or r.stderr.strip()[:120]))
    else:
        v = vault()
        line(True if v else None, f"vault: {v}" if v else "vault: none, using ~/.wheel (fine on one machine)")
        lp = ledger_path()
        try:
            lp.parent.mkdir(parents=True, exist_ok=True)
            line(os.access(lp.parent, os.W_OK), f"ledger: {lp}")
        except OSError as e:
            line(False, f"ledger: {lp} ({e})")
    skill = Path(__file__).resolve().parent
    for agent, (home, skills) in AGENT_DIRS.items():
        if not (Path.home() / home).exists():
            line(None, f"{agent}: not installed here")
            continue
        target = Path.home() / skills / "wheel"
        good = target.exists() and target.resolve() == skill
        line(good, f"{agent}: {target}" + ("" if good else "  (run install.sh)"))
    on_path = shutil.which("wheel")
    linked = (Path.home() / ".local" / "bin" / "wheel").exists()
    line(True if on_path else (None if linked else False),
         f"wheel on PATH: {on_path}" if on_path else
         ("~/.local/bin/wheel exists, but ~/.local/bin is not on this shell's PATH (use the full path)"
          if linked else "missing: run install.sh"))
    rd = repo_dir()
    line(True if rd else None, f"repo: {rd or 'not a git checkout (wheel update will not work)'}")
    return 0 if ok else 1


def cmd_update(a) -> int:
    rd = repo_dir()
    if not rd:
        print("not a git checkout: reinstall with install.sh", file=sys.stderr)
        return 1
    r = subprocess.run(["git", "-C", str(rd), "pull", "--ff-only"])
    if r.returncode:
        return r.returncode
    return subprocess.run(["bash", str(rd / "install.sh"), "--quiet"]).returncode


def forward(argv: list[str], host: str) -> int:
    cmd = "~/.local/bin/wheel " + " ".join(shlex.quote(x) for x in argv)
    return subprocess.run(["ssh", "-o", "ConnectTimeout=10", host, cmd]).returncode


# ---------- cli ----------

LOCAL_ONLY = {"doctor", "update", "--version", "-h", "--help"}

def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    host = remote_host()
    if host and argv and argv[0] not in LOCAL_ONLY:
        return forward(argv, host)

    p = argparse.ArgumentParser(prog="wheel", description="A shared learning loop for AI agents.")
    p.add_argument("--version", action="version", version=f"wheel {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("spin", help="a problem hit: turn its wheel")
    s.add_argument("phenomenon", help="short name of the problem, e.g. 'npm deps half installed'")
    s.add_argument("--agent", required=True, type=agent_name, help="your name: claude, codex, cursor, ...")
    s.add_argument("--evidence", required=True, help="what happened, one line")
    s.add_argument("--lesson", help="when X, do Y (why: Z)")
    s.add_argument("--guard", help="a check to run before matching tasks")
    s.add_argument("--proposal", help="the permanent fix to ask the user about")
    s.add_argument("--new", action="store_true", help="never merge into an existing wheel")
    s.set_defaults(fn=cmd_spin)

    s = sub.add_parser("adapt", help="mark a wheel fully adapted (only after the user approved the fix)")
    s.add_argument("id")
    s.add_argument("--change", required=True, help="what was changed")
    s.set_defaults(fn=cmd_adapt)

    s = sub.add_parser("guard", help="before a task: show guards that match its words")
    s.add_argument("keywords", nargs="*")
    s.add_argument("--limit", type=int, default=8)
    s.add_argument("--full", action="store_true", help="do not shorten long lessons")
    s.set_defaults(fn=cmd_guard)

    s = sub.add_parser("status", help="list wheels")
    s.add_argument("--open", action="store_true", help="hide adapted wheels")
    s.set_defaults(fn=cmd_status)

    s = sub.add_parser("stats", help="is the loop working? repeat rate should fall")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_stats)

    s = sub.add_parser("import-lessons", help="seed wheels from Agents/Lessons.md (safe to rerun)")
    s.set_defaults(fn=cmd_import)

    s = sub.add_parser("doctor", help="check the install: links, ledger, PATH, remote")
    s.set_defaults(fn=cmd_doctor)

    s = sub.add_parser("update", help="git pull the wheel repo and relink")
    s.set_defaults(fn=cmd_update)

    s = sub.add_parser("render", help="rewrite Agents/Wheel.md")
    s.set_defaults(fn=cmd_render)

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
