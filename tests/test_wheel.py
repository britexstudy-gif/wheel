import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agent_wheel import agents, cli as wheel  # noqa: E402


def run(*args):
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = wheel.main(list(args))
    return code, buf.getvalue()


class WheelTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.vault = Path(self.tmp.name) / "vault"
        (self.vault / "Agents").mkdir(parents=True)
        os.environ["WHEEL_VAULT"] = str(self.vault)
        os.environ["WHEEL_HOME_DIR"] = str(Path(self.tmp.name) / "dotwheel")
        os.environ.pop("WHEEL_LEDGER", None)

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("WHEEL_VAULT", None)
        os.environ.pop("WHEEL_HOME_DIR", None)

    def ledger(self):
        return json.loads((self.vault / "Agents" / "Wheel" / "ledger.json").read_text())

    def spin(self, *extra, phen="npm deps half installed", agent="claude"):
        return run("spin", phen, "--agent", agent, "--evidence", "it broke", *extra)

    def test_full_turn_cycle(self):
        _, out = self.spin()
        self.assertIn("turn 1/4", out)
        _, out = self.spin("--lesson", "when node_modules exists, run npm ls first")
        self.assertIn("turn 2/4", out)
        self.assertIn("when node_modules exists", (self.vault / "Agents" / "Lessons.md").read_text())
        _, out = self.spin("--guard", "run npm ls --depth=0 before trusting node_modules")
        self.assertIn("GUARD", out)
        _, out = self.spin("--proposal", "add npm ls to the setup script")
        self.assertIn("FULL TURN", out)
        self.assertEqual(self.ledger()["wheels"]["npm-deps-half-installed"]["status"], "proposed")
        run("adapt", "npm-deps-half-installed", "--change", "setup.sh runs npm ls")
        self.assertEqual(self.ledger()["wheels"]["npm-deps-half-installed"]["status"], "adapted")

    def test_similar_phenomenon_merges(self):
        self.spin()
        _, out = self.spin(phen="npm deps were half installed again", agent="opencode")
        self.assertIn("turn 2/4", out)
        self.assertEqual(len(self.ledger()["wheels"]), 1)

    def test_different_phenomenon_is_new_wheel(self):
        self.spin()
        self.spin(phen="cuda out of memory during render")
        self.assertEqual(len(self.ledger()["wheels"]), 2)

    def test_missing_lesson_asks_for_it(self):
        self.spin()
        _, out = self.spin()
        self.assertIn("needs --lesson", out)
        # lesson given late is still written once
        self.spin("--lesson", "when X do Y")
        text = (self.vault / "Agents" / "Lessons.md").read_text()
        self.assertEqual(text.count("when X do Y"), 1)

    def test_regression_drops_back(self):
        for extra in ([], ["--lesson", "L"], ["--guard", "G"], ["--proposal", "P"]):
            self.spin(*extra)
        run("adapt", "npm-deps-half-installed", "--change", "fix1")
        _, out = self.spin()
        self.assertIn("REGRESSED", out)
        wh = self.ledger()["wheels"]["npm-deps-half-installed"]
        self.assertEqual((wh["turn"], wh["status"], wh["failed_fixes"]), (3, "regressed", ["fix1"]))
        _, out = self.spin("--proposal", "P2")
        self.assertIn("FULL TURN", out)

    def test_guard_matches_task_words(self):
        self.spin()
        self.spin("--lesson", "when node_modules exists run npm ls")
        self.spin("--guard", "run npm ls before trusting node_modules")
        _, out = run("guard", "fix", "the", "npm", "build")
        self.assertIn("npm ls", out)
        _, out = run("guard", "blender", "render")
        self.assertIn("no guards match", out)

    def test_stats_and_render(self):
        self.spin()
        self.spin()
        _, out = run("stats", "--json")
        s = json.loads(out)
        self.assertEqual((s["hits"], s["repeat_hits"]), (2, 1))
        self.assertIn("| ●●○○ |", (self.vault / "Agents" / "Wheel.md").read_text())

    def test_import_lessons_seeds_guards_once(self):
        (self.vault / "Agents" / "Lessons.md").write_text(
            "# Lessons\n\n"
            "- 2026-12-13 [claude] When a copied repo already has node_modules, run `npm ls` first (why: half installs).\n"
            "- 2026-12-13 [antigravity] When rendering Cycles GPU on the 3050, use CUDA never OPTIX.\n"
            "not a lesson line\n")
        _, out = run("import-lessons")
        self.assertIn("imported 2", out)
        _, out = run("import-lessons")
        self.assertIn("imported 0", out)
        _, out = run("guard", "cycles", "render")
        self.assertIn("CUDA", out)

    def test_secrets_are_redacted(self):
        run("spin", "auth failed", "--agent", "claude",
            "--evidence", "used token=abc123secret and ghp_" + "a" * 30)
        text = json.dumps(self.ledger())
        self.assertNotIn("abc123secret", text)
        self.assertNotIn("ghp_aaaa", text)
        self.assertIn("[REDACTED]", text)

    def test_word_forms_merge(self):
        self.spin(phen="render crashes on optix")
        _, out = self.spin(phen="rendering crashed with optix")
        self.assertIn("turn 2/4", out)

    def test_guard_shortens_long_lessons(self):
        self.spin(phen="long one")
        self.spin("--lesson", "when long one happens " + "x" * 400, phen="long one")
        _, out = run("guard", "long")
        self.assertIn("...", out)
        _, out = run("guard", "long", "--full")
        self.assertIn("x" * 400, out)

    def test_remote_mode_forwards_over_ssh(self):
        os.environ.pop("WHEEL_VAULT")
        os.environ["WHEEL_REMOTE"] = "homelab"
        calls = []
        real = wheel.subprocess.run
        wheel.subprocess.run = lambda cmd, **k: calls.append(cmd) or type("R", (), {"returncode": 0})()
        try:
            code = wheel.main(["spin", "it's broken", "--agent", "claude", "--evidence", "x y"])
        finally:
            wheel.subprocess.run = real
            os.environ.pop("WHEEL_REMOTE")
        self.assertEqual(code, 0)
        self.assertEqual(calls[0][:4], ["ssh", "-o", "ConnectTimeout=10", "homelab"])
        self.assertIn("'it'\"'\"'s broken'", calls[0][4])

    def test_any_agent_name_works(self):
        _, out = run("spin", "x happened", "--agent", "Cursor", "--evidence", "e")
        self.assertIn("turn 1/4", out)
        self.assertEqual(self.ledger()["wheels"]["x-happened"]["hits"][0]["agent"], "cursor")
        with self.assertRaises(SystemExit):
            run("spin", "x", "--agent", "bad name!", "--evidence", "e")

    def test_version(self):
        with self.assertRaises(SystemExit):
            run("--version")

    def test_no_vault_uses_home_file(self):
        os.environ.pop("WHEEL_VAULT")
        os.environ["WHEEL_LEDGER"] = str(Path(self.tmp.name) / "l.json")
        try:
            self.spin()
            self.assertTrue((Path(self.tmp.name) / "l.json").exists())
        finally:
            os.environ.pop("WHEEL_LEDGER")


