#!/usr/bin/env python3
"""wheel: a shared, context-lean learning loop for AI agents.

Works with any agent that can run a shell command. Each recurring problem turns
its wheel toward a lasting fix:

  turn 1  NOTICE   log what happened (or fast-track on user correction)
  turn 2  LESSON   concise "when X, do Y" rule shown on matching tasks
  turn 3  GUARD    concrete pre-task check (optionally runnable via --check)
  turn 4  ADAPT    real fix (code, test, hook, config, or promoted rule),
                   verified and marked adapted after user OK

If an adapted problem hits again, its wheel is marked REGRESSED and drops back
to turn 3: the old fix did not hold and needs a better one.

Standard library only. One file-locked JSON ledger so many agents can share it.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from . import __version__, agents

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt

FULL = 4
STAGES = {1: "NOTICE", 2: "LESSON", 3: "GUARD", 4: "ADAPT"}
STOP = set(
    "a an the and or of to in on for with is was are were be been being it its at by as "
    "from this that these those when then do does did not no yes if but so than too very "
    "just also only still already again always never before after into about over under "
    "out up down off all any some each every more most other same such can could will "
    "would should may might must have has had get got make made use used using run ran "
    "try tried need want help please how what which who where why your our their you we "
    "they them fix fixed fixing check checking update updating add added adding change "
    "changing work working task issue problem".split()
)
AGENT_NAME = re.compile(r"^[a-z0-9][a-z0-9._-]{0,31}$")
PROMOTE_START = "<!-- wheel:start -->"
PROMOTE_END = "<!-- wheel:end -->"


def agent_name(v: str) -> str:
    v = v.strip().lower()
    if not AGENT_NAME.match(v):
        raise argparse.ArgumentTypeError("agent name: letters, digits, . _ - (max 32)")
    return v


# ---------- paths and config ----------

def config() -> dict:
    """~/.wheel/config holds key=value lines, e.g. remote=myserver, vault=~/notes."""
    return agents.read_conf()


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


def lock_file(f, exclusive: bool) -> None:
    if fcntl:
        fcntl.flock(f, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
    else:
        f.seek(0)
        while True:
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
                return
            except OSError:
                continue


def unlock_file(f) -> None:
    if fcntl:
        fcntl.flock(f, fcntl.LOCK_UN)
    else:
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


@contextmanager
def locked_ledger(write: bool = True):
    path = ledger_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = open(str(path) + ".lock", "a+")
    try:
        lock_file(lock, write)
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() and path.stat().st_size else empty()
        yield data
        if write:
            fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".ledger.")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=1, ensure_ascii=False)
            os.replace(tmp, path)
            render(data)
    finally:
        unlock_file(lock)
        lock.close()


# ---------- matching ----------

def stem(w: str) -> str:
    if len(w) > 5 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 5 and w.endswith("ing"):
        base = w[:-3]
        if len(base) > 2 and base[-1] == base[-2] and base[-1] in "bdgmnprt":
            base = base[:-1]
        return base
    if len(w) > 4 and w.endswith("ed"):
        base = w[:-2]
        if len(base) > 2 and base[-1] == base[-2] and base[-1] in "bdgmnprt":
            base = base[:-1]
        return base
    if len(w) > 4 and w.endswith("es") and w[-3] in "sxzho":
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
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
    if not words:
        words = re.findall(r"[a-z0-9]+", text.lower())[:6]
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
        if wh.get("status") == "retired":
            continue
        candidates = [wh["phenomenon"], *wh.get("aliases", [])]
        if wh.get("tags"):
            candidates.append(" ".join(wh["tags"]))
        sc = max((similarity(phenomenon, c) for c in candidates), default=0.0)
        if sc > score:
            best, score = wid, sc
    return (best, score) if score >= threshold else (None, score)


def near_match(data: dict, phenomenon: str, exclude: str, low: float = 0.3, high: float = 0.5) -> str | None:
    best, score = None, 0.0
    for wid, wh in data["wheels"].items():
        if wid == exclude or wh.get("status") == "retired":
            continue
        sc = max((similarity(phenomenon, c) for c in [wh["phenomenon"], *wh.get("aliases", [])]), default=0.0)
        if low <= sc < high and sc > score:
            best, score = wid, sc
    return best


# ---------- helpers ----------

def today() -> str:
    return dt.date.today().isoformat()


def dots(turn: int) -> str:
    t = min(turn, FULL)
    return "●" * t + "○" * (FULL - t)


def parse_tags(raw: str | None) -> list[str]:
    if not raw:
        return []
    return sorted({stem(w) for w in re.findall(r"[a-z0-9_-]+", raw.lower()) if w not in STOP and len(w) > 1})


def append_lesson(agent: str, lesson: str) -> str | None:
    v = vault()
    if not v:
        return None
    f = v / "Agents" / "Lessons.md"
    f.parent.mkdir(parents=True, exist_ok=True)
    old = f.read_text(encoding="utf-8") if f.exists() else "# Lessons all agents learned\n\n"
    if lesson.lower() in old.lower():
        return None
    line = f"- {today()} [{agent}] {lesson} (wheel)\n"
    if not old.endswith("\n"):
        old += "\n"
    f.write_text(old + line, encoding="utf-8")
    return "lesson -> Agents/Lessons.md"


def run_shell_check(cmd: str, timeout: int = 30) -> tuple[bool, str]:
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, f"timed out after {timeout}s"
    except OSError as e:
        return False, str(e)
    out = (r.stderr or r.stdout or "").strip().splitlines()
    tail = out[-1][:140] if out else ("ok" if r.returncode == 0 else f"exit {r.returncode}")
    return r.returncode == 0, tail


def promote_rule(path: Path, wid: str, text: str) -> Path:
    """Write or update a single concise rule inside a managed wheel block."""
    clean = " ".join(text.split())
    entry = f"- [{wid}] {clean}"
    path = path.expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = path.read_text(encoding="utf-8") if path.exists() else ""

    if PROMOTE_START in existing and PROMOTE_END in existing:
        before, rest = existing.split(PROMOTE_START, 1)
        block, after = rest.split(PROMOTE_END, 1)
        lines = [ln for ln in block.splitlines() if ln.strip()]
        prefix = f"- [{wid}] "
        replaced = False
        new_lines = []
        for ln in lines:
            if ln.startswith(prefix):
                new_lines.append(entry)
                replaced = True
            else:
                new_lines.append(ln)
        if not replaced:
            new_lines.append(entry)
        body = "\n".join(new_lines)
        updated = f"{before}{PROMOTE_START}\n{body}\n{PROMOTE_END}{after}"
    else:
        sep = "" if not existing else ("\n" if existing.endswith("\n") else "\n\n")
        updated = f"{existing}{sep}{PROMOTE_START}\n{entry}\n{PROMOTE_END}\n"

    path.write_text(updated, encoding="utf-8")
    return path


def is_guard_active(wh: dict) -> bool:
    if wh.get("status") in ("adapted", "retired"):
        return False
    return wh["turn"] >= 2 or bool(wh.get("guard") or wh.get("lesson"))


def wheel_todo(wid: str, wh: dict) -> str | None:
    t = wh["turn"]
    if t >= 2 and not wh.get("lesson"):
        return f'TODO: turn 2 needs --lesson; run: wheel refine {wid} --lesson "when X, do Y"'
    if t >= 3 and not wh.get("guard"):
        return f'TODO: turn 3 needs --guard; run: wheel refine {wid} --guard "check this first"'
    if t >= FULL and not wh.get("proposal"):
        return f'TODO: turn 4 needs --proposal; run: wheel refine {wid} --proposal "lasting fix"'
    return None


# ---------- commands ----------

def cmd_spin(a) -> int:
    agent = a.agent.lower()
    for f in ("phenomenon", "evidence", "lesson", "guard", "proposal", "check", "scope"):
        setattr(a, f, scrub(getattr(a, f)))
    extra_tags = parse_tags(a.tags)
    near = None

    with locked_ledger() as data:
        wid, score = (None, 0.0) if a.new else find(data, a.phenomenon)
        created = wid is None
        if created:
            wid = slug(a.phenomenon)
            n = 2
            while wid in data["wheels"]:
                wid = f"{slug(a.phenomenon)}-{n}"
                n += 1
            data["wheels"][wid] = {
                "phenomenon": a.phenomenon, "aliases": [], "turn": 0,
                "status": "spinning", "created": today(), "hits": [],
                "lesson": None, "guard": None, "proposal": None, "check": None,
                "adaptation": None, "scope": a.scope or None,
                "tags": sorted(tokens(a.phenomenon) | set(extra_tags)),
            }
            near = near_match(data, a.phenomenon, exclude=wid)

        wh = data["wheels"][wid]
        if a.phenomenon != wh["phenomenon"] and a.phenomenon not in wh["aliases"]:
            wh["aliases"].append(a.phenomenon)
        if extra_tags:
            wh["tags"] = sorted(set(wh.get("tags", [])) | set(extra_tags))
        if a.scope:
            wh["scope"] = a.scope

        hit = {"date": today(), "agent": agent, "evidence": a.evidence}
        if a.user:
            hit["user"] = True
        wh["hits"].append(hit)
        wh["last_hit"] = today()

        notes = []
        if wh["status"] == "adapted":
            wh["status"] = "regressed"
            wh["turn"] = 3
            wh.setdefault("failed_fixes", []).append(wh["adaptation"])
            wh["proposal"] = None
            notes.append(f"REGRESSED: prior fix {wh['adaptation']!r} did not hold. Tighten the guard or propose a stronger fix.")
        else:
            step = 1
            if wh["turn"] == 0 and a.user:
                step = 3 if a.guard else 2
            wh["turn"] = min(wh["turn"] + step, FULL)

        t = wh["turn"]
        if a.lesson:
            wh["lesson"] = a.lesson
        if a.guard:
            wh["guard"] = a.guard
        if a.proposal:
            wh["proposal"] = a.proposal
        if a.check:
            wh["check"] = a.check

        todo = wheel_todo(wid, wh)
        if todo:
            notes.append(todo)

        if t >= 2 and wh["lesson"] and not wh.get("lesson_written"):
            msg = append_lesson(agent, wh["lesson"])
            if msg:
                notes.append(msg)
            wh["lesson_written"] = True

        if t >= FULL and wh["proposal"]:
            wh["status"] = "proposed"
            notes.append(
                f"FULL TURN: ask user to OK fix: {wh['proposal']!r}. "
                f"Then apply & run: wheel adapt {wid} --change \"...\""
            )
        if near:
            notes.append(f"similar: {near} (merge: wheel merge {wid} {near})")

    matched = f" (matched {score:.0%})" if 0 < score < 1 else ""
    print(f"☸ {wid}{matched}  turn {t}/{FULL} {dots(t)}  {STAGES[min(t, FULL)]}  [{wh['status']}]")
    for n in notes:
        print("  " + n)
    return 0


def cmd_refine(a) -> int:
    """Update a wheel's lesson/guard/proposal/check/tags or retire it without recording a fake hit."""
    for f in ("lesson", "guard", "proposal", "check", "scope"):
        setattr(a, f, scrub(getattr(a, f)))
    extra_tags = parse_tags(a.tags)
    notes = []

    with locked_ledger() as data:
        wid, _ = find(data, a.id)
        if not wid:
            # Also check retired wheels by exact id when reopening
            if a.id in data["wheels"]:
                wid = a.id
            else:
                print(f"no wheel matches {a.id!r}", file=sys.stderr)
                return 1
        wh = data["wheels"][wid]
        if a.lesson:
            wh["lesson"] = a.lesson
        if a.guard:
            wh["guard"] = a.guard
        if a.proposal:
            wh["proposal"] = a.proposal
        if a.check is not None:
            wh["check"] = a.check or None
        if a.scope is not None:
            wh["scope"] = a.scope or None
        if extra_tags:
            wh["tags"] = sorted(set(wh.get("tags", [])) | set(extra_tags))
        if a.retire:
            wh["status"] = "retired"
            notes.append("retired (hidden from guards)")
        elif a.reopen and wh["status"] == "retired":
            wh["status"] = "spinning"
            notes.append("reopened")

        if wh["turn"] >= 2 and wh.get("lesson") and not wh.get("lesson_written"):
            agent = wh["hits"][-1]["agent"] if wh["hits"] else "agent"
            msg = append_lesson(agent, wh["lesson"])
            if msg:
                notes.append(msg)
            wh["lesson_written"] = True

        if wh["turn"] >= FULL and wh.get("proposal") and wh["status"] not in ("adapted", "retired"):
            wh["status"] = "proposed"
            notes.append(
                f"FULL TURN: ask user to OK fix: {wh['proposal']!r}. "
                f"Then apply & run: wheel adapt {wid} --change \"...\""
            )

    print(f"☸ {wid}  turn {wh['turn']}/{FULL} {dots(wh['turn'])}  [{wh['status']}] updated")
    for n in notes:
        print("  " + n)
    return 0


