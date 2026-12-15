"""Put the wheel skill into every AI agent's skills folder, keep it fresh, check it, update it.

Works the same on macOS, Linux and Windows. Copies are marked with a `.agent-wheel` file,
so setup only ever replaces or removes its own copies.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import __version__

SOURCE = "git+https://github.com/britexstudy-gif/wheel"
MARKER = ".agent-wheel"
SKILL_SRC = Path(__file__).resolve().parent / "skill"

# agent: (folder that proves the agent is installed, its skills folder). "shared" is always set up.
AGENT_DIRS = {
    "shared": (".agents", ".agents/skills"),
    "claude": (".claude", ".claude/skills"),
    "codex": (".codex", ".codex/skills"),
    "opencode": (".config/opencode", ".config/opencode/skills"),
    "hermes": (".hermes", ".hermes/skills/productivity"),
    "antigravity": (".gemini", ".gemini/config/skills"),
    "harness": (".deepseek", ".deepseek/skills"),
}


def wheel_home() -> Path:
    return Path(os.environ.get("WHEEL_HOME_DIR", Path.home() / ".wheel"))


def conf_path() -> Path:
    return wheel_home() / "config"


def read_conf() -> dict:
    out = {}
    p = conf_path()
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    return out


def write_conf(**changes) -> dict:
    """Set keys; a value of "" or None removes the key."""
    c = read_conf()
    for k, v in changes.items():
        if v:
            c[k] = str(v)
        else:
            c.pop(k, None)
    p = conf_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(f"{k}={v}\n" for k, v in c.items()), encoding="utf-8")
    return c


def archive(path: Path, label: str) -> Path:
    dest = Path.home() / "archive" / f"{label}-{time.strftime('%Y%m%d-%H%M%S')}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(path), str(dest))
    return dest


def is_ours(p: Path) -> bool:
    return p.is_dir() and not p.is_symlink() and (p / MARKER).exists()


def copy_skill(target: Path) -> None:
    """Write a fresh copy of the skill into target (a .../skills/wheel folder)."""
    if target.is_symlink():  # older installs linked to a repo checkout
        target.unlink()
    elif target.exists() and not is_ours(target):
        archive(target, "wheel-copy")
    elif target.exists():
        shutil.rmtree(target)
    shutil.copytree(SKILL_SRC, target, ignore=shutil.ignore_patterns("__pycache__"))
    team = wheel_home() / "team.md"
    if team.exists():
        shutil.copy2(team, target / "team.md")
    (target / MARKER).write_text(__version__ + "\n", encoding="utf-8")


def skill_dirs(conf: dict) -> list[Path]:
    return [Path(d) for d in conf.get("skill_dirs", "").split(os.pathsep) if d]


def refresh() -> None:
    """After an upgrade, quietly refresh skill copies that carry an older version."""
    try:
        for d in skill_dirs(read_conf()):
            t = d / "wheel"
            if is_ours(t) and (t / MARKER).read_text(encoding="utf-8").strip() != __version__:
                copy_skill(t)
    except OSError:
        pass


def ssh_has_wheel(host: str) -> bool:
    if not shutil.which("ssh"):
        return False
    try:
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", host,
                            "~/.local/bin/wheel --version"], capture_output=True, text=True, timeout=15)
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def setup(a) -> int:
    say = (lambda *x: None) if a.quiet else print
    home = Path.home()
    conf = read_conf()

    if a.uninstall:
        for d in skill_dirs(conf) + [Path(x) for x in a.skills_dir]:
            t = d / "wheel"
            if is_ours(t) or t.is_symlink():
                shutil.rmtree(t) if is_ours(t) else t.unlink()
                say(f"removed  {t}")
        write_conf(skill_dirs="")
        say("☸ removed the skill from your agents. Your lessons and ledger were kept.")
        say("  To remove the command too: uv tool uninstall agent-wheel, pipx uninstall agent-wheel, "
            "brew uninstall agent-wheel, or delete ~/.wheel/venv")
        return 0

    # the older skill this one replaced
    old = home / ".agents" / "skills" / "adapt-recruit-improve"
    if old.is_dir() and not old.is_symlink():
        say(f"archived the old adapt-recruit-improve skill to {archive(old, 'adapt-recruit-improve')}")

    dirs = []
    for name, (proof, skills) in AGENT_DIRS.items():
        if name == "shared" or (home / proof).is_dir():
            dirs.append(home / skills)
    dirs += [Path(x).expanduser() for x in a.skills_dir]
    dirs += [d for d in skill_dirs(conf) if d not in dirs and d.exists()]

    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)
        stale = d / "adapt-recruit-improve"
        if stale.is_symlink():
            stale.unlink()
        copy_skill(d / "wheel")
        say(f"added    {d / 'wheel'}")

    changes = {"skill_dirs": os.pathsep.join(str(d) for d in dirs)}
    if a.vault:
        changes["vault"] = str(Path(a.vault).expanduser())
    elif not conf.get("vault") and (home / "vault" / "Agents").is_dir():
        changes["vault"] = str(home / "vault")
    if a.remote:
        changes["remote"] = a.remote
    elif a.local:
        changes["remote"] = ""
    elif not conf.get("remote") and not (changes.get("vault") or conf.get("vault")) \
            and ssh_has_wheel("homelab"):
        changes["remote"] = "homelab"
    if a.installer:
        changes["installer"] = a.installer
    conf = write_conf(**changes)

    where = f"on {conf['remote']} (over ssh)" if conf.get("remote") else "on this machine"
    say(f"ledger   {where}")
    if conf.get("vault"):
        say(f"notes    {conf['vault']}")
    say(f"☸ wheel {__version__} is ready for {len(dirs)} agent folder(s). "
        "Try: wheel guard <words about your task>")
    return 0


def doctor(a) -> int:
    from . import cli
    ok = True

    def line(good, msg):
        nonlocal ok
        ok = ok and good is not False
        print(f"[{ {True: 'ok ', False: 'BAD', None: ' - '}[good] }] {msg}")

    conf = read_conf()
    print(f"☸ wheel {__version__}, python {sys.version.split()[0]}, installed with {conf.get('installer', 'unknown')}")
    host = cli.remote_host()
    if host:
        line(ssh_has_wheel(host), f"shared ledger on {host} (over ssh)")
    else:
        lp = cli.ledger_path()
        try:
            lp.parent.mkdir(parents=True, exist_ok=True)
            line(os.access(lp.parent, os.W_OK), f"ledger: {lp}")
        except OSError as e:
            line(False, f"ledger: {lp} ({e})")
        v = cli.vault()
        line(True if v else None, f"notes folder: {v}" if v else "notes folder: none (optional)")
    home = Path.home()
    for name, (proof, skills) in AGENT_DIRS.items():
        t = home / skills / "wheel"
        if name != "shared" and not (home / proof).is_dir():
            line(None, f"{name}: not installed here")
        elif is_ours(t):
            ver = (t / MARKER).read_text(encoding="utf-8").strip()
            line(ver == __version__, f"{name}: {t}" + ("" if ver == __version__ else f" (old {ver}: run wheel setup)"))
        else:
            line(False, f"{name}: skill missing, run: wheel setup")
    on_path = shutil.which("wheel")
    line(True if on_path else None, f"wheel on PATH: {on_path or 'not in this shell (open a new terminal)'}")
    return 0 if ok else 1


def safe_which(name: str) -> str | None:
    """Find a program on PATH, never in the current folder (Windows searches it first)."""
    cwd = Path.cwd().resolve()
    dirs = [d for d in os.environ.get("PATH", "").split(os.pathsep)
            if d not in ("", ".") and Path(d).is_absolute() and Path(d).resolve() != cwd]
    found = shutil.which(name, path=os.pathsep.join(dirs))
    if not found or Path(found).resolve().is_relative_to(cwd):
        return None
    return found


def update(a) -> int:
    how = read_conf().get("installer", "")
    src = os.environ.get("WHEEL_SOURCE", SOURCE)
    venv_py = wheel_home() / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    cmds = {
        "uv": ["uv", "tool", "install", "--force", src],
        "pipx": ["pipx", "install", "--force", src],
        "brew": ["brew", "upgrade", "agent-wheel"],
        "venv": [str(venv_py), "-m", "pip", "install", "-q", "--upgrade", src],
    }
    if how not in cmds:
        print("Don't know how wheel was installed. Rerun the one-line installer from the README.", file=sys.stderr)
        return 1
    cmd = cmds[how]
    if how != "venv":
        cmd[0] = safe_which(cmd[0]) or ""
    if not cmd[0] or not Path(cmd[0]).is_file():
        print(f"Can't find {how}. Rerun the one-line installer from the README.", file=sys.stderr)
        return 1
    r = subprocess.run(cmd)
    if r.returncode:
        return r.returncode
    exe = safe_which("wheel")
    if not exe:
        print("Upgraded. Run `wheel setup` to refresh your agents.")
        return 0
    return subprocess.run([exe, "setup", "--quiet"]).returncode
