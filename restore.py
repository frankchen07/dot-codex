"""Install the portable profile in the current user’s Codex home."""

import os
from pathlib import Path

AGENTS = (
    "automate-youtube-content", "codereview-agentsmd", "codereview-antipatterns",
    "codereview-overengineering", "debug-root-cause", "design-evals",
    "summarize-content-persona", "summarize-content-skill", "test-ui",
    "verify-e2e-complete", "verify-spec-match",
)


def main():
    os.umask(0o077)
    source = Path(__file__).resolve().parent / "portable"
    target = Path.home() / ".codex"
    for folder in (target, target / "agents", target / "hooks", target / "rules"):
        if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
            raise SystemExit(f"Unsafe destination {folder}. No files written.")
    files = [
        source / "config.toml", source / "AGENTS.md.in", source / "hooks.json",
        source / "hooks/guard.py", source / "hooks/read_once.py",
        source / "rules/safety.rules",
        *(source / "agents" / f"{name}.toml" for name in AGENTS),
    ]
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
