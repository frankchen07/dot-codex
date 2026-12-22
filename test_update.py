import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parent


class UpdateTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.target = self.home / ".codex"
        self.repo = self.home / "repo"
        subprocess.run(["git", "clone", "-q", "--local", "--no-hardlinks", ROOT, self.repo], check=True)

    def install(self, rev):
        archive = subprocess.check_output(["git", "archive", "--format=zip", rev, "portable"], cwd=self.repo)
        with zipfile.ZipFile(io.BytesIO(archive)) as files:
            files.extractall(self.home)
        (self.home / "portable").rename(self.target)
        (self.target / "AGENTS.md.in").rename(self.target / "AGENTS.md")

    def run_update(self, *args, setup=""):
        return subprocess.run(
            [sys.executable, "-B", "-c", "import update, pathlib\n" + setup +
             "\nupdate.main(pathlib.Path('repo').resolve())", *args],
            env={**os.environ, "HOME": str(self.home), "PYTHONPATH": str(ROOT)},
            cwd=self.home, text=True, capture_output=True,
        )

    def snapshot(self):
        return {p.relative_to(self.target): p.read_bytes()
                for p in self.target.rglob("*") if p.is_file()}

    def test_preview_skipped_release(self):
        self.install("8d2484f")
        before = self.snapshot()
        run = self.run_update()
        self.assertIn("RETIRE", run.stdout, run.stderr)
        self.assertEqual(run.returncode, 0)
        self.assertIn("INSTALL", run.stdout)
        self.assertIn("UPDATE", run.stdout)
        self.assertEqual(before, self.snapshot())
        self.assertFalse((self.target / "backups").exists())

    def test_skipped_upgrade(self):
        self.check_upgrade("8d2484f")

    def test_previous_upgrade(self):
        self.check_upgrade("63381a0")

    def check_upgrade(self, revision):
        self.install(revision)
        agents = self.target / "AGENTS.md"
        agents.write_bytes(agents.read_bytes().replace(b"yes assistant,", b"yes local name,"))
        (self.target / "config.toml").write_text("machine settings")
        (self.target / "private").write_text("private")
        before = self.snapshot()
        run = self.run_update("--apply")
        self.assertEqual(run.returncode, 0, run.stderr)
        expected = {}
        for p in (self.repo / "portable").rglob("*"):
            if p.is_file():
                name = str(p.relative_to(self.repo / "portable")).removesuffix(".in")
                expected[Path(name)] = p.read_bytes().replace(b"yes assistant,", b"yes local name,")
        for name in ("config.toml", "private"):
            expected[Path(name)] = before[Path(name)]
        after = self.snapshot()
        self.assertEqual({p: v for p, v in after.items() if p.parts[0] != "backups"}, expected)
        backup, = (self.target / "backups").iterdir()
        self.assertEqual(backup.stat().st_mode & 0o777, 0o700)
        manifest = json.loads((backup / "manifest.json").read_text())
        self.assertEqual(set(manifest["created"]), {str(p) for p in expected.keys() - before.keys()})
        saved = {p.relative_to(backup / "originals"): p.read_bytes()
                 for p in (backup / "originals").rglob("*") if p.is_file()}
        self.assertEqual(saved, {p: v for p, v in before.items() if expected.get(p) != v})
        repeat = self.run_update("--apply")
        self.assertEqual(repeat.returncode, 0, repeat.stderr)
        self.assertEqual(after, self.snapshot())

    def test_report_all_conflicts(self):
        self.install("8d2484f")
        names = ("AGENTS.md", "hooks/read_once.py", "agents/debug-root-cause.toml")
        for name in names:
            (self.target / name).write_text("local private edit")
        before = self.snapshot()
        run = self.run_update("--apply")
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual(before, self.snapshot())
        self.assertNotIn("local private edit", run.stdout + run.stderr)
        for name in names:
            self.assertIn(name, run.stdout)
        self.assertIn("git diff --no-index", run.stdout)

    def test_redirects_and_nonfiles(self):
        self.install("8d2484f")
        outside = self.home / "outside"
        outside.mkdir()
        (self.target / "skills").symlink_to(outside)
        (self.target / "backups").symlink_to(outside)
        (self.target / "agents/design-evals.toml").rename(self.home / "agent")
        (self.target / "agents/design-evals.toml").mkdir()
        run = self.run_update("--apply")
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("Unsafe", run.stderr)
        self.assertFalse(list(outside.iterdir()))
        self.assertIn("backups", run.stderr)
        self.assertIn("skills", run.stderr)
        self.assertIn("design-evals.toml", run.stderr)

    def test_dirty_repo(self):
        self.install("63381a0")
        (self.repo / "README.md").write_text("local changes")
        before = self.snapshot()
        run = self.run_update("--apply")
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("tracked", run.stderr)
        self.assertEqual(before, self.snapshot())

    def test_uncommitted_source_hidden_from_status(self):
        self.install("63381a0")
        path = "portable/agents/test-ui.toml"
        subprocess.run(["git", "update-index", "--assume-unchanged", path], cwd=self.repo, check=True)
        (self.repo / path).write_text("unreviewed")
        before = self.snapshot()
        run = self.run_update("--apply")
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual(before, self.snapshot())

    def test_linked_files(self):
        self.install("63381a0")
        agent = self.target / "agents/test-ui.toml"
        (self.home / "other").hardlink_to(agent)
        (self.target / "hooks/read_once.py").symlink_to(self.home / "missing")
        run = self.run_update("--apply")
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("test-ui.toml", run.stderr)
        self.assertIn("read_once.py", run.stderr)
        self.assertFalse((self.target / "backups").exists())

    def test_shallow(self):
        self.install("63381a0")
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.repo)
        (self.repo / ".git/shallow").write_bytes(head)
        run = self.run_update("--apply")
        self.assertIn("shallow", run.stderr)
        self.assertNotEqual(run.returncode, 0)
        self.assertFalse((self.target / "backups").exists())

    def test_failure_during_retirement(self):
        self.install("8d2484f")
        before = self.snapshot()
        run = self.run_update("--apply", setup="""
original = update.replace
def fail(path, data):
    if path.name == "read_once.py" and data is None:
        assert b"read_once.py" not in (path.parents[1] / "hooks.json").read_bytes()
        raise OSError("injected failure")
    original(path, data)
update.replace = fail
""")
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("injected failure", run.stderr)
        self.assertEqual(before, {k: v for k, v in self.snapshot().items() if k.parts[0] != "backups"})
        self.assertIn("Rolled back", run.stderr)

    def test_concurrent_edit(self):
        self.install("63381a0")
        run = self.run_update("--apply", setup="""
original = update.apply
def edit(target, changes):
    (target / "agents/test-ui.toml").write_text("newer edit")
    original(target, changes)
update.apply = edit
""")
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual((self.target / "agents/test-ui.toml").read_text(), "newer edit")


if __name__ == "__main__":
    unittest.main()