class SetupTest(unittest.TestCase):
    """setup copies the skill into each installed agent, only ever touching its own copies."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.old_home = os.environ.get("HOME")
        os.environ["HOME"] = str(self.home)
        os.environ["WHEEL_HOME_DIR"] = str(self.home / ".wheel")
        (self.home / ".claude").mkdir()
        self.real_ssh = agents.ssh_has_wheel
        agents.ssh_has_wheel = lambda host: False

    def tearDown(self):
        agents.ssh_has_wheel = self.real_ssh
        os.environ["HOME"] = self.old_home
        os.environ.pop("WHEEL_HOME_DIR", None)
        self.tmp.cleanup()

    def test_setup_copies_to_found_agents_only(self):
        code, _ = run("setup", "--quiet")
        self.assertEqual(code, 0)
        self.assertTrue((self.home / ".claude/skills/wheel/SKILL.md").exists())
        self.assertTrue((self.home / ".agents/skills/wheel/SKILL.md").exists())
        self.assertFalse((self.home / ".codex").exists())

    def test_setup_keeps_foreign_folder_and_adds_extra_dir(self):
        foreign = self.home / ".claude/skills/wheel"
        foreign.mkdir(parents=True)
        (foreign / "mine.txt").write_text("not ours")
        run("setup", "--quiet", "--skills-dir", str(self.home / "cursor-skills"))
        archived = list((self.home / "archive").glob("wheel-copy-*/mine.txt"))
        self.assertEqual(len(archived), 1)
        self.assertTrue((self.home / "cursor-skills/wheel/SKILL.md").exists())

    def test_safe_which_skips_current_folder(self):
        planted = self.home / "uv"
        planted.write_text("#!/bin/sh\necho planted\n")
        planted.chmod(0o755)
        old_cwd, old_path = os.getcwd(), os.environ["PATH"]
        try:
            os.chdir(self.home)
            os.environ["PATH"] = os.pathsep.join([".", str(self.home), "/usr/bin", "/bin"])
            self.assertIsNone(agents.safe_which("uv"))
        finally:
            os.chdir(old_cwd)
            os.environ["PATH"] = old_path

    def test_team_file_is_copied(self):
        (self.home / ".wheel").mkdir()
        (self.home / ".wheel/team.md").write_text("team notes")
        run("setup", "--quiet")
        self.assertEqual((self.home / ".claude/skills/wheel/team.md").read_text(), "team notes")

    def test_old_copies_refresh_and_uninstall_removes_only_ours(self):
        run("setup", "--quiet", "--remote", "myserver")
        self.assertEqual(agents.read_conf()["remote"], "myserver")
        marker = self.home / ".claude/skills/wheel/.agent-wheel"
        marker.write_text("0.0.1\n")
        agents.refresh()
        self.assertEqual(marker.read_text().strip(), wheel.__version__)
        (self.home / ".claude/skills/other").mkdir()
        run("setup", "--uninstall", "--quiet")
        self.assertFalse((self.home / ".claude/skills/wheel").exists())
        self.assertTrue((self.home / ".claude/skills/other").exists())


if __name__ == "__main__":
    unittest.main()
