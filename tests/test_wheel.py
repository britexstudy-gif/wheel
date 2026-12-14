import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "wheel"))
import wheel  # noqa: E402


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
        os.environ.pop("WHEEL_LEDGER", None)

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("WHEEL_VAULT", None)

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

    def test_no_vault_uses_home_file(self):
        os.environ.pop("WHEEL_VAULT")
        os.environ["WHEEL_LEDGER"] = str(Path(self.tmp.name) / "l.json")
        try:
            self.spin()
            self.assertTrue((Path(self.tmp.name) / "l.json").exists())
        finally:
            os.environ.pop("WHEEL_LEDGER")


if __name__ == "__main__":
    unittest.main()
