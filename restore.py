"""Install the portable profile in the current user’s Codex home."""

import os
from pathlib import Path

AGENTS = (
    "codereview-antipatterns", "codereview-overengineering", "debug-root-cause",
    "design-evals", "summarize-content-persona", "summarize-content-skill",
    "test-ui", "verify-e2e-complete", "verify-spec-match",
)
SKILLS = (
    "coding-diagnose-bugs/SKILL.md", "coding-diagnose-bugs/LICENSE",
    "coding-diagnose-bugs/scripts/hitl-loop.template.sh",
    "coding-native-code/SKILL.md", "coding-scope-discipline/SKILL.md",
    "coding-tdd/SKILL.md", "coding-tdd/LICENSE", "coding-tdd/mocking.md",
    "coding-tdd/tests.md", "output-prove-it/SKILL.md",
)


def managed_files(source):
    return [
        source / "config.toml", source / "AGENTS.md.in", source / "hooks.json",
        source / "hooks/guard.py", source / "rules/safety.rules",
        *(source / "agents" / f"{name}.toml" for name in AGENTS),
        *(source / "skills" / path for path in SKILLS),
    ]


def main():
    os.umask(0o077)
    source = Path(__file__).resolve().parent / "portable"
    target = Path.home() / ".codex"
    files = managed_files(source)
    folders = {target}
    for src in files:
        folders.update((target / src.relative_to(source)).parents)
    for folder in sorted(f for f in folders if f == target or target in f.parents):
        if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
            raise SystemExit(f"Unsafe destination {folder}. No files written.")
    pending = {}
    for src in files:
        dest = target / str(src.relative_to(source)).removesuffix(".in")
        if not src.is_file() or src.resolve() != src:
            raise SystemExit(f"Missing or linked source {src}. No files written.")
        data = src.read_bytes()
        if dest.is_symlink() or (dest.exists() and not dest.is_file()):
            raise SystemExit(f"Unsafe destination {dest}. No files written.")
        if dest.exists():
            if dest.read_bytes() != data:
                raise SystemExit(f"Local changes in {dest}. No files written.")
        else:
            pending[dest] = data
    for dest, data in pending.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as output:
            output.write(data)
    print(f"Installed {len(pending)} files in {target}")


if __name__ == "__main__":
    main()