def cmd_merge(a) -> int:
    """Merge duplicate wheel src into dst so hits converge toward adaptation."""
    with locked_ledger() as data:
        src_id, _ = find(data, a.src)
        dst_id, _ = find(data, a.dst)
        if not src_id:
            print(f"no wheel matches {a.src!r}", file=sys.stderr)
            return 1
        if not dst_id:
            print(f"no wheel matches {a.dst!r}", file=sys.stderr)
            return 1
        if src_id == dst_id:
            print("source and target are the same wheel", file=sys.stderr)
            return 1

        src = data["wheels"][src_id]
        dst = data["wheels"][dst_id]

        aliases = list(dst.get("aliases", []))
        for cand in [src["phenomenon"], *src.get("aliases", [])]:
            if cand != dst["phenomenon"] and cand not in aliases:
                aliases.append(cand)
        dst["aliases"] = aliases
        dst["hits"] = sorted(dst["hits"] + src["hits"], key=lambda h: h.get("date", ""))
        dst["tags"] = sorted(set(dst.get("tags", [])) | set(src.get("tags", [])) | tokens(src["phenomenon"]))
        dst["last_hit"] = max(dst.get("last_hit", ""), src.get("last_hit", ""), dst["hits"][-1]["date"] if dst["hits"] else "")

        for field in ("lesson", "guard", "proposal", "check", "scope"):
            if not dst.get(field) and src.get(field):
                dst[field] = src[field]
        if src.get("failed_fixes"):
            dst.setdefault("failed_fixes", []).extend(src["failed_fixes"])

        if dst["status"] == "regressed" or src["status"] == "regressed":
            dst["status"] = "regressed"
            dst["turn"] = 3
        elif dst["status"] != "adapted":
            dst["turn"] = min(max(dst["turn"], src["turn"], len(dst["hits"])), FULL)
            if dst["turn"] >= FULL and dst.get("proposal"):
                dst["status"] = "proposed"

        del data["wheels"][src_id]
        todo = wheel_todo(dst_id, dst)

    print(f"☸ merged {src_id} -> {dst_id}  turn {dst['turn']}/{FULL} {dots(dst['turn'])}  [{dst['status']}] ({len(dst['hits'])} hits)")
    if todo:
        print("  " + todo)
    return 0


