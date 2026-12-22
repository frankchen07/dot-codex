import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest


class RestoreTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.target = self.home / ".codex"
        self.script = Path(__file__).with_name("restore.py").absolute()

    def restore(self):
        return subprocess.run(
            [sys.executable, self.script],
            cwd=self.home, env={**os.environ, "HOME": str(self.home)},
            text=True, capture_output=True,
        )

    def test_fresh_home(self):
        run = self.restore()
        self.assertEqual(run.returncode, 0, run.stderr)
        config = tomllib.loads((self.target / "config.toml").read_text())
        self.assertEqual(config["model_reasoning_effort"], "high")
        self.assertEqual(config["approval_policy"], "on-request")
        self.assertEqual(config["permissions"]["development"]["filesystem"]["~/.ssh"], "deny")
        self.assertFalse({"projects", "mcp_servers", "apps", "hooks"} & config.keys())
        self.assertTrue((self.target / "AGENTS.md").is_file())
        self.assertTrue((self.target / "rules/safety.rules").is_file())
        self.assertEqual(len(list((self.target / "agents").glob("*.toml"))), 9)
        hooks = json.loads((self.target / "hooks.json").read_text())["hooks"]
        for group in hooks.values():
            for entry in group:
                for hook in entry["hooks"]:
                    script = hook["command"].split()[-1].removeprefix("~/")
                    self.assertTrue((self.home / script).is_file())
        self.assertFalse((self.target / "auth.json").exists())

    def test_skills_installed(self):
        self.restore().check_returncode()
        skills = sorted(p.parent.name for p in (self.target / "skills").glob("*/SKILL.md"))
        self.assertEqual(skills, ["coding-diagnose-bugs", "coding-native-code",
                                  "coding-scope-discipline", "coding-tdd", "output-prove-it"])
        for skill in (self.target / "skills").glob("*/SKILL.md"):
            self.assertTrue(skill.read_text().startswith("---\nname: "), skill)
        self.assertTrue((self.target / "skills/coding-tdd/tests.md").is_file())

    def test_linked_skill_folder_cannot_redirect_install(self):
        outside = self.home / "elsewhere"
        outside.mkdir()
        (self.target / "skills").mkdir(parents=True)
        (self.target / "skills/coding-tdd").symlink_to(outside, target_is_directory=True)
        self.assertNotEqual(self.restore().returncode, 0)
        self.assertFalse(list(outside.iterdir()))

    def test_conflict_stops_before_any_writes(self):
        self.target.mkdir()
        existing = self.target / "hooks.json"
        existing.write_text("local changes")
        run = self.restore()
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual(existing.read_text(), "local changes")
        self.assertEqual(list(self.target.iterdir()), [existing])

    def test_linked_directory_cannot_redirect_install(self):
        outside = self.home / "elsewhere"
        outside.mkdir()
        self.target.mkdir()
        (self.target / "agents").symlink_to(outside, target_is_directory=True)
        self.assertNotEqual(self.restore().returncode, 0)
        self.assertFalse(list(outside.iterdir()))
        self.assertFalse((self.target / "config.toml").exists())

    def test_only_reviewed_agents_are_installed(self):
        source = self.home / "portable"
        shutil.copytree(self.script.parent / "portable", source, symlinks=True)
        self.script = Path(shutil.copy(self.script, self.home))
        (source / "agents/extra.toml").write_text('name = "extra"')
        self.restore().check_returncode()
        self.assertFalse((self.target / "agents/extra.toml").exists())


if __name__ == "__main__":
    unittest.main()
