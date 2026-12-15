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
        return json.loads((self.vault / "Agents" / "Wheel" / "ledger.json").read_text(encoding="utf-8"))

    def spin(self, *extra, phen="npm deps half installed", agent="claude"):
        return run("spin", phen, "--agent", agent, "--evidence", "it broke", *extra)

    def test_full_turn_cycle(self):
        _, out = self.spin()
        self.assertIn("turn 1/4", out)
        _, out = self.spin("--lesson", "when node_modules exists, run npm ls first")
        self.assertIn("turn 2/4", out)
        self.assertIn("when node_modules exists", (self.vault / "Agents" / "Lessons.md").read_text(encoding="utf-8"))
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
        text = (self.vault / "Agents" / "Lessons.md").read_text(encoding="utf-8")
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
        self.assertIn("| ●●○○ |", (self.vault / "Agents" / "Wheel.md").read_text(encoding="utf-8"))

    def test_import_lessons_seeds_guards_once(self):
        (self.vault / "Agents" / "Lessons.md").write_text(
            "# Lessons\n\n"
            "- 2026-12-13 [claude] When a copied repo already has node_modules, run `npm ls` first (why: half installs).\n"
            "- 2026-12-13 [antigravity] When rendering Cycles GPU on the 3050, use CUDA never OPTIX.\n"
            "not a lesson line\n", encoding="utf-8")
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
        self.assertEqual(calls[0][:3], ["ssh", "-o", "ConnectTimeout=10"])
        self.assertEqual(calls[0][-2], "homelab")
        self.assertIn("'it'\"'\"'s broken'", calls[0][-1])

    def test_remote_read_cache_and_offline_fallback(self):
        # Seed a ledger JSON payload that the mock remote `wheel dump` returns
        self.spin(phen="npm deps half installed")
        self.spin("--guard", "run npm ls first", phen="npm deps half installed")
        remote_json = (self.vault / "Agents" / "Wheel" / "ledger.json").read_text(encoding="utf-8")

        os.environ.pop("WHEEL_VAULT")
        os.environ["WHEEL_REMOTE"] = "homelab"
        calls = []
        offline = [False]
        real = wheel.subprocess.run

        def fake_run(cmd, **k):
            calls.append(cmd)
            if offline[0]:
                return type("R", (), {"returncode": 255, "stdout": "", "stderr": "offline"})()
            if "wheel dump" in cmd[-1]:
                return type("R", (), {"returncode": 0, "stdout": remote_json, "stderr": ""})()
            return type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()

        wheel.subprocess.run = fake_run
        try:
            # First guard fetches over SSH and caches
            _, out1 = run("guard", "npm")
            self.assertIn("run npm ls first", out1)
            self.assertEqual(len(calls), 1)
            # Second guard serves from cache with 0 extra SSH calls
            _, out2 = run("guard", "npm")
            self.assertIn("run npm ls first", out2)
            self.assertEqual(len(calls), 1)
            # Forced refresh while offline falls back cleanly to cache
            offline[0] = True
            _, out3 = run("guard", "npm", "--refresh")
            self.assertIn("run npm ls first", out3)
            self.assertIn("offline cache", out3)
            # Write command invalidates cache
            offline[0] = False
            wheel.main(["spin", "new issue", "--agent", "claude", "--evidence", "e"])
            self.assertFalse(wheel.cache_path().exists())
        finally:
            wheel.subprocess.run = real
            os.environ.pop("WHEEL_REMOTE")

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
            _, out = self.spin("--lesson", "when X, do Y")
            self.assertTrue((Path(self.tmp.name) / "l.json").exists())
            self.assertNotIn("obsidian_write", out)
        finally:
            os.environ.pop("WHEEL_LEDGER")

    def test_refine_updates_without_extra_hit(self):
        self.spin()
        _, out = self.spin()
        self.assertIn("wheel refine", out)
        code, _ = run("refine", "npm-deps-half-installed", "--lesson", "run npm ls first", "--tags", "node,packages")
        self.assertEqual(code, 0)
        wh = self.ledger()["wheels"]["npm-deps-half-installed"]
        self.assertEqual(wh["turn"], 2)
        self.assertEqual(len(wh["hits"]), 2)
        self.assertIn("node", wh["tags"])
        # retire hides from guard, reopen brings it back
        run("refine", "npm-deps-half-installed", "--retire")
        _, out = run("guard", "npm")
        self.assertIn("no guards match", out)
        run("refine", "npm-deps-half-installed", "--reopen")
        _, out = run("guard", "npm")
        self.assertIn("run npm ls first", out)

    def test_user_correction_fast_tracks_immediately(self):
        _, out = run("spin", "wrong branch push", "--agent", "claude", "--evidence", "user stopped push to main",
                     "-u", "--guard", "check git branch before pushing")
        self.assertIn("turn 3/4", out)
        _, out = run("guard", "git", "branch", "push")
        self.assertIn("check git branch before pushing", out)

    def test_guard_hides_adapted_filters_noise_and_respects_budget(self):
        for extra in ([], ["--lesson", "run npm ls"], ["--guard", "check npm ls"], ["--proposal", "hook"]):
            self.spin(*extra)
        run("adapt", "npm-deps-half-installed", "--change", "pre-commit runs npm ls")
        # hidden by default once adapted
        _, out = run("guard", "npm")
        self.assertIn("no guards match", out)
        # shown when --all is passed
        _, out = run("guard", "npm", "--all")
        self.assertIn("FIXED:", out)
        # noise words alone should not match unrelated wheels
        self.spin(phen="cuda memory overflow", agent="claude")
        self.spin("--guard", "lower batch size on cuda", phen="cuda memory overflow")
        _, out = run("guard", "fix", "update", "check")
        self.assertIn("no guards match", out)
        # budget caps output size
        for i in range(5):
            run("spin", f"cuda issue {i}", "--agent", "claude", "--evidence", "e",
                "-u", "--guard", f"cuda guard number {i} " + ("detail " * 15), "--new")
        _, out = run("guard", "cuda", "--budget", "220")
        self.assertIn("more;", out)
        self.assertLess(len(out), 400)

    def test_guard_run_executes_checks(self):
        run("spin", "python env broken", "--agent", "claude", "--evidence", "bad venv",
            "-u", "--guard", "verify python runs",
            "--check", f'"{sys.executable}" -c "print(123)"')
        code, out = run("guard", "python", "--run")
        self.assertEqual(code, 0)
        self.assertIn("[PASS]", out)

        run("refine", "python-env-broken", "--check", f'"{sys.executable}" -c "import sys; sys.exit(2)"')
        code, out = run("guard", "python", "--run")
        self.assertEqual(code, 1)
        self.assertIn("[FAIL]", out)

    def test_adapt_verify_and_promote(self):
        for extra in ([], ["--lesson", "always check npm ls"], ["--guard", "run npm ls first"], ["--proposal", "add check"]):
            self.spin(*extra)
        # failing verify refuses to adapt
        code, _ = run("adapt", "npm-deps-half-installed", "--change", "added check",
                      "--verify", f'"{sys.executable}" -c "import sys; sys.exit(1)"')
        self.assertEqual(code, 1)
        self.assertEqual(self.ledger()["wheels"]["npm-deps-half-installed"]["status"], "proposed")

        # passing verify + promote writes managed block and preserves user text
        rules = Path(self.tmp.name) / "AGENTS.md"
        rules.write_text("# My Repo Rules\n\nKeep tests fast.\n", encoding="utf-8")
        code, out = run("adapt", "npm-deps-half-installed", "--change", "added check",
                        "--verify", f'"{sys.executable}" -c "pass"',
                        "--promote", str(rules))
        self.assertEqual(code, 0)
        self.assertIn("verified", out)
        self.assertIn("promoted", out)
        content = rules.read_text(encoding="utf-8")
        self.assertIn("# My Repo Rules", content)
        self.assertIn("<!-- wheel:start -->", content)
        self.assertIn("- [npm-deps-half-installed] run npm ls first", content)
        # idempotent update on second promote
        run("adapt", "npm-deps-half-installed", "--change", "refined check",
            "--promote", str(rules), "--rule", "always run npm ls --depth=0")
        content2 = rules.read_text(encoding="utf-8")
        self.assertEqual(content2.count("[npm-deps-half-installed]"), 1)
        self.assertIn("always run npm ls --depth=0", content2)

    def test_merge_consolidates_wheels(self):
        self.spin(phen="redis cache stampede")
        _, out = self.spin(phen="redis cache eviction bug", agent="codex")
        self.assertIn("similar:", out)
        code, out = run("merge", "redis-cache-eviction-bug", "redis-cache-stampede")
        self.assertEqual(code, 0)
        self.assertIn("2 hits", out)
        wheels = self.ledger()["wheels"]
        self.assertEqual(len(wheels), 1)
        self.assertEqual(wheels["redis-cache-stampede"]["turn"], 2)

    def test_status_pending_and_adapt_rate(self):
        for extra in ([], ["--lesson", "L"], ["--guard", "G"], ["--proposal", "P"]):
            self.spin(*extra)
        _, out = run("status", "--pending")
        self.assertIn("npm-deps-half-installed", out)
        _, out = run("stats", "--json")
        s = json.loads(out)
        self.assertEqual(s["pending"], 1)
        self.assertEqual(s["adapt_rate"], 0.0)
        run("adapt", "npm-deps-half-installed", "--change", "real fix")
        _, out = run("stats", "--json")
        s = json.loads(out)
        self.assertEqual(s["pending"], 0)
        self.assertEqual(s["adapt_rate"], 1.0)

    def test_synonym_matching_and_guard(self):
        self.spin(phen="cuda oom during render")
        _, out = self.spin(phen="gpu vram memory during render", agent="codex")
        self.assertIn("turn 2/4", out)
        self.assertEqual(len(self.ledger()["wheels"]), 1)
        run("refine", "cuda-oom-during-render", "--guard", "reduce batch size to avoid VRAM crash")
        # Querying with synonym 'heap' or 'nvidia' matches
        _, out = run("guard", "nvidia", "heap")
        self.assertIn("reduce batch size", out)
        # Unrelated git problems should NOT falsely merge
        self.spin(phen="git push rejected")
        self.spin(phen="git branch deleted")
        self.assertEqual(len(self.ledger()["wheels"]), 3)

    def test_error_signature_extraction_and_matching(self):
        run("spin", "windows file save broke", "--agent", "claude",
            "--evidence", "UnicodeEncodeError: charmap codec failed",
            "-u", "--guard", "pass encoding=utf-8 to write_text")
        wh = self.ledger()["wheels"]["windows-file-save-broke"]
        self.assertIn("unicodeencodeerror", wh["tags"])
        _, out = run("guard", "UnicodeEncodeError")
        self.assertIn("encoding=utf-8", out)

    def test_auto_scope_and_cross_repo_promotion(self):
        repo_a = Path(self.tmp.name) / "alpha-app"
        repo_b = Path(self.tmp.name) / "beta-app"
        (repo_a / ".git").mkdir(parents=True)
        (repo_b / ".git").mkdir(parents=True)
        old_cwd = os.getcwd()
        try:
            os.chdir(repo_a)
            self.spin(phen="alpha db lock")
            self.assertEqual(self.ledger()["wheels"]["alpha-db-lock"]["scope"], "alpha-app")
            # Spinning same issue in repo B promotes it to global (None)
            os.chdir(repo_b)
            self.spin(phen="alpha db lock")
            self.assertIsNone(self.ledger()["wheels"]["alpha-db-lock"]["scope"])
            # Explicit --global creates unscoped wheel
            run("spin", "cross project rule", "--agent", "claude", "--evidence", "e", "--global")
            self.assertIsNone(self.ledger()["wheels"]["cross-project-rule"]["scope"])
        finally:
            os.chdir(old_cwd)

    def test_rolling_30d_stats_and_stale_status(self):
        self.spin(phen="old noisy wheel")
        self.spin("--guard", "old guard", phen="old noisy wheel")
        # Backdate its hits to 90 days ago
        p = self.vault / "Agents" / "Wheel" / "ledger.json"
        data = json.loads(p.read_text(encoding="utf-8"))
        wh = data["wheels"]["old-noisy-wheel"]
        wh["created"] = "2025-01-01"
        wh["last_hit"] = "2025-01-01"
        for h in wh["hits"]:
            h["date"] = "2025-01-01"
        p.write_text(json.dumps(data), encoding="utf-8")

        # Add a fresh single-hit wheel today
        self.spin(phen="fresh one off")
        _, out = run("stats", "--json")
        s = json.loads(out)
        self.assertEqual(s["stale"], 1)
        self.assertEqual(s["hits_30d"], 1)
        self.assertEqual(s["repeat_rate_30d"], 0.0)
        _, out = run("status", "--stale")
        self.assertIn("old-noisy-wheel", out)

    def test_hooks_prompt_post_tool_and_pre_commit(self):
        run("spin", "npm deps half installed", "--agent", "claude", "--evidence", "ENOENT module",
            "-u", "--guard", "run npm ls first", "--global",
            "--check", f'"{sys.executable}" -c "pass"')

        real_stdin = sys.stdin
        try:
            # Trivial prompt -> silent
            sys.stdin = io.StringIO(json.dumps({"prompt": "ok thanks"}))
            _, out = run("hook", "prompt")
            self.assertEqual(out.strip(), "")

            # Matching prompt -> injects guard
            sys.stdin = io.StringIO(json.dumps({"prompt": "please debug the npm install build"}))
            _, out = run("hook", "prompt")
            self.assertIn("run npm ls first", out)

            # Correction cue -> emits spin reminder
            sys.stdin = io.StringIO(json.dumps({"prompt": "you did that again, never do that"}))
            _, out = run("hook", "prompt")
            self.assertIn("correction cue", out)

            # Post-tool error matching signature -> prints guard
            sys.stdin = io.StringIO(json.dumps({"tool_response": {"is_error": True, "stderr": "Error: ENOENT missing npm package"}}))
            _, out = run("hook", "post-tool")
            self.assertIn("run npm ls first", out)

            # Post-tool success -> silent
            sys.stdin = io.StringIO(json.dumps({"tool_response": {"exit_code": 0, "stdout": "all good"}}))
            _, out = run("hook", "post-tool")
            self.assertEqual(out.strip(), "")
        finally:
            sys.stdin = real_stdin

        # Pre-commit hook passes when check passes, fails when check fails
        code, _ = run("hook", "pre-commit")
        self.assertEqual(code, 0)
        run("refine", "npm-deps-half-installed", "--check", f'"{sys.executable}" -c "import sys; sys.exit(1)"')
        code, _ = run("hook", "pre-commit")
        self.assertEqual(code, 1)