def cmd_adapt(a) -> int:
    change = scrub(a.change)
    check = scrub(a.check) if a.check else None
    rule_override = scrub(a.rule) if a.rule else None

    with locked_ledger(write=False) as data:
        wid, _ = find(data, a.id)
        if not wid:
            print(f"no wheel matches {a.id!r}", file=sys.stderr)
            return 1

    if a.verify:
        ok, detail = run_shell_check(a.verify, timeout=60)
        if not ok:
            print(f"☸ {wid}  VERIFY FAILED ({detail}) — not marked adapted", file=sys.stderr)
            return 1

    promoted_path = None
    with locked_ledger() as data:
        wid, _ = find(data, a.id)
        if not wid:
            print(f"no wheel matches {a.id!r}", file=sys.stderr)
            return 1
        wh = data["wheels"][wid]
        wh.update(turn=FULL, status="adapted", adaptation=change, adapted=today())
        if check:
            wh["check"] = check
        if a.verify:
            wh["verified_by"] = scrub(a.verify)
        if a.promote:
            rule_text = rule_override or wh.get("guard") or wh.get("lesson") or change
            promoted_path = promote_rule(Path(a.promote), wid, rule_text)
            wh["promoted_to"] = str(promoted_path)

    extra = []
    if a.verify:
        extra.append("verified")
    if promoted_path:
        extra.append(f"promoted -> {promoted_path}")
    suffix = f" ({', '.join(extra)})" if extra else ""
    print(f"☸ {wid}  {dots(FULL)}  ADAPTED: {change}{suffix}")
    return 0


