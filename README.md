# Portable Codex settings

Restore a reviewed Codex profile on macOS or Linux. The snapshot includes the model and reasoning effort, approval policy, filesystem and network permissions, desktop and terminal preferences, plugin toggles, working instructions, 11 agents, two Python hooks and command rules.

## First install

Clone into a separate folder. Use Python 3.11 or newer and a Codex version that supports permission profiles. Close Codex before installing.

```sh
git clone <repository-url> codex-config
cd codex-config
python3 test_restore.py
python3 restore.py
codex features list
```

The installer targets the default `~/.codex` location. It creates missing files with private permissions, skips identical files and checks for conflicts and redirected destinations before writing. If a file differs, compare it with the matching file under `portable/` and merge the settings you want by hand. Keep a private backup before editing.

Review the hooks, agents and rules before trusting them. The shell guard blocks commands including Git pushes. The second hook keeps short-lived hashes to detect repeated reads. Both need `python3` on the command path. Review the generic consent wording in your local `AGENTS.md` and personalize it there.

Sign in locally. Select an available model if the configured model is unavailable. Review hook trust prompts and project permissions on each machine. Install any needed plugins and skills separately and reconnect services locally. Plugin toggles alone do not install or authenticate anything.

## Updates

```sh
git pull --ff-only
python3 test_restore.py
python3 restore.py
```

Changes to live settings stay local. To publish a setting, edit the corresponding template, review the staged diff and check the Git author identity. Keep the explicit file list in `.gitignore` narrow. Never force-add private files. Avoid cleanup commands that delete ignored files in a live Codex home.

After personalizing any file, merge updates manually. Use `git diff ORIG_HEAD HEAD -- portable/` just after pulling to see which settings changed. The installer stops at the first difference, including edits that Codex made itself.

## What stays private

The snapshot omits credentials, history, databases, caches, project paths, trust decisions, app identifiers, MCP servers, machine-specific launch commands and personal identifiers. It excludes a private advisor profile and separate user skills. The repository contains no login state or backups.
