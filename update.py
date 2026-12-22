"""Preview or apply updates to an existing Codex home."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
from restore import managed_files

RETIRED = ("agents/automate-youtube-content.toml", "agents/codereview-agentsmd.toml",
           "hooks/read_once.py")
CONSENT = re.compile(rb'"yes [^",\r\n]+, i am sure i want to share my personal data with \[service\]"')


def git(repo, *args):
    return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=repo)


def shipped(repo, name, data):
    path = "portable/" + name
    revisions = git(repo, "log", "--first-parent", "--no-renames", "--diff-filter=AM",
                    "--format=%H", "--", path).decode().splitlines()
    return any(git(repo, "show", f"{rev}:{path}") == data for rev in revisions)


def safe_path(path, directory=False):
    for parent in reversed(path.parents):
        if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
            return False
    if path.is_symlink():
        return False
    if not path.exists():
        return True
    if directory:
        return path.is_dir()
    return path.is_file() and path.stat().st_nlink == 1


def plan(repo, target):
    source = repo / "portable"
    names = [str(p.relative_to(source)) for p in managed_files(source)]
    changes = {}
    conflicts = []
    if not safe_path(target / "backups", directory=True):
        conflicts.append("Unsafe backups directory")
    for name in [*names, *RETIRED]:
        rel = name.removesuffix(".in")
        dest = target / rel
        src = source / name
        if not safe_path(dest) or (name in names and (not safe_path(src) or not src.is_file())):
            conflicts.append(f"Unsafe path: {rel}")
            continue
        new = None
        if name in names:
            new = git(repo, "show", f"HEAD:portable/{name}")
            if src.read_bytes() != new:
                conflicts.append(f"Source differs from HEAD: portable/{name}")
                continue
        if rel == "config.toml" and dest.exists():
            print("PRESERVE ", rel)
            continue
        old = dest.read_bytes() if dest.exists() else None
        if old == new:
            continue
        baseline = old
        if rel == "AGENTS.md" and old:
            phrases = CONSENT.findall(old)
            generic = CONSENT.findall(new)
            if len(phrases) == len(generic) == 1:
                baseline = old.replace(phrases[0], generic[0])
                new = new.replace(generic[0], phrases[0])
                if old == new:
                    print("PRESERVE ", rel)
                    continue
        if old is not None and not shipped(repo, name, baseline):
            print("CONFLICT ", rel)
            if new is None:
                print("  Retired. Review locally and move outside the managed path to keep it.")
            else:
                print("  " + shlex.join(["git", "diff", "--no-index", "--",
                                         str(dest), str(source / name)]))
            conflicts.append(rel)
            continue
        action = "RETIRE" if new is None else "INSTALL" if old is None else "UPDATE"
        note = " (preserving consent phrase)" if baseline != old else ""
        print(f"{action:9} {rel}{note}")
        changes[rel] = (old, new)
    return changes, conflicts


def replace(path, data):
    if data is None:
        path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    out = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temp = Path(out.name)
    try:
        with out:
            out.write(data)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def checked_replace(path, expected, data):
    if not safe_path(path) or (path.read_bytes() if path.exists() else None) != expected:
        raise OSError(f"Path changed during update: {path}")
    replace(path, data)


def apply(target, changes):
    backups = target / "backups"
    if not safe_path(backups, directory=True):
        raise SystemExit("Unsafe backups directory.")
    backups.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-")
    backup = Path(tempfile.mkdtemp(prefix=stamp, dir=backups))
    print(f"Backup: {backup}", flush=True)
    manifest = {"created": [], "saved": []}
    for rel, (old, new) in changes.items():
        if old is None:
            manifest["created"].append(rel)
        else:
            saved = backup / "originals" / rel
            saved.parent.mkdir(parents=True, exist_ok=True)
            saved.write_bytes(old)
            manifest["saved"].append(rel)
    (backup / "manifest.json").write_text(json.dumps(manifest, indent=2))
    completed = []
    try:
        for rel, (old, new) in changes.items():
            checked_replace(target / rel, old, new)
            completed.append(rel)
    except (OSError, KeyboardInterrupt) as error:
        failed = []
        for rel in reversed(completed):
            old, new = changes[rel]
            try:
                checked_replace(target / rel, new, old)
            except OSError:
                failed.append(rel)
        if failed:
            raise SystemExit(f"{error}. Recover {', '.join(failed)} from {backup}.")
        raise SystemExit(f"{error}. Rolled back file changes.")


def main(repo=Path(__file__).resolve().parent):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        raise SystemExit("Python 3.11 or newer required.")
    if git(repo, "rev-parse", "--is-shallow-repository").strip() != b"false":
        raise SystemExit("Cannot update from a shallow repository. Fetch full history first.")
    dirty = git(repo, "status", "--porcelain", "--untracked-files=no")
    target = Path.home() / ".codex"
    if not target.is_dir():
        raise SystemExit("No existing Codex home. Run restore.py for a first install.")
    changes, conflicts = plan(repo, target)
    if dirty:
        conflicts.append("Uncommitted tracked changes in the repository.")
    if conflicts:
        raise SystemExit("\n".join(conflicts + [f"{len(changes)} planned, {len(conflicts)} conflict(s). No files changed."]))
    if args.apply and changes:
        os.umask(0o077)
        apply(target, changes)
    print(f"{len(changes)} change(s).", "Applied." if args.apply else "Preview only.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error))