def cmd_guard(a) -> int:
    query = " ".join(a.keywords)
    qt = tokens(query)
    if query and not qt:
        qt = {stem(w) for w in re.findall(r"[a-z0-9]+", query.lower()) if len(w) > 1}
    scope = (a.scope or "").strip().lower()

    with locked_ledger(write=False) as data:
        rows = []
        for wid, wh in data["wheels"].items():
            if wh.get("status") == "retired":
                continue
            if wh.get("status") == "adapted" and not a.all:
                continue
            if not a.all and not is_guard_active(wh):
                continue

            status_boost = {"regressed": 0.5, "proposed": 0.25}.get(wh["status"], 0.0)
            if not qt:
                score = 1.0 + status_boost
            else:
                title_toks = tokens(" ".join([wh["phenomenon"], *wh.get("aliases", []), *wh.get("tags", [])]))
                body_toks = tokens(" ".join([wh.get("guard") or "", wh.get("lesson") or "", wh.get("proposal") or ""]))
                title_hits = len(qt & title_toks)
                body_hits = len(qt & (body_toks - title_toks))
                if title_hits == 0 and body_hits == 0:
                    continue
                if len(qt) >= 3 and title_hits == 0 and body_hits < 2:
                    continue
                score = (title_hits * 1.5 + body_hits * 0.75) / len(qt) + status_boost
            if scope and (wh.get("scope") or "").lower() == scope:
                score += 0.2
            rows.append((score, wh["turn"], len(wh["hits"]), wid, wh))

    if not rows:
        print("☸ no guards match.")
        return 0

    rows.sort(key=lambda r: (-r[0], -r[1], -r[2]))
    selected = rows[: a.limit]
    budget = 0 if a.full else a.budget
    max_len = 0 if a.full else 160

    lines = ["☸ guards:"]
    used = len(lines[0])
    shown = []
    omitted = 0

    for _, _, _, wid, wh in selected:
        if wh["status"] == "regressed":
            tag = " REGRESSED:"
            text = wh.get("guard") or wh.get("lesson") or wh["phenomenon"]
        elif wh["status"] == "proposed":
            tag = " ADAPT:"
            text = wh.get("proposal") or wh.get("guard") or wh.get("lesson") or ""
        elif wh["status"] == "adapted":
            tag = " FIXED:"
            text = wh.get("adaptation") or wh.get("guard") or wh.get("lesson") or ""
        else:
            tag = ""
            text = wh.get("guard") or wh.get("lesson") or ""

        if max_len and len(text) > max_len:
            text = text[: max_len - 3].rstrip() + "..."
        line = f"- [{wid}]{tag} {text}"
        if wh.get("check") and not a.run:
            chk = f" | check: `{wh['check']}`"
            if not max_len or len(line) + len(chk) <= max_len + 60:
                line += chk

        if budget and shown and used + len(line) + 1 > budget:
            omitted += 1
            continue
        lines.append(line)
        used += len(line) + 1
        shown.append((wid, wh))

    extra_omitted = max(len(rows) - len(selected), 0) + omitted
    if extra_omitted:
        lines.append(f"  (+{extra_omitted} more; narrow keywords or pass --full)")
    print("\n".join(lines))

    rc = 0
    if a.run:
        for wid, wh in shown:
            cmd = wh.get("check")
            if not cmd:
                continue
            ok, detail = run_shell_check(cmd)
            print(f"  [{'PASS' if ok else 'FAIL'}] {wid}: {detail}")
            if not ok:
                rc = 1
    return rc