class SetupTest(unittest.TestCase):
    """setup copies the skill into each installed agent, only ever touching its own copies."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.old_home = os.environ.get("HOME")
        self.old_profile = os.environ.get("USERPROFILE")
        os.environ["HOME"] = str(self.home)
        os.environ["USERPROFILE"] = str(self.home)
        os.environ["WHEEL_HOME_DIR"] = str(self.home / ".wheel")
        (self.home / ".claude").mkdir()
        self.real_ssh = agents.ssh_has_wheel
        agents.ssh_has_wheel = lambda host: False

    def tearDown(self):
        agents.ssh_has_wheel = self.real_ssh
        for key, old in (("HOME", self.old_home), ("USERPROFILE", self.old_profile)):
            if old is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = old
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
        (self.home / ".wheel/team.md").write_text("team notes", encoding="utf-8")
        run("setup", "--quiet")
        self.assertEqual((self.home / ".claude/skills/wheel/team.md").read_text(encoding="utf-8"), "team notes")

    def test_old_copies_refresh_and_uninstall_removes_only_ours(self):
        run("setup", "--quiet", "--remote", "myserver")
        self.assertEqual(agents.read_conf()["remote"], "myserver")
        marker = self.home / ".claude/skills/wheel/.agent-wheel"
        marker.write_text("0.0.1\n", encoding="utf-8")
        agents.refresh()
        self.assertEqual(marker.read_text(encoding="utf-8").strip(), wheel.__version__)
        (self.home / ".claude/skills/other").mkdir()
        run("setup", "--uninstall", "--quiet")
        self.assertFalse((self.home / ".claude/skills/wheel").exists())
        self.assertTrue((self.home / ".claude/skills/other").exists())

    def test_setup_hooks_and_git_hook_reversible(self):
        # Existing user settings and hooks must be preserved
        settings = self.home / ".claude" / "settings.json"
        settings.write_text(json.dumps({
            "theme": "dark",
            "hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": "echo user"}]}]},
        }), encoding="utf-8")

        repo = self.home / "myrepo"
        (repo / ".git" / "hooks").mkdir(parents=True)
        pre = repo / ".git" / "hooks" / "pre-commit"
        pre.write_text("#!/bin/sh\necho user-check\n", encoding="utf-8")

        old_cwd = os.getcwd()
        try:
            os.chdir(repo)
            run("setup", "--quiet", "--hooks", "--git-hook")
            data = json.loads(settings.read_text(encoding="utf-8"))
            self.assertEqual(data["theme"], "dark")
            self.assertTrue(agents.has_claude_hooks(self.home))
            self.assertIn("wheel hook pre-commit", pre.read_text(encoding="utf-8"))
            self.assertIn("echo user-check", pre.read_text(encoding="utf-8"))

            # Unhook removes only wheel's hooks and preserves user hooks
            run("setup", "--quiet", "--unhook")
            self.assertFalse(agents.has_claude_hooks(self.home))
            data2 = json.loads(settings.read_text(encoding="utf-8"))
            self.assertEqual(data2["theme"], "dark")
            self.assertEqual(data2["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"], "echo user")
            pre_after = pre.read_text(encoding="utf-8")
            self.assertNotIn("wheel hook pre-commit", pre_after)
            self.assertIn("echo user-check", pre_after)
        finally:
            os.chdir(old_cwd)


if __name__ == "__main__":
    unittest.main()