def cmd_status(a) -> int:
    with locked_ledger(write=False) as data:
        w = data["wheels"]
    if not w:
        print("☸ the wheel has not turned yet.")
        return 0
    order = {"regressed": 0, "proposed": 1, "spinning": 2, "adapted": 3, "retired": 4}
    shown = 0
    for wid, wh in sorted(w.items(), key=lambda kv: (order.get(kv[1]["status"], 9), -kv[1]["turn"])):
        if a.pending and wh["status"] not in ("regressed", "proposed"):
            continue
        if a.open and wh["status"] in ("adapted", "retired"):
            continue
        if not a.all and wh["status"] == "retired":
            continue
        print(f"{dots(wh['turn'])} {wh['status']:<9} {len(wh['hits']):>3} hits  {wid}")
        shown += 1
    if not shown:
        print("☸ none.")
    return 0


def stats(data: dict) -> dict:
    w = list(data["wheels"].values())
    hits = sum(len(x["hits"]) for x in w)
    adapted = sum(1 for x in w if x["status"] == "adapted")
    regressed = sum(1 for x in w if x["status"] == "regressed")
    pending = sum(1 for x in w if x["status"] in ("proposed", "regressed"))
    retired = sum(1 for x in w if x["status"] == "retired")
    active = sum(1 for x in w if is_guard_active(x))
    repeat = sum(max(len(x["hits"]) - 1, 0) for x in w)
    recurring = sum(1 for x in w if len(x["hits"]) >= 2 and x["status"] != "retired")
    return {
        "wheels": len(w),
        "hits": hits,
        "adapted": adapted,
        "regressed": regressed,
        "pending": pending,
        "active": active,
        "retired": retired,
        "repeat_hits": repeat,
        "repeat_rate": round(repeat / hits, 3) if hits else 0.0,
        "adapt_rate": round(adapted / recurring, 3) if recurring else 0.0,
    }


def cmd_stats(a) -> int:
    with locked_ledger(write=False) as data:
        s = stats(data)
    if a.json:
        print(json.dumps(s, indent=1))
    else:
        print(
            f"☸ {s['wheels']} wheels ({s['active']} active, {s['pending']} need adapt, "
            f"{s['adapted']} adapted, {s['regressed']} regressed) · "
            f"{s['hits']} hits · repeat {s['repeat_rate']:.0%} · adapt {s['adapt_rate']:.0%}"
        )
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
        for line in f.read_text(encoding="utf-8").splitlines():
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
                "created": date, "last_hit": date,
                "hits": [{"date": date, "agent": agent, "evidence": "imported from Lessons.md"}],
                "lesson": lesson, "lesson_written": True, "guard": None, "proposal": None,
                "check": None, "adaptation": None, "scope": None, "tags": sorted(tokens(name)),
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
    lines = [
        "# The Wheel", "",
        "Written by `wheel` (do not edit by hand). Each recurring problem turns its "
        "wheel: notice, lesson, guard, adapt. Run `wheel guard <task words>` before a task.", "",
        f"**{s['wheels']}** wheels · **{s['active']}** active · **{s['pending']}** need adapt · "
        f"**{s['adapted']}** adapted · **{s['regressed']}** regressed · "
        f"repeat **{s['repeat_rate']:.0%}** · adapt **{s['adapt_rate']:.0%}**", "",
        "| Turn | Status | Problem | Guard / fix | Hits |", "|---|---|---|---|---|",
    ]
    order = {"regressed": 0, "proposed": 1, "spinning": 2, "adapted": 3, "retired": 4}
    for wid, wh in sorted(data["wheels"].items(), key=lambda kv: (order.get(kv[1]["status"], 9), -kv[1]["turn"])):
        if wh.get("status") == "retired":
            continue
        g = (wh.get("adaptation") and f"fixed: {wh['adaptation']}") or wh.get("guard") or wh.get("lesson") or ""
        cell = lambda x: str(x).replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {dots(wh['turn'])} | {wh['status']} | {cell(wh['phenomenon'])} | {cell(g)} | {len(wh['hits'])} |")
    out = v / "Agents" / "Wheel.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(out)


def forward(argv: list[str], host: str) -> int:
    cmd = "~/.local/bin/wheel " + " ".join(shlex.quote(x) for x in argv)
    return subprocess.run(["ssh", "-o", "ConnectTimeout=10", host, cmd]).returncode


# ---------- cli ----------

LOCAL_ONLY = {"setup", "doctor", "update", "--version", "-h", "--help"}


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass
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
    s.add_argument("--lesson", help="when X, do Y")
    s.add_argument("--guard", help="a check to run before matching tasks")
    s.add_argument("--proposal", help="the permanent fix to ask the user about")
    s.add_argument("--check", help="optional shell command to verify the guard")
    s.add_argument("--tags", help="comma-separated extra keywords for matching")
    s.add_argument("--scope", help="optional project/repo scope name")
    s.add_argument("-u", "--user", action="store_true", help="user correction: fast-track past notice")
    s.add_argument("--new", action="store_true", help="never merge into an existing wheel")
    s.set_defaults(fn=cmd_spin)

    s = sub.add_parser("refine", help="update a wheel's rule, guard, check or status without adding a hit")
    s.add_argument("id")
    s.add_argument("--lesson", help="when X, do Y")
    s.add_argument("--guard", help="a check to run before matching tasks")
    s.add_argument("--proposal", help="the permanent fix to ask the user about")
    s.add_argument("--check", help="shell command for `wheel guard --run` (empty clears)")
    s.add_argument("--tags", help="comma-separated extra keywords")
    s.add_argument("--scope", help="project/repo scope name (empty clears)")
    s.add_argument("--retire", action="store_true", help="hide an obsolete wheel from guards")
    s.add_argument("--reopen", action="store_true", help="bring back a retired wheel")
    s.set_defaults(fn=cmd_refine)

    s = sub.add_parser("merge", help="combine two duplicate wheels into one")
    s.add_argument("src", help="wheel id to merge from (removed)")
    s.add_argument("dst", help="wheel id to keep")
    s.set_defaults(fn=cmd_merge)

    s = sub.add_parser("adapt", help="mark a wheel adapted after user OK (optionally verify & promote)")
    s.add_argument("id")
    s.add_argument("--change", required=True, help="what real change was made")
    s.add_argument("--verify", help="shell command that must pass before marking adapted")
    s.add_argument("--check", help="recurring shell check to catch regressions")
    s.add_argument("--promote", metavar="FILE", help="write a 1-line rule into FILE (e.g. AGENTS.md)")
    s.add_argument("--rule", help="override rule text written by --promote")
    s.set_defaults(fn=cmd_adapt)

    s = sub.add_parser("guard", help="before a task: show active guards that match its words")
    s.add_argument("keywords", nargs="*")
    s.add_argument("--limit", type=int, default=5)
    s.add_argument("--budget", type=int, default=900, help="max output chars (0 = unlimited)")
    s.add_argument("--scope", help="boost guards matching this project/repo")
    s.add_argument("--all", action="store_true", help="also show already-adapted wheels")
    s.add_argument("--run", action="store_true", help="execute attached --check commands")
    s.add_argument("--full", action="store_true", help="do not shorten lines or cap output")
    s.set_defaults(fn=cmd_guard)

    s = sub.add_parser("status", help="list wheels")
    s.add_argument("--open", action="store_true", help="hide adapted and retired wheels")
    s.add_argument("--pending", action="store_true", help="show only wheels waiting for adaptation")
    s.add_argument("--all", action="store_true", help="include retired wheels")
    s.set_defaults(fn=cmd_status)

    s = sub.add_parser("stats", help="is the loop working? repeat rate should fall, adapt rate rise")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_stats)

    s = sub.add_parser("import-lessons", help="seed wheels from Agents/Lessons.md (safe to rerun)")
    s.set_defaults(fn=cmd_import)

    s = sub.add_parser("setup", help="add the skill to every agent found on this machine")
    s.add_argument("--skills-dir", action="append", default=[], metavar="DIR",
                   help="also add it to this agent skills folder (repeat as needed)")
    s.add_argument("--remote", metavar="HOST", help="share the ledger kept on another machine (over ssh)")
    s.add_argument("--local", action="store_true", help="keep the ledger on this machine")
    s.add_argument("--vault", metavar="DIR", help="also write lessons and a board into this notes folder")
    s.add_argument("--uninstall", action="store_true", help="remove the skill from your agents")
    s.add_argument("--installer", help=argparse.SUPPRESS)
    s.add_argument("--quiet", action="store_true")
    s.set_defaults(fn=agents.setup)

    s = sub.add_parser("doctor", help="check the install: skill copies, ledger, PATH, remote")
    s.set_defaults(fn=agents.doctor)

    s = sub.add_parser("update", help="upgrade wheel and refresh the skill copies")
    s.set_defaults(fn=agents.update)

    s = sub.add_parser("render", help="rewrite Agents/Wheel.md")
    s.set_defaults(fn=cmd_render)

    a = p.parse_args(argv)
    if a.cmd not in ("setup", "update"):
        agents.refresh()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
